"""Capture actual n8n executions/tables without exporting authentication cookies."""
import json
import os
from pathlib import Path
import sys

from playwright.sync_api import sync_playwright

PRACTICE=Path(__file__).resolve().parents[1];ROOT=PRACTICE.parents[1]
sys.path.insert(0,str(ROOT/'infrastructure/scripts'))
from config import config,admin_url,INFRA
from api import n8n_client


def capture():
    cfg=config();client=n8n_client();state=json.loads((INFRA/'.practice72-state.json').read_text())
    runs=json.loads((PRACTICE/'evidence/executions.json').read_text())
    output=PRACTICE/'evidence/screenshots';output.mkdir(exist_ok=True)
    tasks=[]
    for kind in ['bug','task','feature','unknown']:
        run=next(e for e in runs if e['workflow']=='issues' and e['status']=='success' and e.get('Route Classification',[{}])[0].get('route')==kind)
        tasks.append((run,'01-'+kind,'Route Classification'))
    classifier=next(e for e in runs if e['workflow']=='classifier' and e['status']=='success')
    tasks.append((classifier,'02-classifier','Classification Output'))
    duplicate=next((e for e in runs if e.get('Duplicate Issue Skipped') and 'Execute Autofix' not in e['nodes']),None)
    if duplicate:tasks.append((duplicate,'03-duplicate','Duplicate Issue Skipped'))
    reports=[e for e in runs if e['workflow']=='weekly' and e.get('Assemble Report')]
    if reports:
        report=next((e for e in reports if e['status']=='success'),reports[0])
        tasks.extend([(report,'04-statistics','Group Statistics'),(report,'05-delta','Compute Delta'),
                      (report,'06-annotation','Assemble Report')])
        if report['status']=='success':
            tasks.extend([(report,'07-gmail','Send Gmail Report'),
                          (report,'07-sent-record','Mark Report Sent')])
    fixed=next((e for e in runs if e['workflow']=='autofix' and e['status']=='success' and 'Generate Fix' in e['nodes']),None)
    fixed=fixed or next((e for e in runs if e['workflow']=='autofix' and e['status']=='success'),None)
    if fixed:
        tasks.extend([(fixed,'08-review','AI Review Decision'),(fixed,'09-merged-tests','Verify Main Tests'),
                      (fixed,'10-fixed-record','Save Fixed Issue')])
    if '--tables-only' in sys.argv:
        tasks=[]
    elif '--reports-only' in sys.argv:
        tasks=[t for t in tasks if t[0]['workflow']=='weekly']
    proof_path=PRACTICE/'evidence/gmail-delivery.json'
    proof=json.loads(proof_path.read_text()) if proof_path.exists() else None
    if proof and '--tables-only' not in sys.argv:
        tasks.append(({'id':proof['verification_execution_id'],'workflow_id':proof['verification_workflow_id']},
                      '07-receipt','Read Exact Report'))
    with sync_playwright() as p:
        opts={'headless':True,'args':['--no-sandbox']}
        if os.environ.get('CHROMIUM_EXECUTABLE'):opts['executable_path']=os.environ['CHROMIUM_EXECUTABLE']
        browser=p.chromium.launch(**opts)
        context=browser.new_context(viewport={'width':1800,'height':1100})
        context.add_cookies([{'name':c.name,'value':c.value,'domain':c.domain,'path':c.path,'secure':c.secure,'httpOnly':True} for c in client.cookies])
        page=context.new_page();base=admin_url(cfg)
        for run,name,node in tasks:
            workflow_id=run.get('workflow_id') or state['ids'][run['workflow']]
            page.goto(base+f'/workflow/{workflow_id}/executions/{run["id"]}',wait_until='domcontentloaded')
            page.get_by_text('ID#'+run['id'],exact=False).wait_for(timeout=30000)
            fit=page.locator('[data-test-id="zoom-to-fit"]')
            if fit.count():fit.click()
            label=page.get_by_text(node,exact=True).first;label.wait_for(timeout=30000)
            page.screenshot(path=str(output/(name+'-execution.png')),full_page=True)
            wrapper=label.locator('xpath=ancestor::*[contains(@class,"vue-flow__node")][1]')
            wrapper.dblclick(force=True)
            page.get_by_text('Parameters',exact=True).first.wait_for(timeout=15000)
            page.screenshot(path=str(output/(name+'-node.png')),full_page=True)
            page.keyboard.press('Escape')
        for name,tid in state['tables'].items():
            page.goto(base+f'/projects/{state["project_id"]}/datatables/{tid}',wait_until='domcontentloaded')
            page.get_by_text('Add Row',exact=True).wait_for(timeout=30000)
            page.get_by_text(cfg['REPOSITORY'],exact=True).filter(visible=True).first.wait_for(timeout=30000)
            page.screenshot(path=str(output/(name+'.png')),full_page=True)
        preview=PRACTICE/'evidence/report-preview.html'
        if preview.exists():
            page.goto(preview.as_uri(),wait_until='domcontentloaded')
            page.locator('h1').wait_for()
            page.evaluate("label => { const p=document.createElement('p');p.textContent=label;p.style='padding:12px;background:#fff3cd;font-weight:bold';document.body.prepend(p); }",
                          'Предпросмотр из execution n8n. Подтверждение доставки — gmail-delivery.json.' if proof else
                          'Предпросмотр из execution n8n. Доставка Gmail пока не подтверждена.')
            page.screenshot(path=str(output/'report-preview.png'),full_page=True)
        received=PRACTICE/'evidence/gmail-received.html'
        if proof and received.exists():
            page.goto(received.as_uri(),wait_until='domcontentloaded')
            page.locator('h1').wait_for()
            page.evaluate("label => { const p=document.createElement('p');p.textContent=label;p.style='padding:12px;background:#d1e7dd;font-weight:bold';document.body.prepend(p); }",
                          'Полученное письмо: HTML прочитан через Gmail API, INBOX. Message ID: '+proof['message_id']+
                          '. Проверка n8n #'+proof['verification_execution_id']+'. Это содержимое письма, не интерфейс Gmail.')
            page.screenshot(path=str(output/'gmail-received.png'),full_page=True)
        browser.close()
    print('Real n8n screenshots:',output)


if __name__=='__main__':capture()
