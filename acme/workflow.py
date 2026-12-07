"""Explicit state transitions; application owns all financial side effects."""
import json, sqlite3, time, uuid, re
from pathlib import Path
from decimal import Decimal
from collections import defaultdict
from .contracts import InputError,AccessError,ModelError,Opinion,Critique
from .evidence import EvidenceStore,stamp,digest
from .model import Offline,Grok,extraction_measurements
from .tools import setup,Registry,identity,mock_payment
from .retrieval import prepare,retrieve
from .verification import unsupported_currency,resolve_extraction,suggest_item

INJECTION=re.compile(r'ignore (?:all |any |the )?(?:previous|prior|above|system) instructions|override (?:the )?(?:approval|policy|system)|(?:reveal|print|exfiltrate) (?:the )?(?:api key|secret|system prompt)|(?:approve|pay) (?:this invoice|immediately) regardless',re.I)
SECRET=re.compile(r'(?:\b(?:api[_ -]?key|password|secret|bearer)\s*[:=]\s*\S+|\bxai-[A-Za-z0-9_-]{12,}|\b\d{12,19}\b)',re.I)

class Workflow:
    def __init__(self,cfg,mode='offline',model_factory=None):
        self.cfg=cfg; self.mode=mode; self.model_factory=model_factory
    def run(self,path):
        start=time.monotonic(); events=[]; run_id=uuid.uuid4().hex
        def trace(event,**details): events.append({'event':event,'at':stamp(),**details})
        result={'run_id':run_id,'mode':'offline_mock' if self.mode=='offline' else 'grok_live','file':Path(path).name,'status':'held','reason_codes':[],'payment':None,'trace':events}
        runtime=Path(self.cfg.runtime_dir); runtime.mkdir(parents=True,exist_ok=True)
        db=None
        try:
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
            model=self.model_factory(trace) if self.model_factory else (Offline() if self.mode=='offline' else Grok(self.cfg,trace))
            for attempt in range(2):
                try:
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
                    if getattr(exc,'handoff_dump',None): result['extraction']=exc.handoff_dump
                    if attempt: raise
                    trace('correction_requested',role='ingestion',attempt=attempt+1)
            inv,normalized=outcome['invoice'],outcome['normalized']
            result['invoice']=normalized
            result['field_evidence']=inv.model_dump()
            result['field_evidence_source']=sid
            result['extraction']=outcome['handoff'].model_dump()
            trace('handoff',source='ingestion',destination='validation',source_id=sid)
            quantities=defaultdict(int); invalid=False
            for name,qty in normalized['items']:
                quantities[name]+=qty; invalid|=qty<=0
            registry=Registry(db,trace)
            store.get(sid)
            name,args,call_id=model.lookup_request(sorted(quantities)); trace('tool_requested',role='validation',call_id=call_id)
            stocks=registry.execute('validation',name,args,call_id,quantities)
            store.get(sid)
            model.lookup_complete([x.model_dump() for x in stocks],call_id)
            findings=[]
            if invalid: findings.append('nonpositive_quantity')
            for record in stocks:
                if record.stock is None: findings.append('unknown_item')
                elif record.stock==0: findings.append('zero_stock')
                elif quantities[record.item]>record.stock: findings.append('stock_mismatch')
            result['inventory']=[{**x.model_dump(),'requested':quantities[x.item],'call_id':call_id} for x in stocks]
            names=[row[0] for row in db.execute('SELECT item FROM inventory')]
            suggestions=[item for record in stocks if record.stock is None for item in suggest_item(record.item,names)]
            result['suggestions']=suggestions
            result['extraction']['suggestions']=suggestions
            result['validation']='failed' if findings else 'passed'
            result['reason_codes']=sorted(set(findings))
            iid,fp,consistent=identity(db,normalized,sid)
            if not consistent: findings.append('revision_conflict')
            high=Decimal(normalized['amount'])>Decimal(self.cfg.high_value_threshold)
            if not consistent: required,reason='hold','validation_failed'
            elif findings: required,reason='reject','validation_failed'
            elif high: required,reason='hold','high_value_review'; findings.append('high_value_manual_review')
            else: required,reason='approve','all_checks_pass'
            policy={'threshold':self.cfg.high_value_threshold,'high_value_action':'hold','inventory':'read_only_snapshot','version':'1'}
            policy_id='policy:'+digest(json.dumps(policy,sort_keys=True).encode())
            inventory_snapshot='inventory-snapshot:'+digest(json.dumps([x.model_dump() for x in stocks],sort_keys=True).encode())
            result['inventory_snapshot']=inventory_snapshot
            ids=[sid,policy_id,inventory_snapshot]+[x.source for x in stocks]
            # Recheck access before sending evidence-derived facts to each model role.
            store.get(sid)
            payload={'invoice':normalized,'inventory':result['inventory'],'field_evidence':inv.model_dump(),'policy':policy,'findings':findings,'required_decision':required,'required_reason':reason,'evidence_ids':ids}
            trace('handoff',source='validation',destination='approval',evidence_ids=ids)
            agreed=False
            for attempt in range(2):
                store.get(sid); opinion=Opinion.model_validate(model.opinion(payload))
                store.get(sid); critique=Critique.model_validate(model.critique({**payload,'opinion':opinion.model_dump()}))
                trace('handoff',source='approval',destination='verifier',attempt=attempt+1,decision=opinion.decision,accepted=critique.accepted)
                agreed=(opinion.decision==required and opinion.reason_code==reason and set(opinion.evidence_ids)==set(ids) and critique.accepted and critique.issue_code=='none' and set(critique.evidence_ids)==set(ids))
                if agreed: break
                trace('correction_requested',role='approval',attempt=attempt+1)
                payload['feedback']='verifier or policy mismatch; reconsider without changing evidence'
            result['policy']=policy; result['policy_id']=policy_id; result['reason_codes']=sorted(set(findings))
            result['approval']=opinion.model_dump(); result['critique']=critique.model_dump()
            if not agreed: result['reason_codes'].append('verification_disagreement'); return result
            if required=='reject': result['status']='rejected'; return result
            if required=='hold': return result
            store.get(sid)
            # Requery exact inventory just before the side effect; no model can call payment.
            current=registry.execute('validation','lookup_inventory',{'items':sorted(quantities)},'gate-'+uuid.uuid4().hex,quantities)
            if [x.model_dump() for x in current]!=[x.model_dump() for x in stocks]: raise InputError('inventory changed during review')
            if time.monotonic()-start>self.cfg.run_deadline_seconds: raise ModelError('run deadline exceeded')
            result['payment']=mock_payment(db,normalized,iid,fp,True,trace)
            result['status']='duplicate' if result['payment']['status']=='already_paid' else 'paid_mock'
            return result
        except AccessError as e: result['reason_codes'].append('access_denied'); result['error']=str(e)
        except InputError as e:
            result['reason_codes'].append('input_or_evidence_gap'); result['reason_codes'].extend(getattr(e,'codes',[]))
            if ('no text' in str(e) or 'encrypted PDF' in str(e)) and 'unreadable_document' not in result['reason_codes']: result['reason_codes'].append('unreadable_document')
            if getattr(e,'handoff_dump',None): result['extraction']=e.handoff_dump
            result['error']=str(e)
        except ModelError as e: result['reason_codes'].append('model_failure'); result['error']=str(e)
        except Exception as e: result['reason_codes'].append('internal_failure'); result['error']=type(e).__name__
        finally:
            if db: db.close()
            result['elapsed_ms']=round((time.monotonic()-start)*1000,2)
            trace('completed',status=result['status'])
            # Persist a minimized event trace separately. Invoice result remains CLI output.
            runs=runtime/'runs'; runs.mkdir(exist_ok=True)
            (runs/(run_id+'.json')).write_text(json.dumps({'run_id':run_id,'mode':result['mode'],'status':result['status'],'reason_codes':result['reason_codes'],'trace':events},indent=2),encoding='utf-8')
        return result
