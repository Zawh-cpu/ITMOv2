"""Redeliver a genuine GitHub webhook for one already-created demo issue."""
import json
from pathlib import Path
import sys

PRACTICE=Path(__file__).resolve().parents[1];ROOT=PRACTICE.parents[1]
sys.path.insert(0,str(ROOT/'infrastructure/scripts'))
from config import config,INFRA
from api import Client,n8n_client,execution_data


def replay(issue_number):
    cfg=config();s=json.loads((INFRA/'.practice72-state.json').read_text());c=n8n_client()
    g=Client('https://api.github.com',cfg['GITHUB_REPOSITORY_TOKEN'])
    rows=c.get(f'/rest/projects/{s["project_id"]}/data-tables/{s["tables"]["processed_issues"]}/rows')['data']['data']
    row=next(x for x in rows if x['issue_number']==issue_number)
    run=c.get('/rest/executions/'+row['execution_id'])['data']
    ctx=execution_data(run['data'])['resultData']['runData']['Normalize Issue'][0]['data']['main'][0][0]['json']
    w=c.get('/rest/workflows/'+s['ids']['issues'])['data']
    hook=w['staticData']['node:GitHub Issues']['webhookId']
    path=f'/repos/{cfg["REPOSITORY"]}/hooks/{hook}'
    delivery=next(d for d in g.get(path+'/deliveries?per_page=100') if d['guid']==ctx['delivery_id'])
    g.post(path+f'/deliveries/{delivery["id"]}/attempts',{})
    print('Genuine webhook redelivery requested for issue',issue_number)


if __name__=='__main__':replay(int(sys.argv[1]))
