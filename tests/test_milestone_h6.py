"""Focused checks for the live-review and provider-timeout failures. Synthetic documents only."""
import inspect, json, sqlite3, time
from pathlib import Path
from urllib.error import URLError
from acme.contracts import Config, Opinion, Critique, StockClaim
from acme.model import Offline, Grok, classify_transport_error
from acme.review import assessment, inventory_decision_note
from acme.workflow import Workflow

ROOT=Path(__file__).resolve().parents[1]
CLEAN=ROOT/'data'/'fixtures'/'clean.txt'

def env(tmp_path):
    root=tmp_path/'invoices'
    root.mkdir()
    cfg=Config(invoice_root=str(root), runtime_dir=str(tmp_path/'runtime'))
    return root, cfg

def write(root, name, text):
    path=root/name
    path.write_text(text, encoding='utf-8')
    return path

def invoice(iid, vendor, amount, lines, due='2027-04-04'):
    body='\n'.join(lines)
    return f'Invoice ID: {iid}\nVendor: {vendor}\nAmount: {amount}\nDue Date: {due}\n{body}\n'

def payments(cfg):
    database=Path(cfg.runtime_dir)/'inventory.db'
    if not database.exists(): return []
    with sqlite3.connect(database) as db:
        return db.execute('SELECT invoice_id, amount FROM payments').fetchall()

class BothHold(Offline):
    def opinion(self, payload):
        base=super().opinion(payload)
        return base.model_copy(update={'decision':'hold','reason_code':'uncertain','unresolved':['unresolved_issue'],'risks':[]})
    def critique(self, payload):
        base=super().critique(payload)
        return base.model_copy(update={'accepted':True,'issue_code':'uncertain','disposition':'hold','discrepancies':[],'unresolved':True,'feedback':''})

def test_established_unknown_item_stays_a_mandatory_rejection(tmp_path):
    root, cfg=env(tmp_path)
    path=write(root, 'unknown.txt', invoice('SYN-5108', 'Pylon Goods', '990.00', ['MegaBolt x 4']))
    result=Workflow(cfg, model_factory=lambda trace: BothHold()).run(path)
    assert result['status']=='rejected', result
    assert 'unknown_item' in result['reason_codes']
    assert 'verification_disagreement' not in result['reason_codes']
    assert result['payment'] is None and payments(cfg)==[]

def test_aggregate_quantity_above_stock_rejects(tmp_path):
    root, cfg=env(tmp_path)
    path=write(root, 'aggregate.txt', invoice('SYN-7710', 'Harbor Supply', '480.00', ['WidgetA x 8', 'WidgetA x 8']))
    result=Workflow(cfg).run(path)
    assert result['status']=='rejected', result
    assert 'stock_mismatch' in result['reason_codes']
    assert result['inventory'][0]['requested']==16
    assert payments(cfg)==[]

def test_complete_sufficient_invoice_pays_once(tmp_path):
    root, cfg=env(tmp_path)
    path=write(root, 'complete.txt', invoice('SYN-8802', 'Northwind Parts', '640.00', ['WidgetB x 3']))
    result=Workflow(cfg).run(path)
    assert result['status']=='paid_mock', result
    assert result['approval']['reason_code']=='all_checks_pass'
    assert {'inventory-eligibility','high-value-threshold','evidence-support'}<=set(result['approval']['rule_refs'])
    assert {'inventory-eligibility','high-value-threshold','evidence-support'}<=set(result['critique']['rule_refs'])
    assert result['critique']['issue_code']=='none' and result['critique']['unresolved'] is False
    assert payments(cfg)==[('syn-8802','640.00')]

def test_generic_uncertainty_receives_a_targeted_correction_and_can_pay(tmp_path):
    root, cfg=env(tmp_path)
    seen=[]
    class UncertainFirst(Offline):
        n=0
        def opinion(self, payload):
            self.n+=1
            seen.append(payload.get('feedback'))
            base=super().opinion(payload)
            if self.n==1: return base.model_copy(update={'decision':'hold','reason_code':'uncertain','unresolved':['unresolved_issue']})
            return base
    path=write(root, 'generic.txt', invoice('SYN-2404', 'Lumen Tools', '275.00', ['GadgetX x 1']))
    result=Workflow(cfg, model_factory=lambda trace: UncertainFirst()).run(path)
    assert result['status']=='paid_mock', result
    assert result['correction_count']==1
    assert 'specific named discrepancy' in seen[1]
    assert payments(cfg)==[('syn-2404','275.00')]

def test_genuine_uncertainty_on_a_payable_invoice_stays_held(tmp_path):
    root, cfg=env(tmp_path)
    path=write(root, 'unsure.txt', invoice('SYN-2405', 'Lumen Tools', '300.00', ['GadgetX x 1']))
    result=Workflow(cfg, model_factory=lambda trace: BothHold()).run(path)
    assert result['status']=='held', result
    assert result['policy_outcome']['decision']=='allow'
    assert result['payment'] is None and payments(cfg)==[]

def test_approval_and_critique_disagreement_does_not_pay(tmp_path):
    root, cfg=env(tmp_path)
    class HoldApproval(Offline):
        def opinion(self, payload):
            return super().opinion(payload).model_copy(update={'decision':'hold','reason_code':'uncertain','unresolved':['unresolved_issue']})
    path=write(root, 'split.txt', invoice('SYN-2406', 'Lumen Tools', '310.00', ['GadgetX x 1']))
    result=Workflow(cfg, model_factory=lambda trace: HoldApproval()).run(path)
    assert result['status']=='held', result
    assert result['approval']['decision']=='hold' and result['critique']['disposition']=='approve'
    assert 'verification_disagreement' in result['reason_codes']
    assert payments(cfg)==[]

def test_reason_codes_and_free_text_do_not_authorize_payment():
    ids=['src','snap','row','pol','idn']
    evidence=[{'id':item,'kind':kind} for item, kind in zip(ids, ['invoice_source','inventory_snapshot','inventory_row','policy','identity'])]
    inventory=[{'item':'Cog','stock':4,'requested':2}]
    invoice_row={'amount':'10.00'}
    claim=[StockClaim(item='Cog', stock=4, requested=2)]
    reject=Opinion(decision='reject', evidence_ids=ids, reason_code='validation_failed', rule_refs=[], stock_claims=claim, amount_claim='10.00')
    matched=Critique(accepted=True, evidence_ids=ids, issue_code='uncertain', disposition='reject', discrepancies=['free-text note'], unresolved=True)
    assert assessment(reject, matched, evidence, inventory, invoice_row)==(True,'none')
    approve=Opinion(decision='approve', evidence_ids=ids, reason_code='all_checks_pass', rule_refs=['inventory-eligibility','high-value-threshold','evidence-support'], stock_claims=claim, amount_claim='10.00')
    bare=Critique(accepted=True, evidence_ids=ids, issue_code='none', disposition='approve', rule_refs=[], unresolved=False)
    assert assessment(approve, bare, evidence, inventory, invoice_row)==(False,'unsupported_claim')
    held=Opinion(decision='hold', evidence_ids=ids, reason_code='uncertain', stock_claims=claim, amount_claim='10.00')
    other=Critique(accepted=False, evidence_ids=ids, issue_code='decision_conflict', disposition='approve', discrepancies=['decision_conflict'], rule_refs=['inventory-eligibility','high-value-threshold','evidence-support'], unresolved=False)
    assert assessment(held, other, evidence, inventory, invoice_row)[0] is False
    prose=Critique(accepted=True, evidence_ids=ids, issue_code='none', disposition='approve', discrepancies=['free-text material concern'], rule_refs=['inventory-eligibility','high-value-threshold','evidence-support'], unresolved=False)
    assert assessment(approve, prose, evidence, inventory, invoice_row)[0] is False
    assert 'confirmed unknown item' in inventory_decision_note([{'item':'Cog','stock':None,'requested':2}], '10.00', '10000.00')
    assert 'does not turn that inventory failure into a hold' in inventory_decision_note([{'item':'Cog','stock':1,'requested':4}], '15000.00', '10000.00')
    schema=Opinion.model_json_schema()
    critique_schema=Critique.model_json_schema()
    assert 'null stock' in schema['properties']['unresolved']['description']
    assert 'aggregated' in schema['properties']['stock_claims']['description']
    assert 'issue_code' in critique_schema['properties']
    assert 'none when the decision is accepted' in critique_schema['properties']['issue_code']['description']
    assert 'null stock' in inspect.getsource(Grok.opinion) and 'aggregate' in inspect.getsource(Grok.opinion)
    assert 'issue_code none' in inspect.getsource(Grok.critique)

def _grok(cfg, trace, transport):
    return Grok(cfg.model_copy(update={'allow_external_evidence':True}), trace, transport=transport)

def test_temporary_timeout_is_retried_once_during_critique(tmp_path, monkeypatch):
    monkeypatch.setenv('XAI_API_KEY','test-only-not-real')
    root, cfg=env(tmp_path)
    path=write(root, 'retry.txt', CLEAN.read_text(encoding='utf-8').replace('DEMO-001', 'SYN-4419'))
    critique_attempts={'n':0}
    def transport(body, timeout):
        choice=body.get('tool_choice')
        if isinstance(choice, dict):
            return {'id':'lookup','status':'completed','output':[{'type':'function_call','id':'f1','call_id':'call-1','name':'lookup_inventory','arguments':'{"items":["WidgetA"]}'}],'usage':{'input_tokens':3,'output_tokens':1,'total_tokens':4,'cost_in_usd_ticks':10}}
        if choice=='none':
            return {'id':'ack','status':'completed','output':[{'type':'message','content':[{'type':'output_text','text':'acknowledged'}]}],'usage':{'input_tokens':3,'output_tokens':1,'total_tokens':4,'cost_in_usd_ticks':10}}
        payload=json_payload(body)
        if 'passages' in payload:
            value=Offline().extract(payload['passages']).model_dump()
        elif 'opinion' in payload:
            critique_attempts['n']+=1
            if critique_attempts['n']==1: raise TimeoutError('temporary')
            value=Offline().critique(payload).model_dump()
        else:
            value=Offline().opinion(payload).model_dump()
        return {'id':'msg','status':'completed','output':[{'type':'message','content':[{'type':'output_text','text':json.dumps(value)}]}],'usage':{'input_tokens':3,'output_tokens':1,'total_tokens':4,'cost_in_usd_ticks':10}}
    result=Workflow(cfg, mode='grok', model_factory=lambda trace: _grok(cfg, trace, transport)).run(path)
    assert critique_attempts['n']==2
    assert any(event.get('event')=='recovery' and event.get('role')=='critique' for event in result['trace'])
    assert result['mode']=='grok_live' and result['status']=='paid_mock', result
    assert len(payments(cfg))==1

def test_permanent_url_error_stays_held_without_a_cause_or_offline_fallback(tmp_path, monkeypatch):
    monkeypatch.setenv('XAI_API_KEY','test-only-not-real')
    root, cfg=env(tmp_path)
    path=write(root, 'down.txt', CLEAN.read_text(encoding='utf-8').replace('DEMO-001', 'SYN-4420'))
    calls={'n':0}
    def transport(body, timeout):
        calls['n']+=1
        raise URLError('nodename')
    result=Workflow(cfg, mode='grok', model_factory=lambda trace: _grok(cfg, trace, transport)).run(path)
    info=classify_transport_error(URLError('nodename'))
    assert info['transient'] is None and info['category']=='unknown' and info['reason_type']=='str'
    assert 'nodename' not in str(info)
    assert calls['n']==1
    assert result['mode']=='grok_live' and result['status']=='held'
    assert result['provider_failure']['transient'] is None
    assert result['payment'] is None and payments(cfg)==[]
    assert 'offline_mock' not in result['mode']

def test_request_bound_and_run_deadline_stop_a_slow_provider(tmp_path, monkeypatch):
    monkeypatch.setenv('XAI_API_KEY','test-only-not-real')
    root, cfg=env(tmp_path)
    limited=cfg.model_copy(update={'allow_external_evidence':True,'timeout_seconds':1,'run_deadline_seconds':1})
    path=write(root, 'slow.txt', CLEAN.read_text(encoding='utf-8').replace('DEMO-001', 'SYN-4421'))
    calls={'n':0}
    finished={'n':0}
    def transport(body, timeout):
        calls['n']+=1
        time.sleep(5)
        finished['n']+=1
        return {'id':'late','status':'completed','output':[{'type':'message','content':[{'type':'output_text','text':'{"decision":"approve"}'}]}]}
    started=time.monotonic()
    result=Workflow(limited, mode='grok', model_factory=lambda trace: Grok(limited, trace, transport=transport)).run(path)
    elapsed=time.monotonic()-started
    assert calls['n']==1
    assert elapsed<4
    assert result['mode']=='grok_live' and result['status']=='held'
    assert result['payment'] is None and payments(limited)==[]
    while finished['n']==0 and time.monotonic()-started<8: time.sleep(0.05)
    assert finished['n']==1 and calls['n']==1
    assert result['status']=='held' and result['payment'] is None and payments(limited)==[]
    assert not any(event.get('event')=='provider_response_received' for event in result['trace'])

def test_unpaid_predecessor_is_not_returned_as_a_duplicate(tmp_path):
    root, cfg=env(tmp_path)
    text=invoice('SYN-4422', 'Keel Supply', '450.00', ['WidgetB x 2'])
    first=write(root, 'first.txt', text)
    second=write(root, 'second.txt', text)
    held=Workflow(cfg, model_factory=lambda trace: BothHold()).run(first)
    paid=Workflow(cfg).run(second)
    assert held['status']=='held' and held['payment'] is None
    assert paid['status']=='paid_mock', paid
    assert len(payments(cfg))==1

def json_payload(body):
    return json.loads(body['input'][-1]['content'])
