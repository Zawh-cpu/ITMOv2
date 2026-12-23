"""Verify native Data Table deduplication using a genuine GitHub redelivery."""
import json
from pathlib import Path
import sys
import time

PRACTICE=Path(__file__).resolve().parents[1];ROOT=PRACTICE.parents[1]
sys.path.insert(0,str(ROOT/'infrastructure/scripts'))
from config import config,INFRA
from api import Client,n8n_client,execution_data
from replay import replay


def run():
    cfg=config();s=json.loads((INFRA/'.practice72-state.json').read_text());c=n8n_client()
    g=Client('https://api.github.com',cfg['GITHUB_REPOSITORY_TOKEN']);repo=cfg['REPOSITORY']
    path=PRACTICE/'evidence/demo.json';demo=json.loads(path.read_text())
    issue=demo['issues'].get('dedup_task')
    if not issue:
        r=g.post(f'/repos/{repo}/issues',{'title':'Task: пояснить команду запуска локального стенда',
            'body':'Обычный вопрос по документации: какой командой запустить n8n локально? Эта задача проверяет дедупликацию повторной доставки webhook.'})
        issue={'id':str(r['id']),'number':r['number'],'url':r['html_url']};demo['issues']['dedup_task']=issue
        path.write_text(json.dumps(demo,ensure_ascii=False,indent=2)+'\n')
    table_path=f'/rest/projects/{s["project_id"]}/data-tables/{s["tables"]["processed_issues"]}/rows'
    for _ in range(60):
        rows=c.get(table_path)['data']['data']
        row=next((x for x in rows if x['issue_id']==issue['id']),None)
        if row:break
        time.sleep(1)
    else:raise RuntimeError('Initial issue processing timed out')
    comment_path=f'/repos/{repo}/issues/{issue["number"]}/comments'
    before=[x['id'] for x in g.get(comment_path)]
    previous={e['id'] for e in c.get('/rest/executions')['data']['results']}
    replay(issue['number'])
    result=None
    for _ in range(60):
        fresh=[e for e in c.get('/rest/executions')['data']['results'] if e['id'] not in previous and e['workflowId']==s['ids']['issues'] and e['status']=='success']
        for e in fresh:
            data=execution_data(c.get('/rest/executions/'+e['id'])['data']['data'])['resultData']['runData']
            if 'Duplicate Issue Skipped' in data:
                result={'execution_id':e['id'],'nodes':list(data)};break
        if result:break
        time.sleep(1)
    if not result:raise RuntimeError('Duplicate skip was not observed')
    assert 'Execute Classifier' not in result['nodes']
    assert [x['id'] for x in g.get(comment_path)]==before
    result.update(issue=issue,comment_ids_unchanged=before,classifier_called=False)
    (PRACTICE/'evidence/dedup.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':run()
