"""Second independent audit: synthetic only; no network or real payments."""
import json
import sqlite3
from pathlib import Path
import pytest
from acme.contracts import Config, Fact, Invoice, Line, InputError, ModelError
from acme.model import Offline, Grok
from acme.workflow import Workflow

BASE = ('Invoice ID: RECHECK-1\nVendor: Test Supplier\nAmount: 125.00\n'
        'Due Date: 2027-01-15\nWidgetA x 2\n')
MIXED = ('Invoice Reference: RECHECK-2\nSeller: Test Supplier\n'
         'Balance Payable: 125.00\nRemittance Due: 2027-01-15\n'
         'Item: WidgetA\nUnits Ordered: 2\n')

@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def deny(*args, **kwargs):
        pytest.fail('Unexpected external HTTP request')
    monkeypatch.delenv('XAI_API_KEY', raising=False)
    monkeypatch.setattr('urllib.request.OpenerDirector.open', deny)


def run(tmp_path, content, factory=None, mode='offline', **kwargs):
    root = tmp_path / 'invoices'; root.mkdir()
    runtime = tmp_path / 'runtime'
    path = root / 'invoice.txt'; path.write_text(content, encoding='utf-8')
    cfg = Config(invoice_root=str(root), runtime_dir=str(runtime), **kwargs)
    result = Workflow(cfg, mode=mode, model_factory=factory).run(path)
    with sqlite3.connect(runtime / 'inventory.db') as db:
        count = db.execute('SELECT count(*) FROM payments').fetchone()[0]
    return result, count


@pytest.mark.parametrize('extra', [
    'GadgetX,20,50.00\n',
    'GadgetX | 20.5 | $50.00\n',
    'Outstanding balance: EUR 15000.00\n',
    'Payment balance: $15,000.00 USD\n',
], ids=['comma_row', 'fractional_pipe_quantity', 'currency_prefixed_balance', 'currency_suffixed_balance'])
def test_unresolved_material_never_pays(tmp_path, extra):
    result, count = run(tmp_path, BASE + extra)
    assert result['status'] in ('held', 'rejected'), result
    assert result['payment'] is None and count == 0


def test_valid_mocked_grok_proposal_with_legacy_layout_gap(tmp_path):
    # The proposal is hand-authored, not derived from the verifier under test.
    def fact(value, n, quote):
        return Fact(value=value, anchor=f'line:{n}', quote=quote)
    proposal = Invoice(invoice_id=fact('RECHECK-2',1,'Invoice Reference: RECHECK-2'),
        vendor=fact('Test Supplier',2,'Seller: Test Supplier'),
        amount=fact('125.00',3,'Balance Payable: 125.00'),
        due_date=fact('2027-01-15',4,'Remittance Due: 2027-01-15'),
        items=[Line(item=fact('WidgetA',5,'Item: WidgetA'),
                    quantity=fact('2',6,'Units Ordered: 2'))])
    class MockProvider(Offline):
        mode = 'grok_live'
        def extract(self, evidence, feedback=None):
            return proposal
    result, count = run(tmp_path, MIXED, lambda trace: MockProvider(), mode='grok')
    assert result['status'] == 'paid_mock', result
    assert count == 1 and result['invoice']['items'] == [('WidgetA',2)]
    assert result['invoice']['amount'] == '125.00'


def test_budget_block_is_not_transmission(tmp_path):
    result, count = run(tmp_path, BASE, model_input_budget_chars=50)
    assert result['status'] == 'held' and count == 0
    assert 'model_input_budget_exceeded' in result['reason_codes']
    assert not any(e['event'] == 'transmitted' for e in result['trace']), result['trace']


def test_actual_serialized_model_input_budget(monkeypatch):
    # 600 characters admits the inner evidence JSON but not the complete input
    # message list (including instructions). No network; only a fake transport.
    monkeypatch.setenv('XAI_API_KEY', 'synthetic-not-a-real-key')
    evidence = {'line:1':'Invoice ID: X','line:2':'Vendor: Example',
                'line:3':'Amount: 125.00','line:4':'Due Date: 2027-01-15',
                'line:5':'WidgetA x 2'}
    sent=[]
    def transport(body, timeout):
        sent.append(body)
        raise RuntimeError('Mock transport must not be called for over-budget input')
    model = Grok(Config(allow_external_evidence=True, model_input_budget_chars=600),
                 lambda *args, **kwargs: None, transport=transport)
    with pytest.raises((InputError, ModelError)):
        model.extract(evidence)
    assert sent == [], [len(json.dumps(body['input'], ensure_ascii=False)) for body in sent]
