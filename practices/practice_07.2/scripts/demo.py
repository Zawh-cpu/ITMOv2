"""Real GitHub/n8n demonstration; mock data is explicitly labelled."""
import argparse
import json
from datetime import datetime,timezone,timedelta
from pathlib import Path
import sys
from urllib.parse import urlencode

PRACTICE=Path(__file__).resolve().parents[1];ROOT=PRACTICE.parents[1]
sys.path.insert(0,str(ROOT/'infrastructure/scripts'))
from config import config,INFRA,save_local
from api import Client,n8n_client,execution_data

EVIDENCE=PRACTICE/'evidence';EVIDENCE.mkdir(exist_ok=True)
SAMPLES={
    'bug':('Bug: пустой список цен вызывает ZeroDivisionError',
           'Воспроизведение: вызвать mean_price([]). Фактически: ZeroDivisionError. Ожидается: вернуть 0, как для пустой корзины. Python 3.13, Linux. Это тест классификации practice 7.2.'),
    'task':('Вопрос: как настроить локальную цветовую тему?',
            'Подскажите, какой параметр конфигурации отвечает за цветовую тему интерфейса. Это вопрос по существующим настройкам, без запроса новой возможности.'),
    'feature':('Feature request: добавить экспорт списка заказов в CSV',
               'Хочу новую кнопку «Экспорт CSV», чтобы скачать таблицу заказов для анализа. Сейчас такой возможности нет. Колонки: id, date, total.'),
    'unknown':('Иногда не работает','Что-то странное. Подробностей пока нет.'),
}


def write(name,data):
    (EVIDENCE/name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')


def clients():
    cfg=config();return cfg,Client('https://api.github.com',cfg['GITHUB_REPOSITORY_TOKEN']),n8n_client(),json.loads((INFRA/'.practice72-state.json').read_text())


def create_issues():
    cfg,g,c,state=clients();repo=cfg['REPOSITORY']
    path=EVIDENCE/'demo.json';demo=json.loads(path.read_text()) if path.exists() else {'repository':repo,'issues':{}}
    labels={'bug':'d73a4a','task':'0075ca','feature':'a2eeef','needs-triage':'fbca04','first-time-contributor':'c2e0c6','ai-autofix':'5319e7'}
    existing={x['name'] for x in g.get(f'/repos/{repo}/labels?per_page=100')}
    for label,color in labels.items():
        if label not in existing:g.post(f'/repos/{repo}/labels',{'name':label,'color':color,'description':'Practice 7.2 automation'})
    for kind,(title,body) in SAMPLES.items():
        if kind in demo['issues']:continue
        issue=g.post(f'/repos/{repo}/issues',{'title':title,'body':body})
        demo['issues'][kind]={'number':issue['number'],'id':str(issue['id']),'url':issue['html_url']}
        write('demo.json',demo)
        print(kind,issue['html_url'])


def collect():
    cfg,g,c,state=clients()
    demo=json.loads((EVIDENCE/'demo.json').read_text())
    issue_data={}
    for kind,sample in demo['issues'].items():
        r=g.get(f'/repos/{cfg["REPOSITORY"]}/issues/{sample["number"]}')
        comments=g.get(f'/repos/{cfg["REPOSITORY"]}/issues/{sample["number"]}/comments?per_page=100')
        issue_data[kind]={k:r.get(k) for k in ['id','number','html_url','title','state','created_at','closed_at']}
        issue_data[kind]['labels']=[l['name'] for l in r['labels']]
        issue_data[kind]['comments']=[{k:x.get(k) for k in ['id','html_url','body']} for x in comments]
    write('issues.json',issue_data)
    for name,tid in state['tables'].items():
        write(name+'.json',c.get(f'/rest/projects/{state["project_id"]}/data-tables/{tid}/rows')['data'])
    executions=[]
    for wf in ['issues','classifier','weekly','autofix']:
        if wf not in state['ids']:continue
        query=urlencode({'filter':json.dumps({'workflowId':state['ids'][wf]}),'limit':100})
        for item in c.get('/rest/executions?'+query)['data']['results']:
            detail=c.get('/rest/executions/'+item['id'])['data']
            result=execution_data(detail.get('data',{})).get('resultData',{})
            runs=result.get('runData',{})
            entry={k:item.get(k) for k in ['id','status','mode','startedAt','stoppedAt']}
            entry.update(workflow=wf,nodes=list(runs),last_node=result.get('lastNodeExecuted'))
            selected=['Normalize Issue','Classification Output','Route Classification','Duplicate Issue Skipped',
                'Save Processed Issue','Report Period','Group Statistics','Compute Delta','Assemble Report','Send Gmail Report','Mark Report Sent',
                'Tests Before Fix','Tests After Fix','AI Review Decision','Merge Fix PR','Verify Main Tests','Save Fixed Issue']
            for name in selected:
                if name in runs:
                    try:entry[name]=[x['json'] for x in runs[name][-1]['data']['main'][0]]
                    except (KeyError,IndexError,TypeError):pass
            if result.get('error'):entry['error']={k:result['error'].get(k) for k in ['message','description']}
            executions.append(entry)
    write('executions.json',executions)
    previews=[e for e in executions if e.get('Assemble Report')]
    previews.sort(key=lambda e:(e['status']=='success',int(e['id'])),reverse=True)
    if previews:
        preview=previews[0]['Assemble Report'][0]
        (EVIDENCE/'report-preview.html').write_text(preview['html'])
        write('report-preview-status.json',{'execution_id':previews[0]['id'],
            'delivered':previews[0]['status']=='success' and bool(previews[0].get('Mark Report Sent')),
            'note':'HTML preview from an actual execution; delivery requires Gmail confirmation'})
        write('statistics.json',{'execution_id':previews[0]['id'],
            **{key:preview[key] for key in ['period_start','period_end','stats','delta']},
            'gmail_sent':previews[0]['status']=='success' and bool(previews[0].get('Mark Report Sent')),
            'gmail_delivered':(EVIDENCE/'gmail-delivery.json').exists() and
                json.loads((EVIDENCE/'gmail-delivery.json').read_text()).get('report_execution_id')==previews[0]['id']})
    print(json.dumps({'issues':{k:{'number':v['number'],'labels':v['labels'],'comments':len(v['comments'])} for k,v in issue_data.items()},
        'executions':[{k:e.get(k) for k in ['id','workflow','status','last_node','error']} for e in executions if e.get('last_node')!='Normalize Issue']},ensure_ascii=False,indent=2))


def report():
    cfg,g,c,state=clients()
    demo=json.loads((EVIDENCE/'demo.json').read_text())
    end=demo.get('report_end') or datetime.now(timezone.utc).replace(second=0,microsecond=0).isoformat().replace('+00:00','Z')
    demo['report_end']=end;write('demo.json',demo)
    task={'startTime':0,'executionTime':0,'executionIndex':0,'source':[],
          'data':{'main':[[{'json':{'period_end':end}}]]}}
    r=c.post('/rest/workflows/'+state['ids']['weekly']+'/run',{'triggerToStartFrom':{'name':'Manual Report','data':task}})
    print('Manual weekly report:',r)


def seed_previous():
    cfg,g,c,state=clients()
    demo=json.loads((EVIDENCE/'demo.json').read_text())
    end=datetime.now(timezone.utc).replace(second=0,microsecond=0)
    demo['report_end']=end.isoformat().replace('+00:00','Z');write('demo.json',demo)
    save_local({'P72_DEMO_REPORT_END':demo['report_end']})
    previous_end=end-timedelta(days=7);previous_start=previous_end-timedelta(days=7)
    iso=lambda d:d.isoformat(timespec='milliseconds').replace('+00:00','Z')
    counts=lambda a,b,d,e:dict(issues_created=a,issues_closed=b,prs_created=d,prs_merged=e)
    stats={'totals':counts(2,1,1,0),'by_type':{'bug':counts(1,1,0,0),'task':counts(1,0,0,0),'pull_request':counts(0,0,1,0)},
           'by_author':{cfg['GITHUB_LOGIN']:counts(2,1,1,0)}}
    row={'snapshot_key':cfg['REPOSITORY']+'|'+iso(previous_start)+'|'+iso(previous_end),
         'period_start':iso(previous_start),'period_end':iso(previous_end),'repository':cfg['REPOSITORY'],
         'stats_json':json.dumps(stats),'source':'simulated','annotation':'Explicit simulated previous week, allowed by assignment',
         'sent_at':'','message_id':'','execution_id':'simulated-fixture'}
    path=f'/rest/projects/{state["project_id"]}/data-tables/{state["tables"]["weekly_reports"]}/rows'
    existing=c.get(path)['data']['data']
    if not any(r['snapshot_key']==row['snapshot_key'] for r in existing):c.post(path.removesuffix('/rows')+'/insert',{'data':[row]})
    write('previous-week-fixture.json',row)
    print('Previous week explicitly simulated; demo report_end:',demo['report_end'])


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['issues','collect','report','seed-previous']);args=parser.parse_args()
    {'issues':create_issues,'collect':collect,'report':report,'seed-previous':seed_previous}[args.action]()
