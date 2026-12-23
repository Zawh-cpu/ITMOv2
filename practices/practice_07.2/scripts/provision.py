"""Provision practice 7.2 alongside 7.1; never print credential data."""
import argparse
import json
from pathlib import Path
import sys
import urllib.request
import urllib.parse

PRACTICE=Path(__file__).resolve().parents[1]
ROOT=PRACTICE.parents[1]
sys.path.insert(0,str(ROOT/'infrastructure/scripts'))
from api import Client,n8n_client
from config import config,INFRA,write_private
from build_workflows import classifier,issues,weekly,ISSUE_SCHEMA,REPORT_SCHEMA,FIX_SCHEMA
from setup_gmail import gmail_connected


def provision():
    cfg=config();client=n8n_client();github=Client('https://api.github.com',cfg['GITHUB_REPOSITORY_TOKEN'])
    cfg['GITHUB_LOGIN']=github.get('/user')['login']
    cfg['DEFAULT_BRANCH']=github.get('/repos/'+cfg['REPOSITORY'])['default_branch']
    project=client.get('/rest/projects/personal')['data']['id']
    creds=client.get('/rest/credentials')['data']
    if isinstance(creds,dict):creds=creds['data']
    def credential(name,kind,data):
        existing=next((x for x in creds if x['name']==name and x['type']==kind),None)
        if existing:
            client.request('PATCH','/rest/credentials/'+existing['id'],{'name':name,'type':kind,'data':data})
            return existing['id']
        return client.post('/rest/credentials',{'name':name,'type':kind,'data':data,'projectId':project})['data']['id']
    ids={'github':next(x['id'] for x in creds if x['name']=='Practice 7.1 GitHub'),
         'openai':credential('Practice 7.2 OpenAI','openAiApi',{'apiKey':cfg['OPENAI_API_TOKEN'],'url':'https://api.openai.com/v1'})}
    gmail_keys=['GMAIL_CLIENT_ID','GMAIL_CLIENT_SECRET','GMAIL_REFRESH_TOKEN']
    if all(cfg.get(k) for k in gmail_keys):
        body=urllib.parse.urlencode({'client_id':cfg['GMAIL_CLIENT_ID'],'client_secret':cfg['GMAIL_CLIENT_SECRET'],
            'refresh_token':cfg['GMAIL_REFRESH_TOKEN'],'grant_type':'refresh_token'}).encode()
        try:
            with urllib.request.urlopen(urllib.request.Request('https://oauth2.googleapis.com/token',data=body),timeout=30) as r:
                token=json.load(r)
        except Exception as error:
            raise RuntimeError('Gmail token refresh failed; verify OAuth configuration (secrets suppressed)') from None
        token['refresh_token']=cfg['GMAIL_REFRESH_TOKEN']
        ids['gmail']=credential('Practice 7.2 Gmail','gmailOAuth2',{
            'clientId':cfg['GMAIL_CLIENT_ID'],'clientSecret':cfg['GMAIL_CLIENT_SECRET'],
            'oauthTokenData':token,'customScopes':True,
            'enabledScopes':'https://www.googleapis.com/auth/gmail.send https://www.googleapis.com/auth/gmail.readonly'})
    else:
        existing=next((x for x in creds if x['name']=='Practice 7.2 Gmail' and x['type']=='gmailOAuth2'),None)
        if existing and gmail_connected(client,existing['id']):ids['gmail']=existing['id']
    # An empty OAuth form is not an authenticated Gmail connection. The native
    # callback owns token updates; editing client fields alone never enables mail.
    if ids.get('gmail') and not gmail_connected(client,ids['gmail']):
        ids.pop('gmail')
        print('Gmail OAuth form exists but requires Sign in with Google; mail stays disabled.')
    table_path=f'/rest/projects/{project}/data-tables'
    tables=client.get(table_path)['data'];tables=tables['data'] if isinstance(tables,dict) else tables
    table_ids={}
    for name,schema in [('processed_issues',ISSUE_SCHEMA),('weekly_reports',REPORT_SCHEMA),('fixed_issues',FIX_SCHEMA)]:
        t=next((x for x in tables if x['name']==name),None)
        if not t:t=client.post(table_path,{'name':name,'columns':[{'name':k,'type':v} for k,v in schema.items()]})['data']
        table_ids[name]=t['id']
    data=client.get('/rest/workflows')['data']; existing=data['data'] if isinstance(data,dict) else data
    def upsert(spec,activate=False):
        previous=next((x for x in existing if x['name']==spec['name']),None)
        if previous:
            old=client.get('/rest/workflows/'+previous['id'])['data']
            changed=any(old.get(k)!=spec[k] for k in ['nodes','connections','settings'])
            if changed:
                if old.get('active'):client.post('/rest/workflows/'+old['id']+'/deactivate',{})
                saved=client.request('PATCH','/rest/workflows/'+old['id'],{**spec,'versionId':old['versionId']})['data']
            else:saved=old
        else:saved=client.post('/rest/workflows',{**spec,'projectId':project})['data']
        if activate and not saved.get('active'):
            saved=client.post('/rest/workflows/'+saved['id']+'/activate',{'versionId':saved['versionId']})['data']
        return saved
    c=upsert(classifier(cfg,ids),True);ids['classifier']=c['id']
    try:
        from build_autofix import autofix
    except ImportError:
        pass
    else:
        fix=upsert(autofix(cfg,ids),True);ids['autofix']=fix['id']
    main=upsert(issues(cfg,ids),True);ids['issues']=main['id']
    report=upsert(weekly(cfg,ids),bool(ids.get('gmail') and cfg.get('REPORT_EMAIL_TO')));ids['weekly']=report['id']
    state={'project_id':project,'ids':ids,'tables':table_ids,'repository':cfg['REPOSITORY']}
    write_private(INFRA/'.practice72-state.json',json.dumps(state,indent=2)+'\n')
    (PRACTICE/'workflows').mkdir(exist_ok=True)
    for key in ['classifier','issues','weekly']+(['autofix'] if ids.get('autofix') else []):
        saved=client.get('/rest/workflows/'+ids[key])['data']
        portable={k:saved.get(k,{}) for k in ['name','nodes','connections','settings','pinData']}
        for node in portable['nodes']:
            for kind,ref in node.get('credentials',{}).items():ref['id']='SET_'+kind.upper()+'_CREDENTIAL'
            if node['type']=='n8n-nodes-base.executeWorkflow':
                original=node['parameters']['workflowId']['value']
                target=next(k for k in ['classifier','autofix'] if ids.get(k)==original)
                node['parameters']['workflowId']['value']='SET_'+target.upper()+'_WORKFLOW_ID'
        (PRACTICE/'workflows'/f'{key}.json').write_text(json.dumps(portable,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'workflows':{k:ids[k] for k in ['classifier','issues','weekly','autofix'] if k in ids},
                      'tables':table_ids,'gmail_ready':bool(ids.get('gmail') and cfg.get('REPORT_EMAIL_TO'))},indent=2))


if __name__=='__main__':provision()
