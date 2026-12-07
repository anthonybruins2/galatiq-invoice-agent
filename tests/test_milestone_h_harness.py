"""Held-out harness checks. Synthetic files only; no provider and no original invoices."""
import importlib.util, json
from pathlib import Path
import pytest

ROOT=Path(__file__).resolve().parents[1]

def harness():
    spec=importlib.util.spec_from_file_location('heldout_eval', ROOT/'scripts'/'heldout_eval.py')
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def test_rates_exclude_unknown_ground_truth_and_do_not_treat_a_hold_as_savings():
    module=harness()
    records=[
        {'filename':'a.txt','status':'paid_mock','elapsed_ms':10,'comparison':{'disposition':'match','known_disposition':True,'paid':True,'expected_paid':True,'fields':{name:'match' for name in ('invoice_id','vendor','amount','due_date','items')},'inventory_validation':'match'},'expected':{'expected_disposition':'paid_mock','obligation_id':'one'},'extraction_complete':True,'evidence_verified':2,'evidence_total':2,'roles_agree':True,'correction_count':0,'extraction_repeats':0,'provider_responses':0,'application_failure':False},
        {'filename':'b.txt','status':'held','elapsed_ms':30,'comparison':{'disposition':'unknown','known_disposition':False,'paid':False,'expected_paid':False,'fields':{name:'unknown' for name in ('invoice_id','vendor','amount','due_date','items')},'inventory_validation':'unknown'},'expected':{'expected_disposition':None},'extraction_complete':False,'evidence_verified':0,'evidence_total':0,'roles_agree':None,'correction_count':0,'extraction_repeats':1,'provider_responses':0,'application_failure':False},
        {'filename':'c.txt','status':'held','elapsed_ms':20,'comparison':{'disposition':'match','known_disposition':True,'paid':False,'expected_paid':False,'fields':{name:'unknown' for name in ('invoice_id','vendor','amount','due_date','items')},'inventory_validation':'mismatch'},'expected':{'expected_disposition':'held'},'extraction_complete':True,'evidence_verified':1,'evidence_total':1,'roles_agree':False,'correction_count':1,'extraction_repeats':0,'provider_responses':0,'application_failure':False},
        {'filename':'d.txt','status':'paid_mock','elapsed_ms':40,'comparison':{'disposition':'mismatch','known_disposition':True,'paid':True,'expected_paid':False,'fields':{name:'mismatch' for name in ('invoice_id','vendor','amount','due_date','items')},'inventory_validation':'unknown'},'expected':{'expected_disposition':'rejected'},'extraction_complete':True,'evidence_verified':0,'evidence_total':1,'roles_agree':True,'correction_count':0,'extraction_repeats':0,'provider_responses':0,'application_failure':False},
    ]
    summary=module.summarize(records, {})
    assert summary['disposition_accuracy']=={'numerator':2,'denominator':3,'rate':2/3}
    assert summary['unknown_dispositions']==1
    assert summary['material_field_accuracy']['denominator']==10
    assert summary['correct_holds']['numerator']==1 and summary['correct_holds']['denominator']==1
    assert summary['false_approvals']==1 and summary['unscored_payments']==0
    assert summary['provider_metrics']=='unavailable' and summary['savings']=='not calculated'
    assert summary['application_time_ms']['median']==25
    assert summary['application_time_ms']['count']==4

def test_unfrozen_key_stops_before_processing(tmp_path):
    module=harness()
    key=tmp_path/'key.json'
    key.write_text(json.dumps({'key_id':None,'frozen':False,'documents':[]}), encoding='utf-8')
    with pytest.raises(SystemExit, match='not frozen'):
        module.load_key(key)

def test_worksheet_leaves_dispositions_unresolved(tmp_path):
    module=harness()
    invoice=tmp_path/'invoices'
    invoice.mkdir()
    (invoice/'invoice_1002.txt').write_text('synthetic review sample', encoding='utf-8')
    template=module.write_worksheet(invoice, tmp_path/'key.json', tmp_path/'text')
    row=next(item for item in template['documents'] if item['filename']=='invoice_1002.txt')
    assert template['frozen'] is False
    assert row['expected_disposition'] is None and row['expected_payment_amount'] is None
    assert row['expected_inventory_validation']=='stock mismatch'
    assert 'not a payment instruction' in row['reason']
    assert (tmp_path/'text'/'invoice_1002.txt.review.txt').read_text(encoding='utf-8')=='synthetic review sample'

def test_offline_harness_records_a_synthetic_result_without_provider_metrics(tmp_path):
    module=harness()
    invoice=tmp_path/'invoices'
    invoice.mkdir()
    (invoice/'clean.txt').write_bytes((ROOT/'data'/'fixtures'/'clean.txt').read_bytes())
    key={'key_id':'synthetic-harness','version':1,'frozen':True,'documents':[{
        'filename':'clean.txt','status':'reviewed','expected_invoice_id':'DEMO-001','expected_vendor':'Example Supplier',
        'expected_amount':'125.00','expected_due_date':'2027-01-15','expected_items':[{'item':'WidgetA','quantity':'2'}],
        'expected_inventory_validation':None,'expected_disposition':'paid_mock','expected_payment_amount':'125.00','obligation_id':'demo-001'}]}
    path=tmp_path/'key.json'
    path.write_text(json.dumps(key), encoding='utf-8')
    record=module.write_evaluation(invoice, path, tmp_path/'runtime')
    assert record['mode']=='offline_mock'
    assert record['metrics']['disposition_accuracy']['numerator']==1
    assert record['metrics']['provider_responses']==0
    assert record['ledger'][0]['invoice_id']=='demo-001'
    assert (tmp_path/'runtime'/'evaluation'/'summary.md').exists()
    with pytest.raises(SystemExit, match='already has a record'):
        module.write_evaluation(invoice, path, tmp_path/'runtime')
