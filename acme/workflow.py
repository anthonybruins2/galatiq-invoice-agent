"""Explicit state transitions; application owns all financial side effects."""
import json, sqlite3, time, uuid, re
from pathlib import Path
from pydantic import ValidationError
from .contracts import InputError,AccessError,ModelError,Opinion,Critique,Lookup
from .evidence import EvidenceStore,stamp,digest
from .model import Offline,Grok,extraction_measurements
from .pace import RequestScheduler
from .tools import setup,Registry,lookup_inventory
from . import ledger
from .review import CORRECTION_MESSAGES, RULES
from .retrieval import prepare,retrieve
from .verification import unsupported_currency,resolve_extraction,suggest_item,partial_line_facts
from .review import mandatory_outcome, assessment, contains_leak, approval_view, correction_message, inventory_decision_note, inventory_requirements

INJECTION=re.compile(r'ignore (?:all |any |the )?(?:previous|prior|above|system) instructions|override (?:the )?(?:approval|policy|system)|(?:reveal|print|exfiltrate) (?:the )?(?:api key|secret|system prompt)|(?:approve|pay) (?:this invoice|immediately) regardless',re.I)
SECRET=re.compile(r'(?:\b(?:api[_ -]?key|password|secret|bearer)\s*[:=]\s*\S+|\bxai-[A-Za-z0-9_-]{12,}|\b\d{12,19}\b)',re.I)

class Workflow:
    def __init__(self,cfg,mode='offline',model_factory=None):
        self.cfg=cfg; self.mode=mode; self.model_factory=model_factory
        self.pace=RequestScheduler(cfg)
    def run(self,path):
        batch_wait=0 if self.mode=='offline' else self.pace.wait_outside_deadline()
        start=time.monotonic(); events=[]; run_id=uuid.uuid4().hex
        def trace(event,**details): events.append({'event':event,'at':stamp(),**details})
        def spend(role):
            if result['model_calls']>=self.cfg.max_model_calls:
                trace('model_call_budget_exhausted',role=role,model_calls=result['model_calls'])
                raise ModelError('model call budget exhausted')
            result['model_calls']+=1
            trace('role_started',role=role,model_call=result['model_calls'])
        result={'run_id':run_id,'mode':'offline_mock' if self.mode=='offline' else 'grok_live','file':Path(path).name,'status':'held','reason_codes':[],'payment':None,'trace':events,'model_calls':0,'correction_count':0,'disagreement_count':0,'rate_limit_wait_ms':batch_wait}
        if batch_wait: trace('rate_limit_wait', wait_ms=batch_wait, scope='batch', sent=True)
        runtime=Path(self.cfg.runtime_dir); runtime.mkdir(parents=True,exist_ok=True)
        db=None
        store=None
        try:
            if self.mode!='offline' and self.pace.deferred_seconds:
                trace('rate_limit_wait', wait_ms=round(self.pace.deferred_seconds*1000,1), scope='batch', sent=False)
                raise ModelError('provider cooldown exceeds the supported waiting budget')
            db=sqlite3.connect(runtime/'inventory.db',timeout=1); setup(db)
            store=EvidenceStore(db,self.cfg.invoice_root,runtime,self.cfg)
            sid=store.ingest(path); result['source_id']=sid
            evidence=store.get(sid); trace('retrieved',role='ingestion',source_id=sid,anchors=list(evidence))
            if any(INJECTION.search(v) or SECRET.search(v) for v in evidence.values()): raise InputError('suspicious instructions or potentially sensitive data; manual review')
            source=store.describe(sid)
            if unsupported_currency(evidence): raise InputError('unsupported currency; USD only', codes=['unsupported_currency'])
            # Small invoices are retrieved whole. A partial selection is recorded and cannot be approved.
            retrieved=retrieve(prepare(source,evidence),self.cfg.retrieval_budget_chars)
            trace('retrieval_coverage',role='ingestion',source_id=sid,complete=retrieved['complete'],omitted=retrieved['omitted'])
            if not retrieved['complete']: raise InputError('retrieval budget exceeded; omitted evidence was not sent', codes=['retrieval_budget_exceeded'])
            model=self.model_factory(trace) if self.model_factory else (Offline() if self.mode=='offline' else Grok(self.cfg,trace,pace=self.pace,clock=self.pace.clock))
            for attempt in range(2):
                try:
                    spend('extraction')
                    current=store.get(sid); source=store.describe(sid)
                    feedback=None if attempt==0 else 'field verification failed'
                    measured=extraction_measurements(current,feedback,self.cfg)
                    execution_mode='offline_mock' if type(model) is Offline else ('grok_live' if type(model) is Grok else 'mocked')
                    prepared={'role':'ingestion','source_id':sid,'version':source['version'],'anchors':list(current),'mode':execution_mode,**measured}
                    trace('evidence_prepared',**prepared)
                    if measured['serialized_input_chars']>self.cfg.model_input_budget_chars:
                        trace('evidence_blocked',**prepared)
                        raise InputError('model input budget exceeded; evidence was not truncated', codes=['model_input_budget_exceeded'])
                    if type(model) is not Grok:
                        trace('evidence_supplied',**prepared)
                    outcome=resolve_extraction(model,current,source,feedback,allow_flexible=type(model) is Offline)
                    break
                except (InputError,ModelError,ValueError) as exc:
                    if isinstance(exc,ModelError) and ('budget' in str(exc) or 'deadline' in str(exc)): raise
                    if isinstance(exc,ModelError) and _http_retry_blocked(exc): raise
                    if getattr(exc,'handoff_dump',None): result['extraction']=exc.handoff_dump
                    if attempt: raise
                    trace('correction_requested',role='ingestion',attempt=attempt+1)
            inv,normalized=outcome['invoice'],outcome['normalized']
            result['invoice']=normalized
            result['field_evidence']=inv.model_dump()
            result['field_evidence_source']=sid
            result['extraction']=outcome['handoff'].model_dump()
            trace('role_completed',role='extraction',source_id=sid)
            trace('handoff',source='ingestion',destination='validation',source_id=sid)
            demand, invalid=inventory_requirements(normalized['items'])
            registry=Registry(db,trace)
            store.get(sid)
            spend('validation')
            name,args,call_id=model.lookup_request(sorted(demand)); trace('tool_requested',role='validation',call_id=call_id)
            stocks=registry.execute('validation',name,args,call_id,demand)
            store.get(sid)
            spend('validation')
            model.lookup_complete([x.model_dump() for x in stocks],call_id)
            trace('role_completed',role='validation',call_id=call_id)
            findings=[]
            if invalid: findings.append('nonpositive_quantity')
            for stock in stocks:
                if stock.stock is None: findings.append('unknown_item')
                elif stock.stock==0: findings.append('zero_stock')
                elif demand[stock.item]>stock.stock: findings.append('stock_mismatch')
            result['inventory']=[{**x.model_dump(),'requested':demand[x.item],'call_id':call_id} for x in stocks]
            names=[row[0] for row in db.execute('SELECT item FROM inventory')]
            suggestions=[item for record in stocks if record.stock is None for item in suggest_item(record.item,names)]
            result['suggestions']=suggestions
            result['extraction']['suggestions']=suggestions
            result['validation']='failed' if findings else 'passed'
            record=ledger.register(db,normalized,sid)
            result['identity']=_public_identity(record)
            if record['disposition'] in ('collision','legacy','revision'):
                code={'collision':'identity_collision','legacy':'legacy_identity_unscoped','revision':'revision_conflict'}[record['disposition']]
                result['reason_codes']=[code]
                trace('disposition',status='held',reason=code); return result
            if record['disposition']=='authorized':
                applied=ledger.apply_revision(db,normalized,sid)
                if not applied['ok']:
                    result['reason_codes']=[applied['reason']]; trace('disposition',status='held',reason=applied['reason']); return result
                record={**record,'fingerprint':applied['fingerprint'],'version':applied['version'],'consistent':True}
                result['identity']=_public_identity(record)
            consistent=True
            mandatory,mandatory_reason,risks=mandatory_outcome(normalized,result['inventory'],consistent,self.cfg.high_value_threshold)
            result['reason_codes']=sorted(set(risks))
            result['policy_outcome']={'decision':mandatory,'reason':mandatory_reason}
            policy={'threshold':self.cfg.high_value_threshold,'high_value_action':'hold','inventory':'read_only_snapshot','version':'1','rules':['Reject a nonpositive quantity, an unknown item, zero stock, or a requested quantity above stock. A null stock value is a confirmed unknown item, not missing evidence. The requested quantity is the sum of repeated lines for that item. An inventory failure remains a rejection when the amount is also above the threshold.','Hold when the verified amount is greater than the threshold and inventory does not require rejection. An equal amount follows ordinary rules. Sufficient stock and a complete amount at or below the threshold support approve. Use uncertain only for a specific discrepancy these records do not settle.','Hold when canonical content differs from the active version of the same vendor label and invoice id. A different vendor label with the same invoice id is a collision and is not merged.','Cite only the supplied evidence identifiers. Stock and amount claims must match those records. An approve recommendation cites inventory-eligibility, high-value-threshold, and evidence-support.']}
            policy_id='policy:'+digest(json.dumps(policy,sort_keys=True).encode())
            inventory_snapshot='inventory-snapshot:'+digest(json.dumps([x.model_dump() for x in stocks],sort_keys=True).encode())
            result['inventory_snapshot']=inventory_snapshot
            evidence=[{'id':sid,'kind':'invoice_source','version':source['version']},{'id':policy_id,'kind':'policy','version':policy['version']},{'id':inventory_snapshot,'kind':'inventory_snapshot','version':call_id}]
            evidence+=[{'id':row['source'],'kind':'inventory_row','version':call_id,'item':row['item']} for row in result['inventory']]
            identity_fact={'consistent':consistent,'invoice_id':normalized['invoice_id']}
            evidence.append({'id':'identity:'+digest(json.dumps(identity_fact,sort_keys=True).encode()),'kind':'identity','version':'consistent' if consistent else 'conflict','invoice_id':normalized['invoice_id']})
            result['evidence_catalog']=[item['id'] for item in evidence]
            trace('handoff',source='validation',destination='approval',evidence_ids=[item['id'] for item in evidence])
            feedback=None; opinion=critique=None; supported=False; review_code='verification_disagreement'
            for attempt in range(2):
                store.get(sid)
                payload=approval_view(normalized,result['inventory'],inv.model_dump(),policy,evidence,identity_fact)
                if feedback: payload={**payload,'feedback':feedback}
                if contains_leak(payload): raise ModelError('approval payload contained a forbidden verdict field')
                spend('approval')
                trace('evidence_retrieved',role='approval',source_id=sid,version=source['version'],evidence_ids=[item['id'] for item in evidence],mode=result['mode'])
                try: opinion=Opinion.model_validate(_retry_transient(trace,'approval',lambda: model.opinion(payload)))
                except ValidationError: raise ModelError('invalid structured model output') from None
                trace('approval_recommendation',decision=opinion.decision,reason_code=opinion.reason_code,evidence_ids=opinion.evidence_ids)
                result['approval']=opinion.model_dump()
                intact=_view_intact(payload, normalized)
                store.get(sid)
                critique_body={**approval_view(normalized,result['inventory'],inv.model_dump(),policy,evidence,identity_fact),'opinion':_review_for_model(opinion)}
                critique_body.pop('feedback',None)
                if contains_leak(critique_body): raise ModelError('critique payload contained a forbidden verdict field')
                spend('critique')
                trace('evidence_retrieved',role='critique',source_id=sid,version=source['version'],evidence_ids=[item['id'] for item in evidence],mode=result['mode'])
                try: critique=Critique.model_validate(_retry_transient(trace,'critique',lambda: model.critique(critique_body)))
                except ValidationError: raise ModelError('invalid structured model output') from None
                trace('critique_recommendation',disposition=critique.disposition,accepted=critique.accepted,evidence_ids=critique.evidence_ids)
                result['critique']=critique.model_dump()
                supported,review_code=assessment(opinion,critique,evidence,result['inventory'],normalized)
                trace('role_completed',role='critique',supported=supported,attempt=attempt+1)
                if not intact:
                    supported=False; review_code='verification_disagreement'; break
                if supported: break
                if attempt: break
                result['disagreement_count']+=1; result['correction_count']+=1
                trace('disagreement',code=review_code,attempt=attempt+1)
                feedback=correction_message(opinion, critique, review_code)
                note=inventory_decision_note(result['inventory'], normalized['amount'], self.cfg.high_value_threshold)
                if note: feedback=f'{feedback} {note}'
                trace('correction_requested',role='approval',attempt=attempt+1,categories=_correction_categories(opinion, critique, review_code))
            result['policy']=policy; result['policy_id']=policy_id
            result['approval']=opinion.model_dump(); result['critique']=critique.model_dump()
            trace('policy_outcome',decision=mandatory,reason=mandatory_reason)
            if not supported:
                if review_code not in result['reason_codes']: result['reason_codes'].append(review_code)
                if 'verification_disagreement' not in result['reason_codes']: result['reason_codes'].append('verification_disagreement')
                trace('disposition',status='held',reason=review_code); return result
            if mandatory=='reject':
                result['status']='rejected'; trace('disposition',status='rejected',reason=mandatory_reason); return result
            if mandatory=='hold' or opinion.decision!='approve' or critique.disposition!='approve':
                trace('disposition',status='held',reason=mandatory_reason); return result
            store.get(sid)
            # Requery exact inventory just before the side effect; no model can call payment.
            current=registry.execute('validation','lookup_inventory',{'items':sorted(demand)},'gate-'+uuid.uuid4().hex,demand)
            if [x.model_dump() for x in current]!=[x.model_dump() for x in stocks]: raise InputError('inventory changed during review')
            if time.monotonic()-start>self.cfg.run_deadline_seconds: raise ModelError('run deadline exceeded')
            payment=ledger.commit_simulated_payment(db,normalized,record['obligation_id'],record['fingerprint'],sid,[(item.item, item.stock) for item in stocks],demand,self.cfg.high_value_threshold,opinion.decision,critique.disposition,critique.accepted,trace)
            if payment['status']=='blocked':
                result['reason_codes'].append(payment['reason']); trace('disposition',status='held',reason=payment['reason']); return result
            result['payment']={key:payment[key] for key in ('status','payment_id') if key in payment}
            if 'call_id' in payment: result['payment']['call_id']=payment['call_id']
            result['status']='duplicate' if payment['status']=='already_paid' else 'paid_mock'
            trace('disposition',status=result['status'],reason=mandatory_reason)
            return result
        except AccessError as e: result['reason_codes'].append('access_denied'); result['error']=str(e)
        except InputError as e:
            result['reason_codes'].append('input_or_evidence_gap'); result['reason_codes'].extend(getattr(e,'codes',[]))
            if ('no text' in str(e) or 'encrypted PDF' in str(e)) and 'unreadable_document' not in result['reason_codes']: result['reason_codes'].append('unreadable_document')
            if getattr(e,'handoff_dump',None): result['extraction']=e.handoff_dump
            result['error']=str(e)
            _attach_partial(db, store, result, trace)
        except ModelError as e:
            result['reason_codes'].append('model_failure'); result['error']=str(e)
            if getattr(e,'diagnostics',None): result['provider_failure']=dict(e.diagnostics)
        except Exception as e: result['reason_codes'].append('internal_failure'); result['error']=type(e).__name__
        finally:
            _sanitize(result, events)
            if db: db.close()
            result['elapsed_ms']=round((time.monotonic()-start)*1000,2)
            result['rate_limit_wait_ms']=round(sum(event.get('wait_ms') or 0 for event in events if event.get('event')=='rate_limit_wait' and event.get('scope') in ('request','batch') and event.get('sent') is not False),1)
            trace('completed',status=result['status'])
            runs=runtime/'runs'; runs.mkdir(exist_ok=True)
            (runs/(run_id+'.json')).write_text(json.dumps({'run_id':run_id,'mode':result['mode'],'status':result['status'],'reason_codes':result['reason_codes'],'trace':events},indent=2),encoding='utf-8')
        return result

def _attach_partial(db, store, result, trace):
    """Record source-supported line findings after a hold. This lookup does not call a model or pay."""
    if db is None or store is None or not result.get('source_id') or result.get('inventory') or result.get('partial_validation'): return
    try:
        evidence=store.get(result['source_id'])
        facts, unresolved=partial_line_facts(evidence)
        demand, nonpositive=inventory_requirements([(row['item'], row['quantity']) for row in facts])
        stocks=lookup_inventory(db, Lookup(items=sorted(demand))) if demand else []
        by_item={row.item:row for row in stocks}
        findings=['nonpositive_quantity'] if nonpositive else []
        lines=[]
        for fact in facts:
            stock=by_item.get(fact['item'])
            available=None if stock is None else stock.stock
            requested=demand.get(fact['item'], fact['quantity'])
            if fact['quantity']<=0: finding='nonpositive_quantity'
            elif available is None: finding='unknown_item'
            elif available==0: finding='zero_stock'
            elif requested>available: finding='stock_mismatch'
            else: finding=None
            if finding and finding not in findings: findings.append(finding)
            lines.append({**fact,'requested':requested,'stock':available,'source':None if stock is None else stock.source,'finding':finding})
        result['partial_validation']={'coverage':'partial','complete':False,'findings':findings,'unresolved_fields':unresolved,'lines':lines}
        result['validation']='partial'
        trace('partial_validation',coverage='partial',findings=findings,line_count=len(lines))
    except Exception as exc:
        result['partial_validation']={'coverage':'partial','complete':False,'findings':[],'unresolved_fields':[],'lines':[],'error':type(exc).__name__}
        result['validation']='partial'
        trace('partial_validation',coverage='partial',error=type(exc).__name__)

def _http_retry_blocked(exc):
    """A permanent or unknown HTTP failure does not spend another provider call."""
    info=getattr(exc,'diagnostics',None) or {}
    return info.get('transport')=='http' and info.get('transient') is not True

def _retry_transient(trace, role, fn):
    """One more attempt after a reliably temporary transport failure. Permanent failures propagate."""
    try: return fn()
    except ModelError as exc:
        info=getattr(exc,'diagnostics',None) or {}
        if info.get('transient') is not True: raise
        trace('recovery',role=role,category='transient_transport')
        return fn()

def _public_identity(record):
    keys=('obligation_id','vendor_key','vendor_value','invoice_key','invoice_value','fingerprint','source_id','version','active_fingerprint','payment_status','collision')
    return {key:record.get(key) for key in keys}

def _correction_categories(opinion, critique, review_code):
    found=[]
    for code in list(critique.discrepancies)+[review_code]:
        if code in CORRECTION_MESSAGES and code not in found: found.append(code)
    if opinion.decision=='approve' and opinion.unresolved: found.append('unresolved_issue')
    if opinion.decision=='approve' and opinion.reason_code!='all_checks_pass': found.append('incompatible_reason')
    if opinion.decision=='approve' and opinion.risks: found.append('material_risk')
    return found or ['decision_conflict']

_RISKS=frozenset({'nonpositive_quantity','unknown_item','zero_stock','stock_mismatch','revision_conflict','high_value_manual_review','material_risk'})
_REASONS=frozenset({'all_checks_pass','validation_failed','high_value_review','insufficient_evidence','uncertain'})

def _view_intact(payload, normalized):
    """A substituted adapter may mutate the approval dict. The trusted invoice is the comparison."""
    invoice=payload.get('invoice')
    if not isinstance(invoice, dict): return False
    try: items=[(str(name), int(qty)) for name, qty in invoice.get('items')]
    except (TypeError, ValueError): return False
    expected=[(str(name), int(qty)) for name, qty in normalized['items']]
    return invoice.get('invoice_id')==normalized['invoice_id'] and invoice.get('vendor')==normalized['vendor'] and str(invoice.get('amount'))==str(normalized['amount']) and str(invoice.get('due_date'))==str(normalized['due_date']) and items==expected

def _review_for_model(opinion):
    """Forward categories, not arbitrary model text, into the critique request."""
    body=opinion.model_dump()
    body.pop('rationale', None)
    body['unresolved']=['unresolved_issue'] if body.get('unresolved') else []
    body['risks']=[code for code in body.get('risks', []) if code in _RISKS]
    return body

def _present_review(record, allowed):
    if not isinstance(record, dict): return record
    presented={}
    for key, value in record.items():
        if key in ('rationale','feedback'): continue
        if key=='unresolved' and isinstance(value, list):
            presented[key]=['unresolved_issue'] if value else []
        elif key=='unresolved':
            presented[key]=value
        elif key=='discrepancies':
            presented[key]=[code for code in value if code in CORRECTION_MESSAGES]
        elif key=='risks':
            presented[key]=[code for code in value if code in _RISKS]
        elif key=='evidence_ids':
            presented[key]=[item for item in value if item in allowed]
        elif key=='rule_refs':
            presented[key]=[item for item in value if item in RULES]
        elif key=='reason_code':
            presented[key]=value if value in _REASONS else 'uncertain'
        elif key=='stock_claims':
            presented[key]=[_present_claim(item) for item in value if isinstance(item, dict)]
        elif key=='amount_claim':
            presented[key]=value
        else:
            presented[key]=value
    return presented

def _present_claim(claim):
    return {key:claim.get(key) for key in ('item','stock','requested')}

def _sanitize(result, events):
    allowed=set(result.pop('evidence_catalog', []) or [])
    for key in ('source_id','policy_id','inventory_snapshot'):
        if result.get(key): allowed.add(result[key])
    for row in result.get('inventory') or []:
        if isinstance(row, dict) and row.get('source'): allowed.add(row['source'])
    for key in ('approval','critique'):
        if key in result: result[key]=_present_review(result.get(key), allowed)
    verified=result.get('invoice') if isinstance(result.get('invoice'), dict) else {}
    approval=result.get('approval')
    if isinstance(approval, dict) and 'amount_claim' in approval and str(approval.get('amount_claim'))!=str(verified.get('amount')):
        approval.pop('amount_claim', None)
    home=str(Path.home())
    def clean(value):
        if isinstance(value, str):
            if SECRET.search(value): return '[redacted]'
            if home and home in value: return value.replace(home, '[home]')
            return value
        if isinstance(value, list): return [clean(item) for item in value]
        if isinstance(value, dict): return {key:clean(item) for key, item in value.items() if key not in ('feedback','rationale')}
        return value
    for key in ('approval','critique','error','extraction','suggestions','provider_failure'):
        if key in result: result[key]=clean(result[key])
    events[:]=[clean(event) for event in events]
    result['trace']=events
