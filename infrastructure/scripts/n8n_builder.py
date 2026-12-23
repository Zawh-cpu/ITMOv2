"""Small JSON builder for native n8n nodes. Credentials are references only."""
import json
import uuid


class Workflow:
    def __init__(self, name, core='', github_id=None, openai_id=None):
        self.name, self.core = name, core
        self.nodes, self.connections = [], {}
        self.github_id, self.openai_id = github_id, openai_id

    def node(self, name, kind, parameters, version=1, **extra):
        pos = extra.pop('position', [len(self.nodes)*240, 0])
        node = {'id':str(uuid.uuid5(uuid.NAMESPACE_URL,self.name+'/'+name)), 'name':name,
                'type':kind,'typeVersion':version,'parameters':parameters,'position':pos,**extra}
        self.nodes.append(node)
        return node

    def code(self, name, code):
        return self.node(name,'n8n-nodes-base.code',{
            'jsCode':self.core+'\n'+code.replace('$json','$input.first().json')},2)

    def link(self, source, target, branch=0, kind='main'):
        outs = self.connections.setdefault(source, {}).setdefault(kind, [])
        while len(outs) <= branch:
            outs.append([])
        outs[branch].append({'node':target,'type':kind,'index':0})

    def path(self, *names):
        for a,b in zip(names,names[1:]):
            self.link(a,b)

    def condition(self, name, expression):
        return self.node(name,'n8n-nodes-base.if',{'conditions':{
            'options':{'caseSensitive':True,'leftValue':'','typeValidation':'strict','version':2},
            'conditions':[{'id':name,'leftValue':expression,'rightValue':'',
                'operator':{'type':'boolean','operation':'true','singleValue':True}}],
            'combinator':'and'},'options':{}},2.2)

    def github(self, name, url, method='GET', body=None, paginate=None, query=None):
        params={'url':url,'method':method,'authentication':'predefinedCredentialType',
                'nodeCredentialType':'githubApi','sendHeaders':True,
                'headerParameters':{'parameters':[{'name':'Accept','value':'application/vnd.github+json'},
                    {'name':'X-GitHub-Api-Version','value':'2022-11-28'}]},'options':{'timeout':60000}}
        if body is not None:
            params.update(sendBody=True,specifyBody='json',jsonBody=body)
        if query or paginate:
            params['sendQuery']=True
            params['queryParameters']={'parameters':[{'name':k,'value':v} for k,v in (query or {}).items()]+([{'name':'per_page','value':'100'}] if paginate else [])}
        if paginate:
            params['options']['pagination']={'pagination':{
                'paginationMode':'updateAParameterInEachRequest',
                'parameters':{'parameters':[{'type':'qs','name':'page','value':'={{ $pageCount + 1 }}'}]},
                'paginationCompleteWhen':'other',
                'completeExpression':'={{ $response.body'+('.items' if paginate=='search' else '')+'.length < 100 }}',
                'limitPagesFetched':False,'requestInterval':200}}
        return self.node(name,'n8n-nodes-base.httpRequest',params,4.2,
            credentials={'githubApi':{'id':self.github_id,'name':'Practice 7.1 GitHub'}})

    def table(self, name, table, operation, filters, schema=None):
        params={'resource':'row','operation':operation,
                'dataTableId':{'__rl':True,'mode':'name','value':table},'matchType':'allConditions',
                'filters':{'conditions':[{'keyName':k,'condition':'eq','keyValue':v} for k,v in filters.items()]}}
        extra={}
        if operation=='get':
            params['returnAll']=True
            extra['alwaysOutputData']=True
        else:
            params['columns']={'mappingMode':'defineBelow',
                'value':{k:'={{ $json.'+k+' }}' for k in schema},
                'schema':[{'id':k,'displayName':k,'required':False,'defaultMatch':False,'display':True,
                    'type':t,'canBeUsedToMatch':True} for k,t in schema.items()],
                'matchingColumns':[],'attemptToConvertTypes':False,'convertFieldsToString':False}
            params['options']={}
        return self.node(name,'n8n-nodes-base.dataTable',params,1.1,**extra)

    def chain(self, name, prompt, model, schema=None, max_tokens=1200):
        if model not in ('gpt-4.1-mini','gpt-4o-mini'):
            raise ValueError('Forbidden model: Astra and non-allowlisted IDs cannot be used')
        chain=self.node(name,'@n8n/n8n-nodes-langchain.chainLlm',{
            'promptType':'define','text':prompt,'hasOutputParser':schema is not None,
            'batching':{'batchSize':1,'delayBetweenBatches':0}},1.7)
        x,y=chain['position']
        m=self.node(name+' Model','@n8n/n8n-nodes-langchain.lmChatOpenAi',{
            'model':{'__rl':True,'mode':'id','value':model},'responsesApiEnabled':False,
            'options':{'temperature':0,'maxTokens':max_tokens,'maxRetries':0}},1.3,
            credentials={'openAiApi':{'id':self.openai_id,'name':'Practice 7.2 OpenAI'}},position=[x-80,y+240])
        self.link(m['name'],name,kind='ai_languageModel')
        if schema:
            parser=self.node(name+' Parser','@n8n/n8n-nodes-langchain.outputParserStructured',{
                'jsonSchema':json.dumps(schema,ensure_ascii=False),'autoFix':False},1.1,position=[x+100,y+240])
            self.link(parser['name'],name,kind='ai_outputParser')

    def execute(self, name, workflow_id):
        return self.node(name,'n8n-nodes-base.executeWorkflow',{
            'source':'database','workflowId':{'__rl':True,'mode':'id','value':workflow_id},
            'mode':'once','options':{'waitForSubWorkflow':True}},1.3)

    def trigger(self, name='Sub-workflow Input'):
        return self.node(name,'n8n-nodes-base.executeWorkflowTrigger',{'inputSource':'passthrough'},1.1)

    def build(self):
        return {'name':self.name,'nodes':self.nodes,'connections':self.connections,'pinData':{},
                'settings':{'executionOrder':'v1','saveDataSuccessExecution':'all','saveDataErrorExecution':'all',
                            'timezone':'Europe/Moscow','executionTimeout':1800,'callerPolicy':'workflowsFromSameOwner'}}
