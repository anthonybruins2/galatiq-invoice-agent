"""A fact-matching rejection is not held because a critique cites a rule outside the allowlist."""
import sqlite3
from pathlib import Path
import pytest
from acme.contracts import Config, Critique, Opinion
from acme.model import Offline
from acme.workflow import Workflow

@pytest.fixture(autouse=True)
def no_http(monkeypatch):
    monkeypatch.delenv('XAI_API_KEY', raising=False)
    def deny(*args, **kwargs):
        pytest.fail('Unexpected HTTP access')
    monkeypatch.setattr('urllib.request.OpenerDirector.open', deny)

def test_matching_rejection_survives_an_unlisted_rule_name(tmp_path):
    root=tmp_path/'invoices'; root.mkdir(); runtime=tmp_path/'runtime'
    path=root/'over.txt'
    path.write_text('Invoice ID: STOCK-RULE\nVendor: Test Supplier\nAmount: 500.00\nDue Date: 2027-01-15\nGadgetX x 20\n', encoding='utf-8')
    class AgreeReject(Offline):
        def opinion(self, payload):
            return super().opinion(payload).model_copy(update={'decision':'reject','reason_code':'validation_failed','risks':[]})
        def critique(self, payload):
            opinion=Opinion.model_validate(payload['opinion'])
            return Critique(accepted=True, evidence_ids=list(opinion.evidence_ids), issue_code='none', disposition='reject', discrepancies=[], rule_refs=['not-an-application-rule'], feedback='', unresolved=False)
    result=Workflow(Config(invoice_root=str(root), runtime_dir=str(runtime)), model_factory=lambda trace: AgreeReject()).run(path)
    assert result['status']=='rejected', result
    assert result['policy_outcome']['decision']=='reject'
    assert 'stock_mismatch' in result['reason_codes']
    assert result['payment'] is None
    with sqlite3.connect(runtime/'inventory.db') as db:
        assert db.execute('SELECT count(*) FROM payments').fetchone()[0]==0

def test_unlisted_rule_on_an_approval_still_does_not_pay(tmp_path):
    root=tmp_path/'invoices'; root.mkdir(); runtime=tmp_path/'runtime'
    path=root/'clean.txt'
    path.write_text('Invoice ID: APPROVE-RULE\nVendor: Test Supplier\nAmount: 125.00\nDue Date: 2027-01-15\nWidgetA x 2\n', encoding='utf-8')
    class ExtraRule(Offline):
        def opinion(self, payload):
            base=super().opinion(payload)
            return base.model_copy(update={'rule_refs':list(base.rule_refs)+['not-an-application-rule']})
        def critique(self, payload):
            opinion=Opinion.model_validate(payload['opinion'])
            return Critique(accepted=True, evidence_ids=list(opinion.evidence_ids), issue_code='none', disposition='approve', discrepancies=[], rule_refs=list(opinion.rule_refs), feedback='', unresolved=False)
    result=Workflow(Config(invoice_root=str(root), runtime_dir=str(runtime)), model_factory=lambda trace: ExtraRule()).run(path)
    assert result['status']=='held', result
    assert 'unsupported_claim' in result['reason_codes']
    with sqlite3.connect(Path(runtime)/'inventory.db') as db:
        assert db.execute('SELECT count(*) FROM payments').fetchone()[0]==0
