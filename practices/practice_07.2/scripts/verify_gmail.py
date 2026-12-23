"""Read only the report's exact Gmail ID through its native n8n credential."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
import time

PRACTICE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PRACTICE.parents[1] / 'infrastructure/scripts'))
from api import n8n_client, execution_data
from config import INFRA
from n8n_builder import Workflow


def verify(report_execution):
    client = n8n_client()
    state = json.loads((INFRA / '.practice72-state.json').read_text())
    report = client.get('/rest/executions/' + report_execution)['data']
    if report['status'] != 'success':
        raise RuntimeError('Report execution must have succeeded first')
    runs = execution_data(report['data'])['resultData']['runData']
    output = lambda name: runs[name][-1]['data']['main'][0][0]['json']
    sent = output('Send Gmail Report')
    expected = output('Assemble Report')
    workflow = Workflow('Practice 7.2 Gmail Receipt Verification')
    workflow.node('Manual Receipt Check', 'n8n-nodes-base.manualTrigger', {})
    workflow.node('Read Exact Report', 'n8n-nodes-base.gmail', {
        'resource': 'message', 'operation': 'get', 'messageId': sent['id'],
        'simple': False, 'options': {}}, 2.1, credentials={
            'gmailOAuth2': {'id': state['ids']['gmail'], 'name': 'Practice 7.2 Gmail'}})
    workflow.path('Manual Receipt Check', 'Read Exact Report')
    spec = workflow.build()
    listing = client.get('/rest/workflows')['data']
    listing = listing['data'] if isinstance(listing, dict) else listing
    existing = next((w for w in listing if w['name'] == spec['name']), None)
    if existing:
        previous = client.get('/rest/workflows/' + existing['id'])['data']
        saved = client.request('PATCH', '/rest/workflows/' + existing['id'],
                               {**spec, 'versionId': previous['versionId']})['data']
    else:
        saved = client.post('/rest/workflows', {**spec, 'projectId': state['project_id']})['data']
    execution_id = client.post('/rest/workflows/' + saved['id'] + '/run', {
        'triggerToStartFrom': {'name': 'Manual Receipt Check'}})['data']['executionId']
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        detail = client.get('/rest/executions/' + execution_id)['data']
        if detail['status'] in ('success', 'error', 'canceled', 'crashed'):
            break
        time.sleep(1)
    if detail['status'] != 'success':
        raise RuntimeError('Receipt verification did not succeed; inspect n8n execution ' + execution_id)
    received = execution_data(detail['data'])['resultData']['runData']['Read Exact Report'][-1]['data']['main'][0][0]['json']
    html = received.get('html', '')
    labels = received.get('labelIds', [])
    if received.get('id') != sent['id'] or 'INBOX' not in labels:
        raise RuntimeError('Message is not confirmed in this account INBOX')
    if not html or html.strip() != expected['html'].strip():
        raise RuntimeError('Received HTML differs from the generated report')
    evidence = PRACTICE / 'evidence'
    (evidence / 'gmail-received.html').write_text(html)
    proof = {'verified_at': datetime.now(timezone.utc).isoformat(),
             'report_execution_id': report_execution, 'verification_execution_id': execution_id,
             'verification_workflow_id': saved['id'], 'message_id': sent['id'],
             'label_ids': labels, 'in_inbox': True, 'html_matches_report': True,
             'html_sha256': hashlib.sha256(html.strip().encode()).hexdigest(),
             'subject': received.get('subject'), 'date': received.get('date'),
             'method': 'Native Gmail Get, exact sent message ID; no mailbox search or token export'}
    (evidence / 'gmail-delivery.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n')
    portable = {k: saved.get(k, {}) for k in ('name', 'nodes', 'connections', 'settings', 'pinData')}
    for node in portable['nodes']:
        for ref in node.get('credentials', {}).values():
            ref['id'] = 'SET_GMAILOAUTH2_CREDENTIAL'
    (PRACTICE / 'workflows/receipt-check.json').write_text(json.dumps(portable, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(proof, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('report_execution', help='Successful Weekly Report execution ID')
    verify(parser.parse_args().report_execution)
