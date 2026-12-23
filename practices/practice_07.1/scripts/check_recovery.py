"""Exercise partial-failure recovery on the generated demo data only.

Remove the secondary review's local marker, then redeliver the same genuine
GitHub webhook twice. The published review remains untouched. Expected result:
one table repair, one duplicate skip, zero additional LLM calls/publications.
"""
import json
from pathlib import Path
import sys
import time
from urllib.parse import urlencode

PRACTICE = Path(__file__).resolve().parents[1]
ROOT = PRACTICE.parents[1]
sys.path.insert(0, str(ROOT / 'infrastructure/scripts'))
from api import Client, n8n_client, execution_data  # noqa: E402
from config import config  # noqa: E402


def run():
    cfg = config()
    github = Client('https://api.github.com', cfg['GITHUB_REPOSITORY_TOKEN'])
    client = n8n_client()
    state = json.loads((ROOT / 'infrastructure/.state.json').read_text())
    demo = json.loads((PRACTICE / 'evidence/demo.json').read_text())
    path = f'/rest/projects/{state["project_id"]}/data-tables/{state["table_id"]}/rows'
    rows = client.get(path)['data']['data']
    target = next(row for row in rows if row['pr_id'] == demo['pr_id'] and row['model'] == cfg['SECONDARY_MODEL'])
    if target['repository'] != demo['repository'] or not target['review_key'].startswith('practice71:'):
        raise RuntimeError('Refusing to alter non-demo state')
    execution = client.get('/rest/executions/' + target['execution_id'])['data']
    run_data = execution_data(execution['data'])['resultData']['runData']
    delivery_guid = run_data['Normalize Event'][0]['data']['main'][0][0]['json']['delivery_id']
    workflow = client.get('/rest/workflows/' + state['workflow_id'])['data']
    hook_id = workflow['staticData']['node:GitHub Events']['webhookId']
    hook_path = f'/repos/{demo["repository"]}/hooks/{hook_id}'
    deliveries = github.get(hook_path + '/deliveries?per_page=100')
    delivery = next(x for x in deliveries if x['guid'] == delivery_guid)
    review_path = f'/repos/{demo["repository"]}/pulls/{demo["pr_number"]}/reviews?per_page=100'
    review_ids = [r['id'] for r in github.get(review_path)]
    before_ids = {x['id'] for x in client.get('/rest/executions')['data']['results']}
    query = urlencode({'filter': json.dumps({'type':'and','filters':[
        {'columnName':'review_key','condition':'eq','value':target['review_key']}]})})
    client.request('DELETE', path + '?' + query)
    for _ in range(2):
        github.post(hook_path + f'/deliveries/{delivery["id"]}/attempts', {})
    result = []
    for _ in range(60):
        fresh = [x for x in client.get('/rest/executions')['data']['results']
                 if x['id'] not in before_ids and x['workflowId'] == state['workflow_id']]
        if len(fresh) >= 2 and all(x['status'] in ['success','error','canceled','crashed'] for x in fresh):
            for entry in fresh:
                detail = client.get('/rest/executions/' + entry['id'])['data']
                data = execution_data(detail['data'])['resultData']
                result.append({k:entry.get(k) for k in ['id','status','startedAt','stoppedAt']})
                result[-1]['nodes'] = list(data.get('runData',{}))
            break
        time.sleep(1)
    if len(result) != 2 or not all(x['status'] == 'success' for x in result):
        raise RuntimeError('Recovery executions failed or timed out; inspect n8n before repeating')
    assert sum('Recover Record' in x['nodes'] for x in result) == 1
    assert sum('Duplicate Skipped' in x['nodes'] for x in result) == 1
    assert not any('Review With Selected Model' in x['nodes'] for x in result)
    assert [r['id'] for r in github.get(review_path)] == review_ids
    assert any(row['review_key'] == target['review_key'] for row in client.get(path)['data']['data'])
    ordered = sorted(result,key=lambda x:x['startedAt'])
    assert ordered[0]['stoppedAt'] <= ordered[1]['startedAt'], 'Production executions overlapped'
    proof = {'scenario':'Missing table row + duplicate real webhook delivery',
             'review_ids_unchanged':review_ids, 'additional_llm_calls':0,
             'serialized':True,'executions':ordered}
    (PRACTICE / 'evidence/recovery.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(proof,ensure_ascii=False,indent=2))


if __name__ == '__main__':
    run()
