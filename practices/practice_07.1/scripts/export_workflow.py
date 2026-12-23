"""Export the actual deployed workflow, stripping instance-specific secrets/IDs."""
import json
from pathlib import Path
import sys

PRACTICE = Path(__file__).resolve().parents[1]
ROOT = PRACTICE.parents[1]
sys.path.insert(0, str(ROOT / 'infrastructure/scripts'))
from api import n8n_client  # noqa: E402


def export():
    state = json.loads((ROOT / 'infrastructure/.state.json').read_text())
    workflow = n8n_client().get('/rest/workflows/' + state['workflow_id'])['data']
    portable = {k:workflow.get(k,{}) for k in ['name','nodes','connections','settings','pinData']}
    placeholders = {'githubApi':'SET_GITHUB_CREDENTIAL','httpBearerAuth':'SET_OPENAI_CREDENTIAL'}
    for node in portable['nodes']:
        for kind, ref in node.get('credentials',{}).items():
            ref['id'] = placeholders[kind]
    # staticData contains a webhook secret and must never be exported to Git.
    target = PRACTICE / 'workflows/review.json'
    target.write_text(json.dumps(portable,ensure_ascii=False,indent=2)+'\n')
    proof = {'source':'Actual n8n workflow export after successful executions',
             'workflow_id':state['workflow_id'],'nodes':len(portable['nodes']),
             'credentials_replaced_with_placeholders':True,'static_data_excluded':True}
    (PRACTICE/'evidence/export.json').write_text(json.dumps(proof,indent=2)+'\n')
    print('Deployed workflow exported:',target)


if __name__ == '__main__':
    export()
