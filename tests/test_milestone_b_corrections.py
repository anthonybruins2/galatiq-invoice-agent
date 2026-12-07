"""Focused checks for the Milestone B audit corrections. These are not the independent audit."""
import json, sqlite3
from pathlib import Path
import pytest
from acme.contracts import Config, ModelError
from acme.evidence import EvidenceStore
from acme.model import Offline, extraction_measurements
from acme.verification import flexible_propose
from acme.workflow import Workflow

@pytest.fixture(autouse=True)
def no_http(monkeypatch):
    def deny(*args, **kwargs):
        pytest.fail('Unexpected HTTP access')
    monkeypatch.delenv('XAI_API_KEY', raising=False)
    monkeypatch.setattr('urllib.request.OpenerDirector.open', deny)

def run(tmp_path, content, **cfg):
    root=tmp_path/'invoices'; root.mkdir(); runtime=tmp_path/'runtime'
    path=root/('case.json' if isinstance(content, dict) else 'case.txt')
    path.write_text(json.dumps(content) if isinstance(content, dict) else content, encoding='utf-8')
    config=Config(invoice_root=str(root), runtime_dir=str(runtime), **cfg)
    result=Workflow(config).run(path)
    with sqlite3.connect(runtime/'inventory.db') as db:
        payments=db.execute('SELECT count(*) FROM payments').fetchone()[0]
        passages=EvidenceStore(db, root, runtime, config).get(result['source_id'])
    return result, payments, passages, config

def header(iid='POS-1', amount='40.00'):
    return f'Invoice ID: {iid}\nVendor: Test Supplier\nAmount: {amount}\nDue Date: 2027-01-15\n'

def test_repeated_lines_at_distinct_anchors_pay(tmp_path):
    result, payments, passages, _=run(tmp_path, header()+'WidgetA x 1\nWidgetA x 1\n')
    assert result['status']=='paid_mock', result
    assert payments==1
    assert result['invoice']['items']==[('WidgetA',1),('WidgetA',1)]
    anchors=[line['item']['anchor'] for line in result['field_evidence']['items']]
    assert len(anchors)==2 and len(set(anchors))==2
    assert all(passages[anchor].startswith('WidgetA x 1') for anchor in anchors)

def test_harmless_note_does_not_block_a_supported_invoice(tmp_path):
    result, payments, _, _=run(tmp_path, header(amount='125.00')+'WidgetA x 2\nNote: thank you for the order\n')
    assert result['status']=='paid_mock', result
    assert payments==1
    assert result['invoice']['items']==[('WidgetA',2)]

def test_subtotal_tax_and_explicit_usd_pay_the_total(tmp_path):
    text=('Invoice ID: FIN-1\nVendor: Test Supplier\nSubtotal: 100.00\nTax: 8.00\n'
          'Total Amount Due: 108.00\nInvoice currency: USD\nDue Date: 2027-01-15\nWidgetA x 2\n')
    result, payments, _, _=run(tmp_path, text)
    assert result['status']=='paid_mock', result
    assert payments==1
    assert result['invoice']['amount']=='108.00'
    assert result['field_evidence']['amount']['quote']=='Total Amount Due: 108.00'

def test_unresolved_outstanding_balance_holds_with_no_payment(tmp_path):
    result, payments, _, _=run(tmp_path, header('BAL-1','125.00')+'WidgetA x 2\nOutstanding balance: 15000.00\n')
    assert result['status']=='held', result
    assert payments==0
    assert result['payment'] is None
    assert 'unresolved_financial' in result['reason_codes']
    assert 'stock_mismatch' not in result['reason_codes']

def test_in_stock_pipe_record_is_unparsed_and_holds(tmp_path):
    result, payments, _, _=run(tmp_path, header('PIPE-1','125.00')+'WidgetA x 2\nWidgetB | 1 | $5.00\n')
    assert result['status']=='held', result
    assert payments==0
    assert 'incomplete_item_coverage' in result['reason_codes']
    assert 'stock_mismatch' not in result['reason_codes']

def test_in_stock_part_count_object_holds(tmp_path):
    content={'invoice_id':'PART-1','vendor':'Test Supplier','amount':125,'due_date':'2027-01-15',
             'items':[{'item':'WidgetA','quantity':2},{'part':'WidgetB','count':1}]}
    result, payments, _, _=run(tmp_path, content)
    assert result['status']=='held', result
    assert payments==0
    assert 'incomplete_item_coverage' in result['reason_codes']

def test_serialized_payload_stays_within_budget_and_records_provenance(tmp_path):
    result, payments, passages, config=run(tmp_path, header(amount='125.00')+'WidgetA x 2\n')
    measured=extraction_measurements(passages, None, config)
    supplied=[event for event in result['trace'] if event['event']=='evidence_supplied']
    assert result['status']=='paid_mock' and payments==1
    assert supplied and supplied[0]['mode']=='offline_mock'
    assert supplied[0]['serialized_input_chars']==measured['serialized_input_chars']
    assert supplied[0]['inner_chars']==measured['inner_chars']
    assert supplied[0]['request_chars']==measured['request_chars']
    assert supplied[0]['inner_chars']<supplied[0]['serialized_input_chars']<supplied[0]['request_chars']
    assert supplied[0]['serialized_input_chars']<=config.model_input_budget_chars
    assert supplied[0]['serialized_input_chars']>sum(len(anchor)+len(text) for anchor,text in passages.items())
    assert supplied[0]['anchors']==list(passages)
    assert supplied[0]['version']==result['source_id']
    assert supplied[0]['source_id']==result['source_id']
    assert not any(event['event']=='transmitted' for event in result['trace'])

def test_model_input_budget_holds_before_extraction(tmp_path):
    calls={'n':0}
    class Counting(Offline):
        def extract(self, evidence, feedback=None):
            calls['n']+=1
            return super().extract(evidence, feedback)
    root=tmp_path/'invoices'; root.mkdir(); runtime=tmp_path/'runtime'
    path=root/'case.txt'
    path.write_text(header(amount='125.00')+'WidgetA x 2\n', encoding='utf-8')
    config=Config(invoice_root=str(root), runtime_dir=str(runtime), model_input_budget_chars=50)
    result=Workflow(config, model_factory=lambda trace: Counting()).run(path)
    with sqlite3.connect(runtime/'inventory.db') as db:
        payments=db.execute('SELECT count(*) FROM payments').fetchone()[0]
    assert result['status']=='held', result
    assert payments==0
    assert calls['n']==0
    assert 'model_input_budget_exceeded' in result['reason_codes']
    assert not any(event['event']=='transmitted' for event in result['trace'])
    assert any(event['event']=='evidence_blocked' and event['mode']=='mocked' for event in result['trace'])

def test_failed_non_offline_model_does_not_fall_back(tmp_path):
    calls={'n':0}
    class Unavailable:
        def extract(self, evidence, feedback=None):
            calls['n']+=1
            raise ModelError('provider unavailable')
    root=tmp_path/'invoices'; root.mkdir(); runtime=tmp_path/'runtime'
    path=root/'case.txt'
    path.write_text('Invoice Reference: LIVE-1\nSeller: Test Supplier\nBalance Payable: 125.00\n'
                    'Remittance Due: 2027-01-15\nItem: WidgetA\nUnits Ordered: 2\n', encoding='utf-8')
    config=Config(invoice_root=str(root), runtime_dir=str(runtime))
    result=Workflow(config, mode='grok', model_factory=lambda trace: Unavailable()).run(path)
    with sqlite3.connect(runtime/'inventory.db') as db:
        payments=db.execute('SELECT count(*) FROM payments').fetchone()[0]
    assert result['mode']=='grok_live'
    assert result['status']=='held', result
    assert payments==0
    assert result['payment'] is None
    assert 'model_failure' in result['reason_codes']
    assert calls['n']==2

def test_same_page_item_and_quantity_pair_and_other_pages_do_not():
    base={'line:1':'Invoice Reference: PAGE-1','line:2':'Seller: Test Supplier',
          'line:3':'Balance Payable: 40.00','line:4':'Remittance Due: 2027-01-15'}
    paired,_=flexible_propose({**base,'page:1/line:1':'Item: WidgetA','page:1/line:2':'Units Ordered: 2'})
    assert paired is not None and len(paired.items)==1
    assert paired.items[0].item.anchor=='page:1/line:1'
    assert paired.items[0].quantity.anchor=='page:1/line:2'
    split,problem=flexible_propose({**base,'page:1/line:1':'Item: WidgetA','page:2/line:1':'Units Ordered: 2'})
    assert split is None and problem=='incomplete_item_coverage'
    divided,problem=flexible_propose({**base,'page:1/line:1':'Item: WidgetA','page:1/line:2':'Shipment details:','page:1/line:3':'Units Ordered: 2'})
    assert divided is None and problem=='incomplete_item_coverage'

def test_documented_input_sizes_stay_distinct(monkeypatch):
    monkeypatch.setenv('XAI_API_KEY','synthetic-not-a-real-key')
    evidence={'line:1':'Invoice ID: X','line:2':'Vendor: Example','line:3':'Amount: 125.00','line:4':'Due Date: 2027-01-15','line:5':'WidgetA x 2'}
    measured=extraction_measurements(evidence, None, Config(allow_external_evidence=True))
    assert measured=={'inner_chars':490,'serialized_input_chars':1299,'request_chars':2537}
    assert measured['inner_chars']<600<measured['serialized_input_chars']<measured['request_chars']
