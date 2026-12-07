"""Presentation checks for the refined local screen. No provider calls."""
import csv, io, json
from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest
from acme.interface import (
    batch_metrics, batch_summary, evidence_coverage, evidence_rows, export_batch_csv, export_batch_json,
    export_csv, format_usd, inventory_rows, ledger_payments, load_config, payment_presentation, process_uploads,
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

def test_evidence_coverage_counts_recorded_line_instances():
    recorded={'field_evidence':{'invoice_id':{'value':'A','anchor':'line:1','quote':'Invoice A'},'vendor':{},'amount':{},'due_date':{},'items':[{'item':{'value':'One'},'quantity':{'value':'1'}},{'item':{'value':'Two'},'quantity':{'value':'2'}}]},'extraction':{'fields':[{'field':'invoice_id','status':'verified'},{'field':'vendor','status':'unresolved'},{'field':'items[1].quantity','status':'not recorded'}]}}
    rows=evidence_rows(recorded)
    coverage=evidence_coverage(rows)
    assert coverage['total']==8
    assert coverage['verified']==1
    assert coverage['unsupported']==1
    assert coverage['missing']==6
    assert format_usd(None)=='unavailable'
    assert format_usd('125')=='$125.00'

def test_real_results_keep_verified_coverage_and_machine_amounts(tmp_path):
    results=process_uploads([('clean.txt', CLEAN), ('mismatch.json', MISMATCH)], cfg(tmp_path), 'Offline Demonstration')
    clean, mismatch=results
    coverage=evidence_coverage(evidence_rows(clean))
    assert coverage['verified']==coverage['total']==6
    assert evidence_coverage(evidence_rows(mismatch))['total']==6
    assert inventory_rows(clean)[0]['difference']==13
    assert inventory_rows(mismatch)[0]['difference']==-15
    body=list(csv.DictReader(io.StringIO(export_csv(results))))
    assert body[0]['amount']=='125.00'
    assert body[0]['provider_responses']=='unavailable'
    rendered=json.loads(export_batch_json(results, ledger_payments(tmp_path)))
    metrics=batch_metrics(results)
    assert rendered['batch']['new_simulated_payment_amount']==metrics['simulated_payment_amount']=='125.00'
    assert rendered['batch']['provider_responses'] is None
    assert rendered['ledger']['payment_count']==1
    assert rendered['ledger']['payment_amount']=='125.00'
    assert 'persistent ledger' in rendered['ledger']['label']

def test_duplicate_batch_does_not_increase_the_new_payment_or_the_ledger(tmp_path):
    process_uploads([('clean.txt', CLEAN)], cfg(tmp_path), 'Offline Demonstration')
    second=process_uploads([('clean.txt', CLEAN)], cfg(tmp_path), 'Offline Demonstration')
    ledger=ledger_payments(tmp_path)
    summary=batch_summary(second, ledger)
    assert second[0]['status']=='duplicate'
    assert summary['batch']['new_simulated_payment_amount']=='0'
    assert summary['batch']['new_simulated_payment_count']==0
    assert summary['ledger']['payment_count']==1
    assert summary['ledger']['payment_amount']=='125.00'
    presented=payment_presentation(second[0], ledger)
    assert presented['newly_paid_display']=='$0.00'
    assert presented['ledger_confirms_receipt'] is True
    assert 'historical snapshot' in presented['identity_note']
    table=list(csv.DictReader(io.StringIO(export_batch_csv(second, ledger))))
    assert table[0]['new_simulated_payment_amount']==summary['batch']['new_simulated_payment_amount']
    assert table[0]['ledger_payment_amount']=='125.00'
    assert table[0]['provider_responses']=='unavailable'

def test_unsupported_upload_still_makes_no_payment(tmp_path):
    result=process_uploads([('notes.bin', b'not an invoice')], cfg(tmp_path), 'Offline Demonstration')[0]
    assert result['status']=='held' and 'input_or_evidence_gap' in result['reason_codes']
    assert ledger_payments(tmp_path)['count']==0
    assert payment_presentation(result, ledger_payments(tmp_path))['newly_paid_display']=='No payment'

def test_refined_screen_renders_a_real_offline_result(tmp_path):
    at=AppTest.from_file(str(ROOT/'streamlit_app.py'), default_timeout=30)
    at.run()
    at.sidebar.text_input(key='runtime_dir').set_value(str(tmp_path))
    at.file_uploader[0].set_value([('clean.txt', CLEAN, 'text/plain')]).run()
    assert ledger_payments(tmp_path)['available'] is False or ledger_payments(tmp_path)['count'] in (None, 0)
    at.button(key='process').click().run()
    visible=json.dumps([getattr(item, 'value', '') for item in list(at.markdown)+list(at.metric)+list(at.dataframe)], default=str)
    assert '$125.00' in visible
    assert 'Unavailable' in visible
    assert 'offline simulation' in visible
    at.run()
    assert ledger_payments(tmp_path)['count']==1
