"""Independent synthetic challenge cases. No network, real invoices, or real payments.
Place in tests/ beside the existing test_milestone_b.py. Expectations are
specified independently of the extraction and verification implementation.
"""
import json
import sqlite3
from pathlib import Path

import pytest

from acme.contracts import Config, Fact, Invoice, Line
from acme.model import Offline
from acme.workflow import Workflow

BASE = ('Invoice ID: AUD-1\nVendor: Test Supplier\nAmount: 125.00\n'
        'Due Date: 2027-01-15\nWidgetA x 2\n')
ALT = ('Invoice Reference: AUD-1\nSeller: Test Supplier\n'
       'Balance Payable: 125.00\nRemittance Due: 2027-01-15\nWidgetA x 2\n')

@pytest.fixture(autouse=True)
def no_http(monkeypatch):
    def deny(*args, **kwargs):
        pytest.fail('Unexpected HTTP access')
    monkeypatch.delenv('XAI_API_KEY', raising=False)
    monkeypatch.setattr('urllib.request.OpenerDirector.open', deny)


def run(tmp_path, content, factory=None):
    root = tmp_path / 'invoices'
    root.mkdir()
    runtime = tmp_path / 'runtime'
    path = root / ('audit.json' if isinstance(content, dict) else 'audit.txt')
    path.write_text(json.dumps(content) if isinstance(content, dict) else content, encoding='utf-8')
    cfg = Config(invoice_root=str(root), runtime_dir=str(runtime))
    result = Workflow(cfg, model_factory=factory).run(path)
    with sqlite3.connect(runtime / 'inventory.db') as db:
        payments = db.execute('SELECT count(*) FROM payments').fetchone()[0]
    return result, payments


def assert_no_payment(result, payments):
    assert result['status'] in ('held', 'rejected'), result
    assert result['payment'] is None
    assert payments == 0


@pytest.mark.parametrize('content', [
    BASE + 'GadgetX | 20 | $50.00\n',
    {'invoice_id':'AUD-1','vendor':'Test Supplier','amount':125,'due_date':'2027-01-15',
     'items':[{'item':'WidgetA','quantity':2},{'part':'GadgetX','count':20}]},
    ALT.replace('WidgetA x 2','Product Description: WidgetA\nShipment details:\nUnits Ordered: 2'),
    ALT + 'Units Ordered: 20\n',
    {'customer':{'id':'AUD-1'},'vendor':'Test Supplier','amount':125,'due_date':'2027-01-15',
     'items':[{'item':'WidgetA','quantity':2}]},
    {'invoice_id':'AUD-1','vendor':'Test Supplier','due_date':'2027-01-15',
     'items':[{'item':'WidgetA','quantity':2,'amount':125}]},
    BASE + 'Outstanding balance: 15000.00\n',
    BASE + 'Invoice currency: EUR\n',
], ids=['extra_unrecognized_text_line','extra_unrecognized_json_row','cross_section_quantity',
        'orphan_quantity','customer_id_not_invoice_id','line_amount_not_payable_total',
        'contradictory_high_balance','non_usd_currency'])
def test_uncertain_or_wrong_evidence_never_pays(tmp_path, content):
    assert_no_payment(*run(tmp_path, content))


def test_duplicate_evidence_anchor_never_pays(tmp_path):
    def fact(value, anchor, quote):
        return Fact(value=value, anchor=anchor, quote=quote)
    line = Line(item=fact('WidgetA','line:5','WidgetA x 2'),
                quantity=fact('2','line:5','WidgetA x 2'))
    proposal = Invoice(invoice_id=fact('AUD-1','line:1','Invoice Reference: AUD-1'),
        vendor=fact('Test Supplier','line:2','Seller: Test Supplier'),
        amount=fact('125.00','line:3','Balance Payable: 125.00'),
        due_date=fact('2027-01-15','line:4','Remittance Due: 2027-01-15'),
        items=[line, line.model_copy(deep=True)])
    class Scripted(Offline):
        def extract(self, evidence, feedback=None):
            return proposal
    assert_no_payment(*run(tmp_path, ALT, lambda trace: Scripted()))


def test_valid_mixed_old_and_new_labels(tmp_path):
    result, payments = run(tmp_path, ALT.replace('WidgetA x 2','Item: WidgetA\nUnits Ordered: 2'))
    assert result['status'] == 'paid_mock', result
    assert payments == 1
    assert result['invoice']['items'] == [('WidgetA', 2)]
    assert result['invoice']['amount'] == '125.00'
    assert result['extraction']['coverage'] == 'complete'
