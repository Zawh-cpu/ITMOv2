"""Capture real UI screenshots. Login cookies and passwords are never saved."""
import json
import os
from pathlib import Path
import sys

from playwright.sync_api import sync_playwright

PRACTICE = Path(__file__).resolve().parents[1]
ROOT = PRACTICE.parents[1]
sys.path.insert(0, str(ROOT / 'infrastructure/scripts'))
from config import config, admin_url  # noqa: E402
from api import Client  # noqa: E402


def capture():
    cfg = config()
    state = json.loads((ROOT / 'infrastructure/.state.json').read_text())
    demo = json.loads((PRACTICE / 'evidence/demo.json').read_text())
    output = PRACTICE / 'evidence/screenshots'
    output.mkdir(exist_ok=True)
    base = admin_url(cfg)
    with sync_playwright() as playwright:
        launch = {'headless':True, 'args':['--no-sandbox']}
        if os.environ.get('CHROMIUM_EXECUTABLE'):
            launch['executable_path'] = os.environ['CHROMIUM_EXECUTABLE']
        browser = playwright.chromium.launch(**launch)
        context = browser.new_context(viewport={'width':1800,'height':1100}, device_scale_factor=1)
        response = context.request.post(base + '/rest/login', data={
            'emailOrLdapLoginId':cfg['N8N_OWNER_EMAIL'], 'password':cfg['N8N_OWNER_PASSWORD']})
        if not response.ok:
            raise RuntimeError('Could not authenticate to n8n for screenshots')
        page = context.new_page()
        executions = json.loads((PRACTICE / 'evidence/executions.json').read_text())
        primary = next(e for e in executions if e.get('llm_calls') and
                       e.get('Normalize Event', [{}])[0].get('model') == cfg['PRIMARY_MODEL'])
        secondary = next(e for e in executions if e.get('llm_calls') and
                         e.get('Normalize Event', [{}])[0].get('model') == cfg['SECONDARY_MODEL'])
        skipped = next(e for e in reversed(executions) if 'Duplicate Skipped' in e['nodes'])
        recovered = next((e for e in executions if 'Recover Record' in e['nodes']), None)
        tasks = [(primary,'01-primary','Review With Selected Model'),
                 (secondary,'02-secondary','Review With Selected Model'),
                 (skipped,'04-duplicate','Duplicate Skipped')]
        if recovered:
            tasks.append((recovered,'06-recovery','Recover Record'))
        for execution, filename, node in tasks:
            page.goto(base + f'/workflow/{state["workflow_id"]}/executions/{execution["id"]}',
                      wait_until='domcontentloaded')
            page.get_by_text(f'ID#{execution["id"]}', exact=False).wait_for(timeout=30000)
            page.get_by_text(node, exact=True).first.wait_for(timeout=30000)
            page.screenshot(path=str(output / (filename + '-execution.png')),full_page=True)
            wrapper = page.get_by_text(node, exact=True).first.locator(
                'xpath=ancestor::*[contains(@class,"vue-flow__node")][1]')
            wrapper.dblclick(force=True)
            page.get_by_text('Parameters',exact=True).first.wait_for(timeout=15000)
            page.screenshot(path=str(output / (filename + '-node.png')),full_page=True)
            page.keyboard.press('Escape')
        page.goto(base + f'/projects/{state["project_id"]}/datatables/{state["table_id"]}',
                  wait_until='domcontentloaded')
        page.get_by_text(cfg['PRIMARY_MODEL'],exact=True).first.wait_for(timeout=30000)
        page.get_by_text(cfg['SECONDARY_MODEL'],exact=True).first.wait_for(timeout=30000)
        page.screenshot(path=str(output / '03-data-table.png'),full_page=True)
        repository = Client('https://api.github.com', cfg['GITHUB_REPOSITORY_TOKEN']).get(
            '/repos/' + cfg['REPOSITORY'])
        if repository['private']:
            print('GitHub repository is private: inspect Files changed using your GitHub browser session.')
            print('GitHub API evidence and PR links are available; no GitHub UI screenshot is claimed.')
        else:
            page.goto(demo['pr_url'] + '/files',wait_until='domcontentloaded',timeout=30000)
            page.get_by_text('Files changed',exact=False).first.wait_for(timeout=30000)
            page.screenshot(path=str(output / '05-github-files.png'),full_page=True)
        browser.close()
    print('Screenshots saved:',output)


if __name__ == '__main__':
    capture()
