"""Local interface acceptance. Offline workflow only; no live provider call."""
import csv, io, json, sqlite3
from decimal import Decimal
from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest
from acme.interface import (
    batch_metrics, evidence_rows, export_csv, export_json, inventory_rows, load_config,
    mode_label, process_paths, process_uploads, role_view, stages, workflow_mode,
)

ROOT=Path(__file__).resolve().parents[1]
CLEAN=(ROOT/'data'/'fixtures'/'clean.txt').read_bytes()
MISMATCH=(ROOT/'data'/'fixtures'/'mismatch.json').read_bytes()

@pytest.fixture(autouse=True)
def no_http(monkeypatch):
    monkeypatch.delenv('XAI_API_KEY', raising=False)
    def deny(*args, **kwargs):
        pytest.fail('Unexpected HTTP access')
    monkeypatch.setattr('urllib.request.OpenerDirector.open', deny)

def cfg(tmp):
    return load_config(ROOT/'config.example.json', tmp)

def payments(tmp):
    database=Path(tmp)/'inventory.db'
    if not database.exists(): return []
    with sqlite3.connect(database) as db:
        return db.execute('SELECT invoice_id, amount, payment_id FROM payments').fetchall()

def test_workflow_invocation_uses_the_existing_runner(tmp_path):
    result=process_paths([ROOT/'data'/'fixtures'/'clean.txt'], cfg(tmp_path), 'offline')[0]
    assert result['mode']=='offline_mock'
    assert result['status']=='paid_mock'
    assert result['invoice']['invoice_id']=='DEMO-001'
    assert workflow_mode('Offline Demonstration')=='offline'
    assert workflow_mode('Grok Live')=='grok'

def test_single_and_multiple_uploads(tmp_path):
    one=process_uploads([('clean.txt', CLEAN)], cfg(tmp_path), 'Offline Demonstration')
    assert len(one)==1 and one[0]['status']=='paid_mock' and one[0]['mode']=='offline_mock'
    fresh=process_uploads([('clean.txt', CLEAN), ('mismatch.json', MISMATCH)], cfg(tmp_path/'fresh'), 'Offline Demonstration')
    assert [item['status'] for item in fresh]==['paid_mock','rejected']
    assert 'stock_mismatch' in fresh[1]['reason_codes']
    assert fresh[1]['payment'] is None
    assert len(payments(tmp_path/'fresh'))==1

def test_evidence_inventory_and_roles(tmp_path):
    paid, rejected=process_uploads([('clean.txt', CLEAN), ('mismatch.json', MISMATCH)], cfg(tmp_path), 'Offline Demonstration')
    evidence={row['field']:row for row in evidence_rows(paid)}
    assert evidence['invoice_id']['status']=='verified'
    assert evidence['invoice_id']['value']=='DEMO-001'
    assert evidence['invoice_id']['quote']
    assert evidence['items[0].item']['value']=='WidgetA'
    assert evidence['items[0].quantity']['anchor']
    stock=inventory_rows(paid)[0]
    assert stock['requested']==2 and stock['available']==15 and stock['difference']==13
    assert stock['source']=='sqlite:inventory/item=WidgetA' and stock['call_id']
    assert stock['validation']=='passed'
    roles=role_view(paid)
    assert roles['approval']['decision']=='approve'
    assert roles['critique']['accepted'] is True and roles['critique']['disposition']=='approve'
    mismatch_stock=inventory_rows(rejected)[0]
    assert mismatch_stock['requested']==20 and mismatch_stock['available']==5 and mismatch_stock['difference']==-15
    assert mismatch_stock['validation']=='failed'
    assert role_view(rejected)['approval']['decision']=='reject'
    assert role_view(rejected)['critique']['disposition']=='reject'
    names=[stage['stage'] for stage in stages(paid)]
    assert names[0]=='Document ingestion and evidence retrieval'
    assert stages(paid)[-1]['state']=='executed'

def test_batch_metrics_ignore_nonpayments_and_missing_provider_data(tmp_path):
    results=process_uploads([('clean.txt', CLEAN), ('mismatch.json', MISMATCH)], cfg(tmp_path), 'Offline Demonstration')
    metrics=batch_metrics(results)
    assert metrics['processed']==2 and metrics['paid_mock']==1 and metrics['rejected']==1
    assert metrics['simulated_payment_amount']=='125.00'
    assert metrics['provider_responses'] is None and metrics['cost_ticks'] is None and metrics['api_cost_usd'] is None
    assert metrics['average_application_ms'] is not None
    paid=dict(results[0])
    paid['status']='duplicate'
    again=batch_metrics([paid])
    assert again['duplicate']==1 and again['simulated_payment_amount']=='0'
    missing=dict(results[0])
    missing.pop('elapsed_ms')
    assert batch_metrics([missing])['average_application_ms'] is None
    priced={'trace':[{'event':'provider_response_received','elapsed_ms':10,'usage':{'total_tokens':4,'cost_in_usd_ticks':20000000000}},{'event':'provider_response_received','elapsed_ms':5,'usage':{'total_tokens':1,'cost_in_usd_ticks':10000000000}}],'elapsed_ms':30,'status':'held','invoice':{'amount':'9.00'}}
    cost=batch_metrics([priced])
    assert cost['provider_responses']==2 and cost['provider_latency_ms']==15 and cost['total_tokens']==5
    assert cost['api_cost_usd']==Decimal('3')
    unknown={'trace':[{'event':'provider_response_received','elapsed_ms':10,'usage':{'total_tokens':4}}],'elapsed_ms':12,'status':'held','invoice':{}}
    assert batch_metrics([unknown])['cost_ticks'] is None
    assert batch_metrics([unknown])['simulated_payment_amount']=='0'

def test_duplicate_submission_does_not_pay_twice(tmp_path):
    first=process_uploads([('clean.txt', CLEAN)], cfg(tmp_path), 'Offline Demonstration')
    second=process_uploads([('clean.txt', CLEAN)], cfg(tmp_path), 'Offline Demonstration')
    assert first[0]['status']=='paid_mock' and second[0]['status']=='duplicate'
    rows=payments(tmp_path)
    assert len(rows)==1 and rows[0][0]=='demo-001' and rows[0][1]=='125.00'

def test_invalid_upload_is_held(tmp_path):
    result=process_uploads([('notes.bin', b'not an invoice')], cfg(tmp_path), 'Offline Demonstration')[0]
    assert result['status']=='held'
    assert 'input_or_evidence_gap' in result['reason_codes']
    assert result['payment'] is None and payments(tmp_path)==[]
    assert stages(result)[1]['state']=='not executed'

def test_exports_and_mode_labels(tmp_path):
    results=process_uploads([('clean.txt', CLEAN)], cfg(tmp_path), 'Offline Demonstration')
    body=json.loads(export_json(results))
    assert body[0]['summary']['status']=='paid_mock'
    assert body[0]['summary']['mode']=='offline_mock'
    assert body[0]['evidence'][0]['quote']
    assert body[0]['inventory'][0]['available']==15
    assert 'XAI_API_KEY' not in export_json(results)
    table=list(csv.DictReader(io.StringIO(export_csv(results))))
    assert table[0]['invoice_id']=='DEMO-001' and table[0]['status']=='paid_mock'
    assert table[0]['provider_responses']=='unavailable'
    assert table[0]['cost_ticks']=='unavailable'
    assert mode_label('grok_live')=='Grok Live'
    assert mode_label('offline_mock')=='Offline Demonstration'

def _app(tmp):
    at=AppTest.from_file(str(ROOT/'streamlit_app.py'), default_timeout=30)
    at.run()
    at.sidebar.text_input(key='runtime_dir').set_value(str(tmp))
    return at

def test_streamlit_starts_offline_and_does_not_process_on_rerun(tmp_path):
    at=_app(tmp_path)
    assert at.title[0].value=='ACME Invoice Intelligence'
    assert any('simulated' in item.value.lower() for item in at.caption)
    assert at.sidebar.radio[0].value=='Offline Demonstration'
    assert any('does not run the workflow' in item.value for item in at.info)
    at.run()
    assert payments(tmp_path)==[]
    at.sidebar.radio[0].set_value('Grok Live').run()
    assert at.sidebar.radio[0].value=='Grok Live'
    assert any(item.value=='Grok Live' for item in at.markdown)
    at.file_uploader[0].set_value([('clean.txt', CLEAN, 'text/plain')]).run()
    at.button(key='process').click().run()
    assert any('acknowledgment' in item.value for item in at.error)
    assert payments(tmp_path)==[]

def test_streamlit_processes_one_invoice_and_a_repeated_click_is_a_duplicate(tmp_path):
    at=_app(tmp_path)
    at.file_uploader[0].set_value([('clean.txt', CLEAN, 'text/plain')]).run()
    assert any('ready' in item.value for item in at.markdown)
    assert payments(tmp_path)==[]
    at.button(key='process').click().run()
    assert any('Simulated payment' in item.value or getattr(item, 'value', '')=='Simulated payment' for item in list(at.markdown)+list(at.metric))
    rendered=json.dumps([getattr(item, 'value', '') for item in at.markdown], default=str)
    assert 'DEMO-001' in rendered or any('DEMO-001' in str(getattr(frame, 'value', '')) for frame in at.dataframe)
    assert len(payments(tmp_path))==1
    at.run()
    assert len(payments(tmp_path))==1
    at.button(key='process').click().run()
    assert len(payments(tmp_path))==1
    assert any('Duplicate' in str(getattr(item, 'value', '')) for item in list(at.markdown)+list(at.metric)+list(at.dataframe))
