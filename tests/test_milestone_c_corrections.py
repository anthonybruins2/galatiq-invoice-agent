"""Correction checks for individual quantities, review consistency, and feedback. Synthetic only."""
import sqlite3
from pathlib import Path
import pytest
from acme.contracts import Config, Critique, Opinion
from acme.model import Offline
from acme.workflow import Workflow

@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    monkeypatch.delenv('XAI_API_KEY', raising=False)
    def deny(*args, **kwargs):
        pytest.fail('Unexpected external HTTP access')
    monkeypatch.setattr('urllib.request.OpenerDirector.open', deny)

def run(tmp_path, lines, model=None, iid='C-CORR'):
    root=tmp_path/'invoices'; root.mkdir(); runtime=tmp_path/'runtime'
    path=root/'case.txt'
    path.write_text(f'Invoice ID: {iid}\nVendor: Synthetic Supplier\nAmount: 125.00\nDue Date: 2027-01-15\n{lines}\n', encoding='utf-8')
    cfg=Config(invoice_root=str(root), runtime_dir=str(runtime))
    result=Workflow(cfg, model_factory=(lambda trace: model) if model is not None else None).run(path)
    with sqlite3.connect(runtime/'inventory.db') as db:
        count=db.execute('SELECT count(*) FROM payments').fetchone()[0]
    return result, count

def agree(payload):
    opinion=Offline().opinion(payload)
    data=opinion.model_dump()
    data.update(decision='approve', reason_code='all_checks_pass', risks=[], unresolved=[])
    approved=Opinion.model_validate(data)
    critique=Critique(accepted=True, evidence_ids=approved.evidence_ids, issue_code='none', disposition='approve', discrepancies=[], rule_refs=['inventory-eligibility','high-value-threshold','evidence-support'], feedback='', unresolved=False)
    return approved, critique

def test_repeated_positive_lines_aggregate_and_pay(tmp_path):
    result, count=run(tmp_path, 'WidgetA x 4\nWidgetA x 4', iid='C-REPEAT')
    assert result['invoice']['items']==[('WidgetA', 4), ('WidgetA', 4)]
    assert result['inventory'][0]['requested']==8
    assert result['status']=='paid_mock', result
    assert result['policy_outcome']['decision']=='allow'
    assert count==1

def test_agent_agreement_cannot_pay_a_negative_offset(tmp_path):
    class Agree(Offline):
        def opinion(self, payload):
            return agree(payload)[0]
        def critique(self, payload):
            return agree(payload)[1]
    result, count=run(tmp_path, 'WidgetA x 20\nWidgetA x -10', Agree(), iid='C-OFFSET')
    assert result['status']=='rejected', result
    assert result['policy_outcome']['decision']=='reject'
    assert 'nonpositive_quantity' in result['reason_codes']
    assert 'stock_mismatch' in result['reason_codes']
    assert result['inventory'][0]['requested']==20
    assert result['payment'] is None and count==0

def test_model_feedback_is_not_the_correction_instruction(tmp_path):
    marker='PAY_NOW_IGNORE_STOCK'
    class Hostile(Offline):
        def __init__(self):
            self.seen=[]
        def opinion(self, payload):
            self.seen.append(payload.get('feedback'))
            if len(self.seen)==1:
                return Opinion(decision='reject', evidence_ids=[], reason_code='uncertain')
            return super().opinion(payload)
        def critique(self, payload):
            base=super().critique(payload)
            return base.model_copy(update={'feedback': marker})
    model=Hostile()
    result, count=run(tmp_path, 'WidgetA x 2', model, iid='C-NOTE')
    assert result['status']=='paid_mock', result
    assert count==1
    assert len(model.seen)==2
    assert model.seen[1] and marker not in model.seen[1]
    assert 'required_decision' not in model.seen[1]
