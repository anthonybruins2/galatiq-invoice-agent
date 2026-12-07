"""Website order, partial validation, and read-only scoring. No provider request is sent."""
import json, random, sqlite3
from decimal import Decimal
from pathlib import Path
import pytest
from acme.contracts import Config
from acme.interface import execution_configuration, load_config, process_uploads, processing_order
from acme.workflow import Workflow

ROOT=Path(__file__).resolve().parents[1]
CLEAN=(ROOT/'data'/'fixtures'/'clean.txt').read_text(encoding='utf-8')

@pytest.fixture(autouse=True)
def no_http(monkeypatch):
    monkeypatch.delenv('XAI_API_KEY', raising=False)
    def deny(*args, **kwargs):
        pytest.fail('Unexpected HTTP access')
    monkeypatch.setattr('urllib.request.OpenerDirector.open', deny)

def cfg(tmp):
    return load_config(ROOT/'config.example.json', tmp)

def text(iid, vendor='Example Supplier', amount='$125.00', due='2027-01-15', line='WidgetA x 2'):
    body=CLEAN.replace('DEMO-001', iid).replace('Example Supplier', vendor).replace('$125.00', amount).replace('2027-01-15', due).replace('WidgetA x 2', line)
    return body.encode()

def payments(tmp):
    database=Path(tmp)/'inventory.db'
    with sqlite3.connect(database) as db:
        return [(row[0], Decimal(row[1]), row[2]) for row in db.execute('SELECT invoice_id, amount, payment_id FROM payments ORDER BY created')]

def run_document(tmp, name, body):
    root=Path(tmp)/'docs'
    root.mkdir(parents=True, exist_ok=True)
    path=root/name
    path.write_text(body, encoding='utf-8')
    loaded=cfg(Path(tmp)/'runtime').model_copy(update={'invoice_root':str(root)})
    return Workflow(loaded).run(path)

def test_processing_order_sorts_reversed_and_randomized_uploads(tmp_path):
    names=['m.txt','a.txt','z.txt']
    uploads=[(name, text(f'SYN-ORD-{index}')) for index, name in enumerate(names)]
    reversed_results=process_uploads(list(reversed(uploads)), cfg(tmp_path/'rev'), 'Offline Demonstration')
    shuffled=uploads[:]
    random.Random(7).shuffle(shuffled)
    shuffled_results=process_uploads(shuffled, cfg(tmp_path/'mix'), 'Offline Demonstration')
    assert [row['file'] for row in reversed_results]==processing_order(names)
    assert [row['file'] for row in shuffled_results]==sorted(names)

def test_one_shared_workflow_and_scheduler_serves_the_batch(tmp_path, monkeypatch):
    created=[]
    real=Workflow
    def spy(*args, **kwargs):
        workflow=real(*args, **kwargs)
        created.append(workflow)
        return workflow
    monkeypatch.setattr('acme.interface.Workflow', spy)
    process_uploads([('b.txt', text('SYN-SHARE-2')), ('a.txt', text('SYN-SHARE-1'))], cfg(tmp_path), 'Offline Demonstration')
    assert len(created)==1 and created[0].pace is not None

def test_filename_order_preserves_duplicate_and_revision_policy(tmp_path):
    original=text('SYN-REV-1')
    revised=text('SYN-REV-1', amount='$200.00')
    duplicate=process_uploads([('m-copy.txt', original), ('a-first.txt', original)], cfg(tmp_path/'dup'), 'Offline Demonstration')
    assert [row['file'] for row in duplicate]==['a-first.txt','m-copy.txt']
    assert duplicate[0]['status']=='paid_mock' and duplicate[1]['status']=='duplicate'
    assert duplicate[1]['payment']['payment_id']==duplicate[0]['payment']['payment_id']
    assert len(payments(tmp_path/'dup'))==1
    revised_run=process_uploads([('z-revised.txt', revised), ('a-original.txt', original)], cfg(tmp_path/'rev'), 'Offline Demonstration')
    assert [row['file'] for row in revised_run]==['a-original.txt','z-revised.txt']
    assert revised_run[0]['status']=='paid_mock'
    assert revised_run[1]['status']=='held' and 'revision_conflict' in revised_run[1]['reason_codes']
    assert len(payments(tmp_path/'rev'))==1

def test_execution_configuration_reads_the_loaded_values():
    loaded=Config(model='grok-4.7', allow_external_evidence=True, min_request_interval_seconds=6, max_requests_per_window=10, request_window_seconds=60, max_tokens_per_window=0, token_window_seconds=60, rate_limit_backoff_seconds=30, rate_limit_backoff_cap_seconds=60, timeout_seconds=30, run_deadline_seconds=180, max_model_calls=8, high_value_threshold='10000.00')
    rows={row['label']:row['value'] for row in execution_configuration(loaded, 'Grok Live', False)}
    assert rows['Model']==loaded.model
    assert rows['External evidence']=='authorized'
    assert rows['Provider credential']=='not configured'
    assert rows['Minimum request interval']==f'{loaded.min_request_interval_seconds} seconds'
    assert rows['Maximum requests per window']=='10'
    assert rows['Token budget per window']=='unset'
    assert rows['Fallback backoff']==f'{loaded.rate_limit_backoff_seconds} seconds, cap {loaded.rate_limit_backoff_cap_seconds} seconds'
    assert rows['Provider timeout']==f'{loaded.timeout_seconds} seconds'
    assert rows['Document deadline']==f'{loaded.run_deadline_seconds} seconds'
    assert rows['Maximum model calls']==str(loaded.max_model_calls)
    assert rows['High-value threshold']=='$10,000.00'
    assert rows['Payments']=='simulated'
    assert rows['Offline fallback']=='disabled'
    assert 'xai-' not in json.dumps(rows)

def test_partial_validation_reports_zero_stock_beside_a_relative_due_date(tmp_path):
    result=run_document(tmp_path, 'relative.txt', 'Invoice ID: SYN-PART-1\nVendor: Partial Supply\nAmount: $10.00\nDue Date: yesterday\nFakeItem x 1\n')
    assert result['status']=='held' and result['payment'] is None
    assert result['validation']=='partial' and result['partial_validation']['complete'] is False
    assert 'zero_stock' in result['partial_validation']['findings']
    assert 'zero_stock' not in result['reason_codes']
    assert result['partial_validation']['lines'][0]['item']=='FakeItem'
    assert result['partial_validation']['lines'][0]['stock']==0
    assert any(row['field']=='due_date' and row['reason']=='invalid_extracted_value' for row in result['partial_validation']['unresolved_fields'])
    assert result.get('invoice') in (None, {})
    assert 'tool_requested' not in {event.get('event') for event in result['trace']}
    assert payments(tmp_path/'runtime')==[]

def test_partial_validation_reports_a_negative_quantity_without_inventing_missing_fields(tmp_path):
    result=run_document(tmp_path, 'negative.txt', 'Invoice ID: SYN-PART-2\nAmount: $10.00\nWidgetA x -3\n')
    assert result['status']=='held' and result['payment'] is None
    assert 'nonpositive_quantity' in result['partial_validation']['findings']
    assert 'nonpositive_quantity' not in result['reason_codes']
    assert result['partial_validation']['lines'][0]['quantity']==-3
    unresolved={row['field']:row['reason'] for row in result['partial_validation']['unresolved_fields']}
    assert unresolved['vendor']=='missing_evidence' and unresolved['due_date']=='missing_evidence'
    assert '2027' not in json.dumps(result['partial_validation']['unresolved_fields'])
    assert result.get('invoice') in (None, {})
    assert payments(tmp_path/'runtime')==[]

def test_partial_findings_do_not_authorize_payment_and_a_complete_invoice_still_pays(tmp_path):
    held=run_document(tmp_path, 'held.txt', 'Invoice ID: SYN-PART-3\nVendor: Partial Supply\nAmount: $10.00\nDue Date: yesterday\nWidgetA x 1\n')
    paid=run_document(tmp_path, 'paid.txt', CLEAN.replace('DEMO-001','SYN-PART-4'))
    assert held['status']=='held' and held['validation']=='partial' and held['payment'] is None
    assert paid['status']=='paid_mock' and paid['validation']=='passed' and 'partial_validation' not in paid
    assert [row[0].casefold() for row in payments(tmp_path/'runtime')]==['syn-part-4']

def _key(tmp, documents):
    directory=Path(tmp)
    directory.mkdir(parents=True, exist_ok=True)
    path=directory/'key.json'
    path.write_text(json.dumps({'key_id':'website-score-test','frozen':True,'documents':documents}), encoding='utf-8')
    return path

def _score():
    import importlib.util
    spec=importlib.util.spec_from_file_location('heldout_eval', ROOT/'scripts'/'heldout_eval.py')
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def test_website_scoring_matches_dispositions_and_does_not_change_the_ledger(tmp_path):
    runtime=tmp_path/'runtime'
    first=text('SYN-SCORE-1')
    process_uploads([('c-copy.txt', first), ('b.txt', text('SYN-SCORE-2', line='GadgetX x 1')), ('a.txt', first)], cfg(runtime), 'Offline Demonstration')
    before=payments(runtime)
    key=_key(tmp_path, [
        {'filename':'a.txt','expected_disposition':'paid_mock','expected_invoice_id':'SYN-SCORE-1','expected_vendor':'Example Supplier','expected_amount':'125.00','expected_due_date':'2027-01-15','expected_items':[['WidgetA','2']],'expected_inventory_validation':'passes validation','obligation_id':'score-1'},
        {'filename':'b.txt','expected_disposition':'paid_mock','expected_invoice_id':'SYN-SCORE-2','expected_vendor':'Example Supplier','expected_amount':'125.00','expected_due_date':'2027-01-15','expected_items':[['GadgetX','1']],'expected_inventory_validation':'passes validation','obligation_id':'score-2'},
        {'filename':'c-copy.txt','expected_disposition':'duplicate','obligation_id':'score-1'},
    ])
    module=_score()
    scored=module.score_website(runtime/'website-batch-results.json', key, runtime, tmp_path/'score')
    assert scored['accepted'] is True
    assert scored['processing_order']==['a.txt','b.txt','c-copy.txt']
    assert len(before)==2 and payments(runtime)==before
    body=json.loads((tmp_path/'score'/'evaluation_record.json').read_text(encoding='utf-8'))
    assert body['ledger'][0]['payment_id']==before[0][2]

def test_website_scoring_rejects_a_mismatch_a_missing_record_and_an_unexpected_record(tmp_path):
    runtime=tmp_path/'runtime'
    process_uploads([('a.txt', text('SYN-BAD-1'))], cfg(runtime), 'Offline Demonstration')
    module=_score()
    results=json.loads((runtime/'website-batch-results.json').read_text(encoding='utf-8'))
    results[0]['status']='rejected'
    changed=tmp_path/'changed.json'
    changed.write_text(json.dumps(results), encoding='utf-8')
    key=_key(tmp_path, [{'filename':'a.txt','expected_disposition':'paid_mock'}])
    with pytest.raises(SystemExit, match='not a success'):
        module.score_website(changed, key, runtime, tmp_path/'mismatch')
    assert json.loads((tmp_path/'mismatch'/'evaluation_record.json').read_text(encoding='utf-8'))['accepted'] is False
    with pytest.raises(SystemExit, match='not a success'):
        module.score_website(runtime/'website-batch-results.json', _key(tmp_path/'missing', [{'filename':'a.txt','expected_disposition':'paid_mock'},{'filename':'b.txt','expected_disposition':'held'}]), runtime, tmp_path/'missing-score')
    extra=results[:]
    # restore a payable status and add an unexpected file name
    original=json.loads((runtime/'website-batch-results.json').read_text(encoding='utf-8'))
    original.append({'file':'extra.txt','status':'held','invoice':{},'trace':[],'payment':None,'reason_codes':[]})
    unexpected=tmp_path/'unexpected.json'
    unexpected.write_text(json.dumps(original), encoding='utf-8')
    with pytest.raises(SystemExit, match='not a success'):
        module.score_website(unexpected, key, runtime, tmp_path/'unexpected-score')
