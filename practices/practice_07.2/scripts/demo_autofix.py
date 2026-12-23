"""Seed one intentional bug, then let the published n8n workflow fix and merge it."""
import json
from pathlib import Path
import sys
import base64

PRACTICE=Path(__file__).resolve().parents[1];ROOT=PRACTICE.parents[1]
sys.path.insert(0,str(ROOT/'infrastructure/scripts'))
from config import config
from api import Client,ApiError

BUGGY='''def discounted_total(subtotal, discount):
    if subtotal < 0:
        raise ValueError("subtotal must be non-negative")
    if not 0 <= discount <= 1:
        raise ValueError("discount must be in [0, 1]")
    return round(subtotal * (1 + discount), 2)
'''


def run():
    cfg=config();g=Client('https://api.github.com',cfg['GITHUB_REPOSITORY_TOKEN']);repo=cfg['REPOSITORY']
    evidence=PRACTICE/'evidence/autofix-demo.json'
    if evidence.exists():
        print('Existing autofix demo:',json.loads(evidence.read_text())['issue_url']);return
    branch=g.get('/repos/'+repo)['default_branch']
    parent=g.get(f'/repos/{repo}/commits/{branch}')
    entries=g.get(f'/repos/{repo}/git/trees/{parent["commit"]["tree"]["sha"]}?recursive=1')['tree']
    if any(x['path']=='support_demo/pricing.py' for x in entries):
        raise RuntimeError('Managed file already exists; refusing to replace existing source')
    files={'support_demo/pricing.py':BUGGY}
    if not any(x['path']=='CONTRIBUTING.md' for x in entries):
        files['CONTRIBUTING.md']='# Reporting issues\n\nPlease include reproduction steps, expected/actual behavior and environment.\n\nThis repository contains educational AI-automation demonstrations.\n'
    tree=g.post(f'/repos/{repo}/git/trees',{'base_tree':parent['commit']['tree']['sha'],
        'tree':[{'path':k,'mode':'100644','type':'blob','content':v} for k,v in files.items()]})
    commit=g.post(f'/repos/{repo}/git/commits',{'message':'test: seed a reproducible pricing bug for practice 7.2 autofix',
        'tree':tree['sha'],'parents':[parent['sha']]})
    g.request('PATCH',f'/repos/{repo}/git/refs/heads/{branch}',{'sha':commit['sha'],'force':False})
    issue=g.post(f'/repos/{repo}/issues',{
        'title':'Bug: discounted_total adds the discount instead of subtracting it',
        'body':'File: support_demo/pricing.py. Reproduction: discounted_total(100, 0.2) returns 120. Expected: 80. Contract: subtotal >= 0; discount between 0 and 1; round to 2 decimals; invalid inputs raise ValueError. Please fix the arithmetic while preserving validation and the function interface. This is the explicitly authorized practice 7.2 automated fix + review + merge demonstration.',
        'labels':['ai-autofix']})
    data={'repository':repo,'base_branch':branch,'bug_commit':commit['sha'],'issue_id':str(issue['id']),
          'issue_number':issue['number'],'issue_url':issue['html_url'],'buggy_source':BUGGY}
    evidence.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    demo_path=PRACTICE/'evidence/demo.json';demo=json.loads(demo_path.read_text())
    demo['issues']['autofix']={'id':str(issue['id']),'number':issue['number'],'url':issue['html_url']}
    demo_path.write_text(json.dumps(demo,ensure_ascii=False,indent=2)+'\n')
    print('Bug seeded; n8n now owns the fix → review → merge path:',issue['html_url'])


def rounding_case():
    cfg=config();g=Client('https://api.github.com',cfg['GITHUB_REPOSITORY_TOKEN']);repo=cfg['REPOSITORY']
    evidence=PRACTICE/'evidence/autofix-rounding-demo.json'
    if evidence.exists():
        print('Existing clean-run demo:',json.loads(evidence.read_text())['issue_url']);return
    branch=g.get('/repos/'+repo)['default_branch']
    current=g.get(f'/repos/{repo}/contents/support_demo/pricing.py?ref={branch}')
    source=BUGGY.replace('return round(subtotal * (1 + discount), 2)','return subtotal * (1 - discount)')
    commit=g.request('PUT',f'/repos/{repo}/contents/support_demo/pricing.py',{
        'message':'test: seed rounding regression for clean end-to-end automation verification',
        'sha':current['sha'],'branch':branch,'content':base64.b64encode(source.encode()).decode()})
    issue=g.post(f'/repos/{repo}/issues',{
        'title':'Bug: discounted_total does not round monetary totals to two decimals',
        'body':'File: support_demo/pricing.py. Reproduction: discounted_total(49.99, 0.1) returns 44.991. Expected: 44.99. Keep validation subtotal>=0 and 0<=discount<=1, raising ValueError for invalid inputs. Return round(subtotal*(1-discount),2). This second synthetic case verifies a complete uninterrupted fix → tests → PR → independent review → merge run.',
        'labels':['ai-autofix']})
    data={'repository':repo,'bug_commit':commit['commit']['sha'],'issue_id':str(issue['id']),
          'issue_number':issue['number'],'issue_url':issue['html_url'],'buggy_source':source}
    evidence.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    path=PRACTICE/'evidence/demo.json';demo=json.loads(path.read_text())
    demo['issues']['autofix_rounding']={'id':str(issue['id']),'number':issue['number'],'url':issue['html_url']}
    path.write_text(json.dumps(demo,ensure_ascii=False,indent=2)+'\n')
    print('Clean end-to-end rounding case:',issue['html_url'])


if __name__=='__main__':
    if '--rounding-case' in sys.argv:rounding_case()
    else:run()
