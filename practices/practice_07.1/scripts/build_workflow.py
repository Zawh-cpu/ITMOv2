"""Build an importable n8n workflow; no credentials or environment secrets embedded."""
import json
from pathlib import Path
import sys
import uuid

PRACTICE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PRACTICE.parents[1] / 'infrastructure' / 'scripts'))
from config import config  # noqa: E402


def build(cfg, github_id='SET_GITHUB_CREDENTIAL', openai_id='SET_OPENAI_CREDENTIAL'):
    core = (PRACTICE / 'src/review_core.js').read_text().split('// MODULE_EXPORTS')[0]
    settings = {'repository': cfg['REPOSITORY'], 'primary': cfg['PRIMARY_MODEL'],
                'secondary': cfg['SECONDARY_MODEL'], 'reviewer': cfg['GITHUB_LOGIN']}
    nodes, connections = [], {}

    def node(name, kind, params, pos, version=1, **extra):
        n = {'id': str(uuid.uuid5(uuid.NAMESPACE_URL, 'practice71/' + name)), 'name': name,
             'type': kind, 'typeVersion': version, 'position': list(pos), 'parameters': params, **extra}
        nodes.append(n)
        return n

    def code(name, js, pos):
        js = js.replace('$json', '$input.first().json')
        return node(name, 'n8n-nodes-base.code', {'jsCode': core + '\n' + js}, pos, 2)

    def link(a, b, branch=0):
        outs = connections.setdefault(a, {'main': []})['main']
        while len(outs) <= branch:
            outs.append([])
        outs[branch].append({'node': b, 'type': 'main', 'index': 0})

    def iff(name, expr, pos):
        return node(name, 'n8n-nodes-base.if', {'conditions': {
            'options': {'caseSensitive': True, 'leftValue': '', 'typeValidation': 'strict', 'version': 2},
            'conditions': [{'id': name, 'leftValue': expr, 'rightValue': '',
                            'operator': {'type': 'boolean', 'operation': 'true', 'singleValue': True}}],
            'combinator': 'and'}, 'options': {}}, pos, 2.2)

    github_cred = {'githubApi': {'id': github_id, 'name': 'Practice 7.1 GitHub'}}

    def github(name, url, pos, *, paginate=False, body=None):
        params = {'url': url, 'authentication': 'predefinedCredentialType',
                  'nodeCredentialType': 'githubApi', 'sendHeaders': True,
                  'headerParameters': {'parameters': [{'name': 'Accept', 'value': 'application/vnd.github+json'},
                                                       {'name': 'X-GitHub-Api-Version', 'value': '2022-11-28'}]},
                  'options': {'timeout': 60000}}
        if paginate:
            params['sendQuery'] = True
            params['queryParameters'] = {'parameters': [{'name': 'per_page', 'value': '100'}]}
            params['options']['pagination'] = {'pagination': {
                'paginationMode': 'updateAParameterInEachRequest',
                'parameters': {'parameters': [{'type': 'qs', 'name': 'page', 'value': '={{ $pageCount + 1 }}'}]},
                'paginationCompleteWhen': 'other', 'completeExpression': '={{ $response.body.length < 100 }}',
                'limitPagesFetched': False, 'requestInterval': 200}}
        if body:
            params.update({'method': 'POST', 'sendBody': True, 'specifyBody': 'json', 'jsonBody': body})
        return node(name, 'n8n-nodes-base.httpRequest', params, pos, 4.2, credentials=github_cred)

    owner, repo = cfg['REPOSITORY'].split('/')
    trigger = node('GitHub Events', 'n8n-nodes-base.githubTrigger', {
        'owner': {'__rl': True, 'mode': 'name', 'value': owner},
        'repository': {'__rl': True, 'mode': 'name', 'value': repo},
        'events': ['pull_request', 'issue_comment'], 'options': {}}, (0, 0),
        credentials=github_cred, webhookId=str(uuid.uuid5(uuid.NAMESPACE_URL, cfg['REPOSITORY'] + '/practice71')))
    code('Normalize Event', 'const ctx = normalizeEvent($input.first().json, ' + json.dumps(settings) + ');\nreturn ctx ? [{json: ctx}] : [];', (220, 0))
    github('Get PR', '=https://api.github.com/repos/{{ $json.repository }}/pulls/{{ $json.pr_number }}', (440, 0))
    code('Validate PR', "const ctx = validatePr($input.first().json, $('Normalize Event').first().json); return ctx ? [{json:ctx}] : [];", (660, 0))
    filters = {'conditions': [{'keyName': 'pr_id', 'condition': 'eq', 'keyValue': '={{ $json.pr_id }}'}]}
    table = {'__rl': True, 'mode': 'name', 'value': 'reviewed_prs'}
    node('Lookup Reviewed PR', 'n8n-nodes-base.dataTable', {
        'resource': 'row', 'operation': 'get', 'dataTableId': table, 'returnAll': True,
        'matchType': 'allConditions', 'filters': filters}, (880, 0), 1.1, alwaysOutputData=True)
    code('Decide Review', "const ctx = $('Validate PR').first().json; return [{json:{...ctx, review_required:needsReview(ctx,$input.all().map(i=>i.json))}}];", (1100, 0))
    iff('Review Required?', '={{ $json.review_required }}', (1320, 0))
    code('Duplicate Skipped', "return [{json:{status:'skipped',reason:'PR already reviewed; no LLM or publication',pr_id:$json.pr_id,model:$json.model}}];", (1540, 240))
    github('List Existing Reviews', "=https://api.github.com/repos/{{ $('Validate PR').first().json.repository }}/pulls/{{ $('Validate PR').first().json.pr_number }}/reviews", (1540, 0), paginate=True)['alwaysOutputData'] = True
    code('Find Published Review', "const ctx=$('Validate PR').first().json; const r=recoverReview(ctx,$input.all().map(i=>i.json)); return [{json:{...ctx,recovered:!!r,review:r}}];", (1760, 0))
    iff('Already Published?', '={{ $json.recovered }}', (1980, 0))
    code('Recover Record', "return [{json:reviewRecord($('Validate PR').first().json,$json.review,$execution.id)}];", (2200, -240))
    github('List PR Files', "=https://api.github.com/repos/{{ $('Validate PR').first().json.repository }}/pulls/{{ $('Validate PR').first().json.pr_number }}/files", (2200, 0), paginate=True)
    code('Prepare Hunks', "const prepared=prepareHunks($input.all().map(i=>i.json),$('Validate PR').first().json); return [{json:prepared}];", (2420, 0))
    iff('Has Text Hunks?', '={{ $json.blocks.length > 0 }}', (2640, 0))
    code('Hunks To Requests', "return $json.blocks.map(b=>({json:{request:completionRequest(b)}}));", (2860, -80))
    node('Review With Selected Model', 'n8n-nodes-base.httpRequest', {
        'method': 'POST', 'url': 'https://api.openai.com/v1/chat/completions',
        'authentication': 'genericCredentialType', 'genericAuthType': 'httpBearerAuth',
        'sendBody': True, 'specifyBody': 'json', 'jsonBody': '={{ $json.request }}',
        'options': {'timeout': 120000, 'batching': {'batch': {'batchSize': 1, 'batchInterval': 300}}}},
        (3080, -80), 4.2, credentials={'httpBearerAuth': {'id': openai_id, 'name': 'Practice 7.1 OpenAI'}})
    code('Assemble Inline Review', "return [{json:buildReview($('Validate PR').first().json,$('Prepare Hunks').first().json,$input.all().map(i=>i.json))}];", (3300, -80))
    code('Report Unavailable Patches', "return [{json:buildReview($('Validate PR').first().json,$('Prepare Hunks').first().json,[])}];", (2860, 180))
    github('Recheck PR Head', "=https://api.github.com/repos/{{ $('Validate PR').first().json.repository }}/pulls/{{ $('Validate PR').first().json.pr_number }}", (3520, 0))
    code('Guard Commit And Publish Body', "const ctx=$('Validate PR').first().json; if($json.state!=='open'||$json.head.sha!==ctx.head_sha) throw new Error('PR changed during review; refusing stale comments'); const p=$('Prepare Hunks').first().json; const body=p.blocks.length ? $('Assemble Inline Review').first().json : $('Report Unavailable Patches').first().json; return [{json:body}];", (3740, 0))
    github('Publish Inline Review', "=https://api.github.com/repos/{{ $('Validate PR').first().json.repository }}/pulls/{{ $('Validate PR').first().json.pr_number }}/reviews", (3960, 0), body='={{ $json }}')
    code('Successful Review Record', "return [{json:reviewRecord($('Validate PR').first().json,$json,$execution.id)}];", (4180, 0))
    columns = ['review_key','pr_id','repository','pr_number','model','head_sha','review_id','review_url',
               'source','reviewed_at','total_hunks','comment_count','execution_id']
    schema = [{'id': k, 'displayName': k, 'required': False, 'defaultMatch': False, 'display': True,
               'type': 'number' if k in ['pr_number','total_hunks','comment_count'] else 'string',
               'canBeUsedToMatch': True} for k in columns]
    node('Save Reviewed PR', 'n8n-nodes-base.dataTable', {
        'resource': 'row', 'operation': 'upsert', 'dataTableId': table, 'matchType': 'allConditions',
        'filters': {'conditions': [{'keyName':'review_key','condition':'eq','keyValue':'={{ $json.review_key }}'}]},
        'columns': {'mappingMode':'defineBelow', 'value':{k:'={{ $json.'+k+' }}' for k in columns},
                    'schema':schema, 'matchingColumns':[], 'attemptToConvertTypes':False, 'convertFieldsToString':False},
        'options': {}}, (4400, 0), 1.1)
    path = ['GitHub Events','Normalize Event','Get PR','Validate PR','Lookup Reviewed PR','Decide Review','Review Required?']
    for a,b in zip(path,path[1:]): link(a,b)
    link('Review Required?','List Existing Reviews',0); link('Review Required?','Duplicate Skipped',1)
    link('List Existing Reviews','Find Published Review'); link('Find Published Review','Already Published?')
    link('Already Published?','Recover Record',0); link('Recover Record','Save Reviewed PR')
    link('Already Published?','List PR Files',1); link('List PR Files','Prepare Hunks'); link('Prepare Hunks','Has Text Hunks?')
    link('Has Text Hunks?','Hunks To Requests',0); link('Has Text Hunks?','Report Unavailable Patches',1)
    path = ['Hunks To Requests','Review With Selected Model','Assemble Inline Review','Recheck PR Head',
            'Guard Commit And Publish Body','Publish Inline Review','Successful Review Record','Save Reviewed PR']
    for a,b in zip(path,path[1:]): link(a,b)
    link('Report Unavailable Patches','Recheck PR Head')
    node('Read Me', 'n8n-nodes-base.stickyNote', {'content':
        '## Practice 7.1 · 12 points\nPrimary: '+settings['primary']+'; secondary: '+settings['secondary']+
        '\nAstra is forbidden by an explicit allowlist.\nNative GitHub Trigger verifies webhook signatures.\nProduction executions are serialized by Compose (limit=1). Do not run manually in parallel.\nData Table: reviewed_prs in the same project.\nFailures do not mark a PR reviewed; publication markers repair partial failures.\nOne inline comment for each available text hunk; unavailable patches are listed explicitly.',
        'height': 320, 'width': 600}, (0,-420))
    return {'name':'Practice 7.1 — GitHub AI Review', 'nodes':nodes, 'connections':connections,
            'settings':{'executionOrder':'v1','saveDataSuccessExecution':'all','saveDataErrorExecution':'all',
                        'executionTimeout':1800,'timezone':'Europe/Moscow'}, 'pinData':{}}


if __name__ == '__main__':
    cfg=config()
    if 'GITHUB_LOGIN' not in cfg:
        from api import Client
        cfg['GITHUB_LOGIN'] = Client('https://api.github.com', cfg['GITHUB_REPOSITORY_TOKEN']).get('/user')['login']
    target=PRACTICE/'workflows/review.json'
    target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps(build(cfg), ensure_ascii=False, indent=2)+'\n')
