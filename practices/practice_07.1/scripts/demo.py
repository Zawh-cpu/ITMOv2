"""Create a small real GitHub PR and exercise the published n8n workflow."""
import argparse
import base64
import json
from pathlib import Path
import sys
import time

PRACTICE = Path(__file__).resolve().parents[1]
ROOT = PRACTICE.parents[1]
sys.path.insert(0, str(ROOT / 'infrastructure/scripts'))
from api import ApiError, Client, n8n_client, execution_data  # noqa: E402
from config import config  # noqa: E402

EVIDENCE = PRACTICE / 'evidence'
BASE = {
    'pricing.py': '''"""Small pricing helpers used only by the practice 7.1 demo."""


def mean_price(prices):
    if not prices:
        return 0
    return sum(prices) / len(prices)


def format_currency(amount):
    return f"{amount:.2f} RUB"


def item_count(items):
    return len(items)


def has_items(items):
    return bool(items)


def discounted_total(subtotal, discount):
    if not 0 <= discount <= 1:
        raise ValueError("discount must be in [0, 1]")
    return subtotal * (1 - discount)
''',
    'limits.py': '''"""Input validation for the demo."""


def limited_quantity(quantity):
    if quantity < 0:
        raise ValueError("quantity must be non-negative")
    return min(quantity, 100)
''',
}
HEAD = {
    'pricing.py': BASE['pricing.py'].replace('    if not prices:\n        return 0\n', '').replace(
        'subtotal * (1 - discount)', 'subtotal * (1 + discount)'),
    'limits.py': BASE['limits.py'].replace('    if quantity < 0:\n        raise ValueError("quantity must be non-negative")\n', ''),
    'cache.py': '''"""Demonstration code: intentionally contains a mutable default bug."""


def remember_price(product, price, cache={}):
    cache[product] = price
    return cache
''',
}


def write_json(name, data):
    EVIDENCE.mkdir(exist_ok=True)
    (EVIDENCE / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')


def state():
    path = EVIDENCE / 'demo.json'
    return json.loads(path.read_text()) if path.exists() else {}


def clients():
    cfg = config()
    return cfg, Client('https://api.github.com', cfg['GITHUB_REPOSITORY_TOKEN']), n8n_client()


def commit_files(github, repo, parent, files, message):
    tree = github.post(f'/repos/{repo}/git/trees', {'base_tree': parent['commit']['tree']['sha'],
        'tree': [{'path': path, 'mode': '100644', 'type': 'blob', 'content': content}
                 for path, content in files.items()]})
    return github.post(f'/repos/{repo}/git/commits', {'message': message,
                        'tree': tree['sha'], 'parents': [parent['sha']]})


def prepare():
    cfg, github, _ = clients()
    repo = cfg['REPOSITORY']
    old = state()
    if old.get('repository') == repo and old.get('base_sha'):
        print('Existing demo baseline preserved:', old['base_sha'])
        return old
    details = github.get('/repos/' + repo)
    original_branch = details['default_branch']
    branch = 'practice-71-baseline'
    try:
        github.get(f'/repos/{repo}/git/ref/heads/{original_branch}')
    except ApiError as error:
        if error.status not in (404, 409):
            raise
        github.request('PUT', f'/repos/{repo}/contents/README.md', {
            'message': 'Initialize practice 7.1 review demo',
            'content': base64.b64encode(b'# Practice 7.1\n\nTest repository for n8n AI code review.\n').decode(),
            'branch': original_branch})
    parent = github.get(f'/repos/{repo}/commits/{original_branch}')
    existing = github.get(f'/repos/{repo}/git/trees/{parent["commit"]["tree"]["sha"]}?recursive=1')['tree']
    if any(entry['path'] in BASE or entry['path'] in HEAD for entry in existing):
        raise RuntimeError('Demo filenames already exist; refusing to overwrite them')
    baseline = commit_files(github, repo, parent, BASE, 'Add correct baseline helpers for AI review demo')
    github.post(f'/repos/{repo}/git/refs', {'ref': 'refs/heads/' + branch, 'sha': baseline['sha']})
    data = {'repository': repo, 'base_branch': branch, 'base_sha': baseline['sha'],
            'original_branch': original_branch, 'branch': 'practice-71-review-demo'}
    write_json('demo.json', data)
    print('Demo baseline prepared:', repo)
    return data


def open_pr():
    cfg, github, _ = clients()
    data = state()
    if data.get('pr_number'):
        print('Existing demo PR:', data['pr_url'])
        return
    if not data.get('base_sha'):
        data = prepare()
    repo = cfg['REPOSITORY']
    ref = f'/repos/{repo}/git/refs'
    github.post(ref, {'ref': 'refs/heads/' + data['branch'], 'sha': data['base_sha']})
    parent = github.get(f'/repos/{repo}/commits/{data["base_sha"]}')
    commit = commit_files(github, repo, parent, HEAD, 'Introduce intentional regressions for per-hunk review')
    github.request('PATCH', f'{ref}/heads/{data["branch"]}', {'sha': commit['sha'], 'force': False})
    pr = github.post(f'/repos/{repo}/pulls', {'title': 'Practice 7.1: test AI review on intentional pricing regressions',
        'head': data['branch'], 'base': data['base_branch'],
        'body': 'Учебный PR для практики 7.1. Намеренные ошибки: деление на ноль, неверный знак скидки, удаление проверки количества, изменяемый аргумент по умолчанию. Не предназначен для merge. Проверяем две модели, Data Table, дедупликацию и inline-комментарии.'})
    data.update(pr_number=pr['number'], pr_id=str(pr['id']), pr_url=pr['html_url'], head_sha=commit['sha'])
    write_json('demo.json', data)
    print('Created:', pr['html_url'])


def command(text):
    _, github, _ = clients()
    data = state()
    comment = github.post(f'/repos/{data["repository"]}/issues/{data["pr_number"]}/comments', {'body': text})
    print('Command posted:', comment['html_url'])


def collect():
    _, github, client = clients()
    data = state()
    infra = json.loads((ROOT / 'infrastructure/.state.json').read_text())
    reviews = github.get(f'/repos/{data["repository"]}/pulls/{data["pr_number"]}/reviews?per_page=100')
    comments = github.get(f'/repos/{data["repository"]}/pulls/{data["pr_number"]}/comments?per_page=100')
    write_json('github-reviews.json', [{k:r.get(k) for k in ['id','html_url','body','commit_id','submitted_at','state']} for r in reviews])
    write_json('github-inline-comments.json', [{k:r.get(k) for k in [
        'id','html_url','pull_request_review_id','path','line','original_line','side','body','commit_id']} for r in comments])
    rows = client.get(f'/rest/projects/{infra["project_id"]}/data-tables/{infra["table_id"]}/rows')['data']
    write_json('data-table.json', rows)
    executions = client.get('/rest/executions')['data']['results']
    summary = []
    for execution in executions:
        if execution['workflowId'] != infra['workflow_id']:
            continue
        detail = client.get('/rest/executions/' + execution['id'])['data']
        result = execution_data(detail.get('data', {})).get('resultData', {})
        runs = result.get('runData', {})
        entry = {k: execution.get(k) for k in ['id','status','mode','startedAt','stoppedAt']}
        entry.update(last_node=result.get('lastNodeExecuted'), nodes=list(runs))
        for node in ['Normalize Event','Duplicate Skipped','Save Reviewed PR','Review With Selected Model']:
            if node in runs:
                try:
                    items = runs[node][-1]['data']['main'][0]
                    if node == 'Review With Selected Model':
                        entry['llm_calls'] = len(items)
                        entry['returned_models'] = sorted({x['json'].get('model','') for x in items})
                        entry['tokens'] = sum(x['json'].get('usage',{}).get('total_tokens',0) for x in items)
                    else:
                        entry[node] = [x['json'] for x in items]
                except (KeyError, IndexError, TypeError):
                    pass
        if result.get('error'):
            entry['error'] = {k:result['error'].get(k) for k in ['message','description']}
        summary.append(entry)
    write_json('executions.json', summary)
    print(json.dumps({'pr':data['pr_url'],'reviews':len(reviews),'inline_comments':len(comments),
                      'table_rows':rows['count'],'executions':[{k:e.get(k) for k in ['id','status','last_node','llm_calls']} for e in summary]},ensure_ascii=False,indent=2))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('action', choices=['prepare','open','main','other','repeat','collect'])
    args = p.parse_args()
    try:
        if args.action == 'prepare': prepare()
        elif args.action == 'open': open_pr()
        elif args.action in ('main','repeat'): command('/make_ai_review')
        elif args.action == 'other': command('/make_other_ai_review')
        else: collect()
    except (ApiError, RuntimeError) as error:
        raise SystemExit(str(error)) from None
