"""Mocked provider-failure diagnostics. No live API request."""
import io, json, sqlite3
from decimal import Decimal
from pathlib import Path
from urllib.error import HTTPError
import pytest
from acme.contracts import ModelError
from acme.interface import batch_summary, execution_metrics, failure_explanation, format_duration, load_config, process_uploads, stages
from acme.model import Grok, classify_transport_error
from acme.workflow import Workflow

ROOT=Path(__file__).resolve().parents[1]
CLEAN=ROOT/'data'/'fixtures'/'clean.txt'

@pytest.fixture(autouse=True)
def no_http(monkeypatch):
    monkeypatch.delenv('XAI_API_KEY', raising=False)
    def deny(*args, **kwargs):
        pytest.fail('Unexpected HTTP access')
    monkeypatch.setattr('urllib.request.OpenerDirector.open', deny)

def cfg(tmp):
    return load_config(ROOT/'config.example.json', tmp).model_copy(update={'allow_external_evidence':True,'invoice_root':str(ROOT/'data')})

def _http(code, request_id='req-1', body=b'private-body'):
    headers={'x-request-id':request_id,'Authorization':'Bearer test-only-not-real'}
    return HTTPError('https://api.x.ai/v1/responses', code, 'status', headers, io.BytesIO(body))

def _run(tmp, monkeypatch, transport):
    monkeypatch.setenv('XAI_API_KEY','test-only-not-real')
    workflow=Workflow(cfg(tmp), mode='grok', model_factory=lambda trace: Grok(cfg(tmp), trace, transport=transport))
    return workflow.run(CLEAN)

def _payments(tmp):
    database=Path(tmp)/'inventory.db'
    if not database.exists(): return []
    with sqlite3.connect(database) as db:
        return db.execute('SELECT payment_id FROM payments').fetchall()

def test_classifier_keeps_status_and_drops_secrets():
    billing=classify_transport_error(_http(402, 'bill-1'))
    assert billing['status_code']==402 and billing['category']=='billing' and billing['transient'] is False
    assert billing['request_id']=='bill-1'
    assert 'Bearer' not in json.dumps(billing) and 'private-body' not in json.dumps(billing)
    timed=classify_transport_error(TimeoutError('timed out'))
    assert timed['category']=='provider_unavailable' and timed['transient'] is True and 'status_code' not in timed
    from urllib.error import URLError
    unspecified=classify_transport_error(URLError('unspecified'))
    assert unspecified['category']=='unknown' and unspecified['transient'] is None and unspecified['reason_type']=='str'
    assert 'unspecified' not in json.dumps(unspecified)
    unclassified=failure_explanation({'category':'unknown','status_code':418,'transient':None})
    assert 'HTTP 418' in unclassified and 'was not available' not in unclassified and 'rate limit' not in unclassified.lower()

def test_permanent_http_failure_holds_without_a_second_call_or_payment(tmp_path, monkeypatch):
    calls={'n':0}
    def transport(body, timeout):
        calls['n']+=1
        raise _http(401, 'auth-9')
    result=_run(tmp_path, monkeypatch, transport)
    assert calls['n']==1
    assert result['mode']=='grok_live' and result['status']=='held'
    assert result['reason_codes']==['model_failure']
    assert result['provider_failure']['category']=='authentication'
    assert result['provider_failure']['status_code']==401
    assert result['provider_failure']['role']=='extraction'
    assert result['provider_failure']['attempt']==1
    assert result['payment'] is None and _payments(tmp_path)==[]
    text=failure_explanation(result['provider_failure'])
    assert 'credential' in text and 'rate limit' not in text.lower()
    assert 'Offline mode was not substituted.' in text
    assert 'test-only-not-real' not in json.dumps(result)

def test_transient_http_failure_uses_only_the_existing_extraction_repeat(tmp_path, monkeypatch):
    calls={'n':0}
    def transport(body, timeout):
        calls['n']+=1
        raise _http(429, 'rate-2')
    result=_run(tmp_path, monkeypatch, transport)
    assert calls['n']==2
    assert result['status']=='held' and result['mode']=='grok_live'
    assert result['provider_failure']['category']=='rate_limit' and result['provider_failure']['transient'] is True
    assert result['correction_count']==0 and result['payment'] is None and _payments(tmp_path)==[]
    rows={row['stage']:row for row in stages(result)}
    assert rows['Extraction retry']['progress']=='completed'
    assert rows['Review correction']['progress']=='not_reached'

def test_timeout_uses_one_extraction_repeat_without_an_invented_cause(tmp_path, monkeypatch):
    calls={'n':0}
    def transport(body, timeout):
        calls['n']+=1
        raise TimeoutError('no status')
    result=_run(tmp_path, monkeypatch, transport)
    assert calls['n']==2
    assert result['provider_failure']['category']=='provider_unavailable'
    assert result['provider_failure']['transient'] is True
    assert 'status_code' not in result['provider_failure']
    text=failure_explanation(result['provider_failure']).lower()
    for claimed in ('rate limit','billing','credential','invalid','dns'):
        assert claimed not in text
    assert 'Offline mode was not substituted.' in failure_explanation(result['provider_failure'])
    assert result['mode']=='grok_live' and result['status']=='held' and result['payment'] is None

def test_generic_model_error_still_uses_one_extraction_repeat(tmp_path):
    calls={'n':0}
    class Boom:
        def extract(self, evidence, feedback=None):
            calls['n']+=1
            raise ModelError('provider unavailable')
    result=Workflow(cfg(tmp_path), mode='grok', model_factory=lambda trace: Boom()).run(CLEAN)
    assert calls['n']==2
    assert result['mode']=='grok_live' and result['status']=='held' and result['payment'] is None

def test_stage_progress_separates_a_completed_approval_from_a_failed_critique():
    result={'status':'held','reason_codes':['model_failure'],'approval':None,'critique':None,'correction_count':0,'payment':None,'trace':[
        {'event':'retrieved'},{'event':'role_started','role':'extraction'},{'event':'role_completed','role':'extraction'},
        {'event':'tool_requested'},{'event':'tool_result_delivered'},
        {'event':'role_started','role':'approval'},{'event':'approval_recommendation','decision':'approve','reason_code':'all_checks_pass'},
        {'event':'role_started','role':'critique'},{'event':'model_failure','attempt':5,'error_type':'HTTPError'},
    ]}
    rows={row['stage']:row for row in stages(result)}
    assert rows['Approval decision']['progress']=='completed' and rows['Approval decision']['state']=='executed'
    assert 'approve' in rows['Approval decision']['detail']
    assert rows['Verification decision']['progress']=='failed'
    assert rows['Review correction']['progress']=='not_reached'
    mismatch={'status':'held','correction_count':0,'payment':None,'trace':[
        {'event':'role_started','role':'extraction'},{'event':'model_failure','attempt':1},
        {'event':'correction_requested','role':'ingestion','attempt':1},
        {'event':'role_started','role':'extraction'},{'event':'model_failure','attempt':2},
    ]}
    rows={row['stage']:row for row in stages(mismatch)}
    assert rows['Extraction']['progress']=='failed'
    assert rows['Extraction retry']['progress']=='completed'
    assert rows['Review correction']['progress']=='not_reached'
    assert rows['Approval decision']['progress']=='not_reached'

def test_completed_rejection_remains_a_completed_decision(tmp_path):
    result=process_uploads([('mismatch.json', (ROOT/'data'/'fixtures'/'mismatch.json').read_bytes())], load_config(ROOT/'config.example.json', tmp_path), 'Offline Demonstration')[0]
    rows={row['stage']:row for row in stages(result)}
    assert result['status']=='rejected'
    assert rows['Verification decision']['progress']=='completed'
    assert rows['Financial disposition']['progress']=='completed'
    assert rows['Verification decision']['progress']!='failed'

def test_partial_provider_totals_keep_recorded_cost_and_label_the_gap():
    recorded=[
        {'event':'provider_response_received','elapsed_ms':3017,'usage':{'total_tokens':2315,'cost_in_usd_ticks':36340000}},
        {'event':'provider_response_received','elapsed_ms':1243,'usage':{'total_tokens':1481,'cost_in_usd_ticks':13460000}},
        {'event':'provider_response_received','elapsed_ms':745,'usage':{'total_tokens':1587,'cost_in_usd_ticks':16900000}},
        {'event':'provider_response_received','elapsed_ms':5134,'usage':{'total_tokens':3419,'cost_in_usd_ticks':85460000}},
    ]
    clean={'model_calls':5,'elapsed_ms':10323.42,'status':'held','invoice':{},'trace':recorded}
    mismatch={'model_calls':2,'elapsed_ms':302.33,'status':'held','invoice':{},'trace':[]}
    summary=batch_summary([clean, mismatch], {'available':True,'count':1,'amount':'125.00','payments':[]})
    assert summary['batch']['provider_responses']==4
    assert summary['batch']['total_tokens']==8802
    assert summary['batch']['cost_ticks']==152160000
    assert Decimal(summary['batch']['api_cost_usd'])==Decimal('0.015216')
    assert summary['batch']['provider_measurement']=='partial'
    assert execution_metrics(mismatch)['provider_measurement']=='unavailable'
    assert execution_metrics(mismatch)['cost_ticks'] is None
    assert format_duration(10625.75)=='10.63 s'
    assert format_duration(302.33)=='302 ms'
