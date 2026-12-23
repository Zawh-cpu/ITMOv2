"""Idempotent local provisioning using the pinned n8n editor REST API."""
import argparse
import json
import sys

from api import ApiError, Client
from config import INFRA, ROOT, config, save_local, write_private, admin_url

sys.path.insert(0, str(ROOT / 'practices/practice_07.1/scripts'))
from build_workflow import build  # noqa: E402

COLUMNS = {
    'review_key': 'string', 'pr_id': 'string', 'repository': 'string', 'pr_number': 'number',
    'model': 'string', 'head_sha': 'string', 'review_id': 'string', 'review_url': 'string',
    'source': 'string', 'reviewed_at': 'string', 'total_hunks': 'number', 'comment_count': 'number',
    'execution_id': 'string',
}


def provision(activate=False):
    cfg = config()
    github = Client('https://api.github.com', cfg['GITHUB_REPOSITORY_TOKEN'])
    login = github.get('/user')['login']
    cfg['GITHUB_LOGIN'] = login
    client = Client(admin_url(cfg))
    settings = client.get('/rest/settings')['data']
    if settings.get('userManagement', {}).get('showSetupOnFirstLoad'):
        client.post('/rest/owner/setup', {'email': cfg['N8N_OWNER_EMAIL'],
            'password': cfg['N8N_OWNER_PASSWORD'], 'firstName': 'ITMO', 'lastName': 'Student'})
        print('n8n owner created; password is in infrastructure/.env.local')
    else:
        client.post('/rest/login', {'emailOrLdapLoginId': cfg['N8N_OWNER_EMAIL'],
                                     'password': cfg['N8N_OWNER_PASSWORD']})
    project = client.get('/rest/projects/personal')['data']
    project_id = project['id']
    credentials = client.get('/rest/credentials')['data']
    if isinstance(credentials, dict):
        credentials = credentials['data']

    def credential(name, kind, data):
        existing = next((c for c in credentials if c['name'] == name and c['type'] == kind), None)
        if existing:
            # Refresh token on explicit re-provision, without logging its value.
            client.request('PATCH', '/rest/credentials/' + existing['id'], {'name': name, 'type': kind, 'data': data})
            return existing['id']
        return client.post('/rest/credentials', {'name': name, 'type': kind,
                            'data': data, 'projectId': project_id})['data']['id']

    github_id = credential('Practice 7.1 GitHub', 'githubApi', {
        'server': 'https://api.github.com', 'user': login, 'accessToken': cfg['GITHUB_REPOSITORY_TOKEN']})
    openai_id = credential('Practice 7.1 OpenAI', 'httpBearerAuth', {'token': cfg['OPENAI_API_TOKEN']})
    tables = client.get(f'/rest/projects/{project_id}/data-tables')['data']
    if isinstance(tables, dict):
        tables = tables['data']
    table = next((t for t in tables if t['name'] == 'reviewed_prs'), None)
    if not table:
        table = client.post(f'/rest/projects/{project_id}/data-tables', {
            'name': 'reviewed_prs', 'columns': [{'name': k, 'type': v} for k, v in COLUMNS.items()]})['data']
    else:
        actual = {c['name']: c['type'] for c in table.get('columns', [])}
        if actual and any(actual.get(k) != v for k, v in COLUMNS.items()):
            raise RuntimeError('Existing reviewed_prs schema differs; refusing to discard state')
    workflow = build(cfg, github_id, openai_id)
    workflows = client.get('/rest/workflows')['data']
    if isinstance(workflows, dict):
        workflows = workflows['data']
    existing = next((w for w in workflows if w['name'] == workflow['name']), None)
    was_active = False
    endpoint_changed = False
    if existing:
        old = client.get('/rest/workflows/' + existing['id'])['data']
        was_active = bool(old.get('active'))
        hook_id = (old.get('staticData') or {}).get('node:GitHub Events', {}).get('webhookId')
        if hook_id and was_active:
            hook = github.get(f'/repos/{cfg["REPOSITORY"]}/hooks/{hook_id}')
            expected_base = cfg.get('N8N_PUBLIC_URL', 'http://localhost:5678/').rstrip('/') + '/'
            endpoint_changed = not hook.get('config', {}).get('url', '').startswith(expected_base)
        changed = any(old.get(k) != workflow[k] for k in ['nodes', 'connections', 'settings'])
        if changed or endpoint_changed:
            if was_active:
                client.post(f'/rest/workflows/{old["id"]}/deactivate', {})
            payload = {**workflow, 'versionId': old['versionId']}
            saved = client.request('PATCH', '/rest/workflows/' + old['id'], payload)['data']
        else:
            saved = old
    else:
        saved = client.post('/rest/workflows', {**workflow, 'projectId': project_id})['data']
    if (activate or was_active) and not saved.get('active'):
        if not cfg.get('N8N_PUBLIC_URL', '').startswith('https://'):
            raise RuntimeError('Activation requires a public HTTPS N8N_PUBLIC_URL; use make tunnel or server mode')
        saved = client.post(f'/rest/workflows/{saved["id"]}/activate', {
            'versionId': saved['versionId'], 'name': 'Practice 7.1',
            'description': 'Two non-Astra models, Data Table deduplication, per-hunk inline comments',
        })['data']
    state = {'workflow_id': saved['id'], 'project_id': project_id, 'table_id': table['id'],
             'github_login': login, 'github_credential_id': github_id, 'openai_credential_id': openai_id}
    write_private(INFRA / '.state.json', json.dumps(state, indent=2) + '\n')
    save_local({'GITHUB_LOGIN': login})
    # Export a portable version without real credential IDs, webhook signing secret or staticData.
    target = ROOT / 'practices/practice_07.1/workflows/review.json'
    target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps(build(cfg), ensure_ascii=False, indent=2) + '\n')
    print(f'Workflow: http://localhost:{cfg.get("N8N_PORT", "5678")}/workflow/{saved["id"]}')
    print(f'Data Table: reviewed_prs ({table["id"]}); active={saved.get("active", False)}')
    print(f'Models: {cfg["PRIMARY_MODEL"]}, {cfg["SECONDARY_MODEL"]}; Astra forbidden')
    return state


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--activate', action='store_true')
    args = parser.parse_args()
    try:
        provision(args.activate)
    except (ApiError, RuntimeError, ValueError) as error:
        raise SystemExit(str(error)) from None
