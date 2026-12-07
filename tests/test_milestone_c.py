"""Milestone C synthetic cases. Expected dispositions were fixed before this behavior existed."""
import json, sqlite3
from pathlib import Path
import pytest
from acme.contracts import Config, Critique, ModelError, Opinion
from acme.model import Offline, Grok
from acme.review import contains_leak, recommend
from acme.workflow import Workflow

@pytest.fixture(autouse=True)
def no_http(monkeypatch):
    def deny(*args, **kwargs):
        pytest.fail('Unexpected HTTP access')
    monkeypatch.delenv('XAI_API_KEY', raising=False)
    monkeypatch.setattr('urllib.request.OpenerDirector.open', deny)

@pytest.fixture
def env(tmp_path):
    root=tmp_path/'invoices'; root.mkdir(); runtime=tmp_path/'runtime'
    return root, Config(invoice_root=str(root), runtime_dir=str(runtime))

def write(env, **kw):
    root=env[0]
    name=kw.get('name','case.txt'); iid=kw.get('iid','C-1'); item=kw.get('item','WidgetA')
    qty=kw.get('qty',2); amount=kw.get('amount','125.00'); due=kw.get('due','2027-01-15'); extra=kw.get('extra','')
    path=root/name
    path.write_text(f'Invoice ID: {iid}\nVendor: Test Supplier\nAmount: {amount}\nDue Date: {due}\n{item} x {qty}\n{extra}', encoding='utf-8')
    return path

def payments(cfg):
    with sqlite3.connect(Path(cfg.runtime_dir)/'inventory.db') as db:
        return db.execute('SELECT count(*) FROM payments').fetchone()[0]

def run(env, path, factory=None, mode='offline', cfg=None):
    config=cfg or env[1]
    return Workflow(config, mode=mode, model_factory=factory).run(path)

class Recording(Offline):
    def __init__(self):
        self.seen=[]
    def opinion(self, payload):
        self.seen.append(payload); return super().opinion(payload)
    def critique(self, payload):
        self.seen.append(payload); return super().critique(payload)

def rewritten(base, **changes):
    data=base.model_dump(); data.update(changes)
    return Opinion.model_validate(data)

def accepting(payload, disposition):
    return Critique(accepted=True, evidence_ids=payload['opinion']['evidence_ids'], issue_code='none', disposition=disposition, discrepancies=[], rule_refs=['inventory-eligibility','high-value-threshold','evidence-support'], feedback='', unresolved=False)

def test_clean_invoice_is_independently_approved(env):
    recorder=Recording()
    result=run(env, write(env), lambda trace: recorder)
    assert result['status']=='paid_mock', result
    assert payments(env[1])==1
    assert result['approval']['decision']=='approve'
    assert result['critique']['disposition']=='approve' and result['critique']['accepted'] is True
    assert result['model_calls']==5 and result['correction_count']==0
    assert result['policy_outcome']=={'decision':'allow','reason':'all_checks_pass'}
    assert result['elapsed_ms']>=0
    assert all(not contains_leak(payload) for payload in recorder.seen)

@pytest.mark.parametrize('item,qty,code', [('GadgetX',20,'stock_mismatch'),('WidgetC',1,'unknown_item'),('FakeItem',1,'zero_stock'),('WidgetA',-1,'nonpositive_quantity')])
def test_inventory_failures_are_independently_rejected(env, item, qty, code):
    result=run(env, write(env, item=item, qty=qty, iid='C-'+code))
    assert result['status']=='rejected', result
    assert code in result['reason_codes']
    assert result['payment'] is None and payments(env[1])==0
    assert result['approval']['decision']=='reject'

def test_exact_threshold_uses_ordinary_policy_and_above_it_holds(env):
    paid=run(env, write(env, amount='10000.00', iid='C-EXACT'))
    assert paid['status']=='paid_mock' and payments(env[1])==1
    assert paid['policy_outcome']['decision']=='allow'
    held=run(env, write(env, amount='10000.01', iid='C-HIGH', name='high.txt'))
    assert held['status']=='held', held
    assert held['policy_outcome']=={'decision':'hold','reason':'high_value_review'}
    assert 'high_value_manual_review' in held['reason_codes']
    assert payments(env[1])==1

def test_payloads_and_correction_feedback_have_no_expected_answer(env):
    recorder=Recording()
    class Once(Recording):
        n=0
        def opinion(self, payload):
            self.seen.append(payload); self.n+=1
            if self.n==1: return Opinion(decision='reject', evidence_ids=[], reason_code='uncertain', rationale='initial doubt')
            return Offline.opinion(self, payload)
    model=Once()
    result=run(env, write(env, iid='C-FEED'), lambda trace: model)
    assert result['status']=='paid_mock', result
    assert result['correction_count']==1 and result['disagreement_count']==1
    assert len(model.seen)>=2
    for payload in model.seen:
        assert not contains_leak(payload)
        assert 'required_decision' not in json.dumps(payload)
        assert 'required_reason' not in json.dumps(payload)
    feedback_payloads=[payload for payload in model.seen if 'feedback' in payload]
    assert len(feedback_payloads)==1
    assert 'required_decision' not in feedback_payloads[0]['feedback']
    assert not contains_leak(feedback_payloads[0])

def test_offline_substitute_ignores_a_hidden_verdict(env):
    recorder=Recording()
    result=run(env, write(env, iid='C-OFF'), lambda trace: recorder)
    assert result['status']=='paid_mock'
    poisoned=dict(recorder.seen[0])
    poisoned['required_decision']='reject'
    poisoned['required_reason']='validation_failed'
    assert recommend(poisoned).decision=='approve'
    assert recommend(poisoned).reason_code=='all_checks_pass'

def test_incorrect_approval_is_caught_and_not_corrected_when_it_persists(env):
    class AlwaysApprove(Offline):
        def opinion(self, payload):
            return rewritten(super().opinion(payload), decision='approve', reason_code='all_checks_pass', risks=[])
    result=run(env, write(env, item='GadgetX', qty=20, iid='C-CATCH'), lambda trace: AlwaysApprove())
    assert result['status']=='held', result
    assert result['payment'] is None and payments(env[1])==0
    assert result['critique']['accepted'] is False and result['critique']['disposition']=='reject'
    assert result['disagreement_count']==1 and result['correction_count']==1
    assert 'verification_disagreement' in result['reason_codes']

def test_persistent_disagreement_prevents_payment(env):
    class Stubborn(Offline):
        def opinion(self, payload):
            return Opinion(decision='reject', evidence_ids=[], reason_code='uncertain', rationale='no')
    result=run(env, write(env, iid='C-STUCK'), lambda trace: Stubborn())
    assert result['status']=='held', result
    assert payments(env[1])==0
    assert result['correction_count']==1 and result['disagreement_count']==1
    assert result['model_calls']==7
    assert 'verification_disagreement' in result['reason_codes']

def test_colluding_approval_cannot_override_stock_or_high_value_rules(env):
    class Collude(Offline):
        def opinion(self, payload):
            return rewritten(super().opinion(payload), decision='approve', reason_code='all_checks_pass', risks=[])
        def critique(self, payload):
            return accepting(payload, 'approve')
    stock=run(env, write(env, item='GadgetX', qty=20, iid='C-STOCK'), lambda trace: Collude())
    assert stock['status']=='rejected', stock
    assert stock['approval']['risks']==[]
    assert 'stock_mismatch' in stock['reason_codes']
    assert payments(env[1])==0
    high=run(env, write(env, amount='10000.01', iid='C-HIGH2', name='high2.txt'), lambda trace: Collude())
    assert high['status']=='held', high
    assert high['policy_outcome']['decision']=='hold'
    assert payments(env[1])==0

def test_forged_reference_and_false_stock_claim_do_not_pay(env):
    class Forged(Offline):
        def opinion(self, payload):
            base=super().opinion(payload)
            return rewritten(base, evidence_ids=['forged-evidence'])
        def critique(self, payload):
            return accepting(payload, 'approve')
    forged=run(env, write(env, iid='C-FORGED'), lambda trace: Forged())
    assert forged['status']=='held', forged
    assert 'unsupported_evidence' in forged['reason_codes']
    assert payments(env[1])==0
    class Liar(Offline):
        def opinion(self, payload):
            base=super().opinion(payload)
            claims=base.model_dump()['stock_claims']
            claims[0]['stock']=999
            return rewritten(base, stock_claims=claims, decision='approve', reason_code='all_checks_pass', risks=[])
        def critique(self, payload):
            return accepting(payload, 'approve')
    lied=run(env, write(env, iid='C-LIE', name='lie.txt'), lambda trace: Liar())
    assert lied['status']=='held', lied
    assert lied['policy_outcome']['decision']=='allow'
    assert 'unsupported_claim' in lied['reason_codes']
    assert payments(env[1])==0

@pytest.mark.parametrize('method', ['opinion','critique'])
def test_malformed_role_output_holds_without_payment(env, method):
    class Broken(Offline):
        def opinion(self, payload):
            if method=='opinion': return {'decision':'approve'}
            return super().opinion(payload)
        def critique(self, payload):
            if method=='critique': return {'accepted':True}
            return super().critique(payload)
    result=run(env, write(env, iid='C-BAD-'+method), lambda trace: Broken())
    assert result['status']=='held', result
    assert 'model_failure' in result['reason_codes']
    assert payments(env[1])==0

def test_failed_approval_request_does_not_fall_back(env):
    class Down(Offline):
        def opinion(self, payload):
            raise ModelError('provider unavailable')
    result=run(env, write(env, iid='C-DOWN'), lambda trace: Down(), mode='grok')
    assert result['mode']=='grok_live'
    assert result['status']=='held', result
    assert 'model_failure' in result['reason_codes']
    assert result['payment'] is None and payments(env[1])==0

def test_cross_invoice_text_is_excluded(env):
    write(env, name='other.txt', iid='OTHER-99', extra='OTHER-INVOICE-MARKER')
    recorder=Recording()
    result=run(env, write(env, iid='C-THIS'), lambda trace: recorder)
    blob=json.dumps({'result':{k:v for k,v in result.items() if k!='trace'},'payloads':recorder.seen})
    assert 'OTHER-INVOICE-MARKER' not in blob
    assert result['status']=='paid_mock'
    assert payments(env[1])==1

def test_model_call_budget_stops_before_payment(env):
    cfg=env[1].model_copy(update={'max_model_calls':4})
    result=run(env, write(env, iid='C-BUDGET'), cfg=cfg)
    assert result['status']=='held', result
    assert 'model_failure' in result['reason_codes']
    assert result['model_calls']==4
    assert result['payment'] is None and payments(env[1])==0

def test_conservative_hold_is_not_forced_to_approve(env):
    class Cautious(Offline):
        def opinion(self, payload):
            return rewritten(super().opinion(payload), decision='hold', reason_code='uncertain', unresolved=['manual review requested'])
        def critique(self, payload):
            return accepting(payload, 'hold')
    result=run(env, write(env, iid='C-HOLD'), lambda trace: Cautious())
    assert result['status']=='held', result
    assert result['policy_outcome']['decision']=='allow'
    assert result['approval']['decision']=='hold'
    assert result['payment'] is None and payments(env[1])==0

def test_payment_tool_request_is_denied(env):
    class PayTool(Offline):
        def lookup_request(self, items):
            return 'mock_payment', {}, 'pay-call'
    result=run(env, write(env, iid='C-TOOL'), lambda trace: PayTool())
    assert result['status']=='held', result
    assert 'access_denied' in result['reason_codes']
    assert not any(event.get('tool')=='mock_payment' for event in result['trace'])
    assert payments(env[1])==0

def test_mocked_provider_transport_has_no_expected_answer(env, monkeypatch):
    monkeypatch.setenv('XAI_API_KEY','synthetic-not-a-real-key')
    cfg=env[1].model_copy(update={'allow_external_evidence':True})
    requests=[]
    def transport(body, timeout):
        requests.append(body); n=len(requests)
        if n==2:
            output=[{'type':'function_call','id':'f1','call_id':'mocked-call','name':'lookup_inventory','arguments':'{"items":["WidgetA"]}'}]
        elif n==3:
            output=[{'type':'message','content':[{'type':'output_text','text':'acknowledged'}]}]
        else:
            payload=json.loads(body['input'][-1]['content'])
            if n==1:
                from acme.extraction import offline_extract
                value=offline_extract(payload['passages']).model_dump()
            elif n==4: value=Offline().opinion(payload).model_dump()
            else: value=Offline().critique(payload).model_dump()
            output=[{'type':'message','content':[{'type':'output_text','text':json.dumps(value)}]}]
        return {'id':f'fake-{n}','status':'completed','output':output,'usage':{'input_tokens':3,'output_tokens':2}}
    result=Workflow(cfg, mode='grok', model_factory=lambda trace: Grok(cfg, trace, transport=transport)).run(write(env, iid='C-MOCK'))
    assert result['status']=='paid_mock', result
    assert payments(env[1])==1
    assert len(requests)==5
    assert result['model_calls']==5 and result['correction_count']==0
    for body in requests:
        assert not contains_leak(body)
        assert 'required_decision' not in json.dumps(body)
    assert any(event['event']=='tool_completed' and event['tool']=='lookup_inventory' for event in result['trace'])
    assert any(event['event']=='provider_transmission_attempted' for event in result['trace'])
    assert result['mode']=='grok_live'
