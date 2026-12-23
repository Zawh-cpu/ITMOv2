"""Prepare native n8n OAuth. The user signs into Google; n8n stores its tokens."""
import json
from pathlib import Path
import sys

PRACTICE = Path(__file__).resolve().parents[1]
ROOT = PRACTICE.parents[1]
sys.path.insert(0, str(ROOT / 'infrastructure/scripts'))
from config import config, INFRA
from api import n8n_client

GMAIL_SCOPES = 'https://www.googleapis.com/auth/gmail.send https://www.googleapis.com/auth/gmail.readonly'


def gmail_connected(client, credential_id):
    """Check token presence through the authenticated editor API; never log it."""
    record = client.get('/rest/credentials/' + credential_id + '?includeData=true')['data']
    return bool(record.get('data', {}).get('oauthTokenData'))


def setup():
    cfg = config()
    client = n8n_client()
    project_id = client.get('/rest/projects/personal')['data']['id']
    credentials = client.get('/rest/credentials')['data']
    if isinstance(credentials, dict):
        credentials = credentials['data']
    existing = next((c for c in credentials if c['name'] == 'Practice 7.2 Gmail' and c['type'] == 'gmailOAuth2'), None)
    data = {'clientId': cfg.get('GMAIL_CLIENT_ID', ''),
            'clientSecret': cfg.get('GMAIL_CLIENT_SECRET', ''),
            'customScopes': True, 'enabledScopes': GMAIL_SCOPES}
    if not existing:
        existing = client.post('/rest/credentials', {'name': 'Practice 7.2 Gmail',
            'type': 'gmailOAuth2', 'data': data, 'projectId': project_id})['data']
        print('Native Gmail credential created; Google authorization is still required.')
    elif not gmail_connected(client, existing['id']) and data['clientId'] and data['clientSecret']:
        client.request('PATCH', '/rest/credentials/' + existing['id'], {
            'name': 'Practice 7.2 Gmail', 'type': 'gmailOAuth2', 'data': data})
        print('OAuth client settings filled from .env; Google authorization is still required.')
    callback = client.get('/rest/settings')['data']['oauthCallbackUrls']['oauth2']
    editor = cfg.get('N8N_EDITOR_URL', cfg.get('N8N_PUBLIC_URL', 'http://localhost:5678/')).rstrip('/')
    result = {'credential_id': existing['id'], 'project_id': project_id,
              'credential_url': editor + f'/projects/{project_id}/credentials/{existing["id"]}',
              'callback_url': callback, 'connected': gmail_connected(client, existing['id'])}
    # Only public setup metadata is written. OAuth state, tokens and secrets are excluded.
    (PRACTICE / 'evidence/oauth-setup.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    setup()
