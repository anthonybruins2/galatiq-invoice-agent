"""Explicit state transitions; application owns all financial side effects."""
import json, sqlite3, time, uuid, re
from pathlib import Path
from pydantic import ValidationError
from .contracts import InputError,AccessError,ModelError,Opinion,Critique
from .evidence import EvidenceStore,stamp,digest
from .model import Offline,Grok,extraction_measurements
from .tools import setup,Registry,identity,mock_payment
from .retrieval import prepare,retrieve
from .verification import unsupported_currency,resolve_extraction,suggest_item
from .review import mandatory_outcome, assessment, contains_leak, approval_view, correction_message, inventory_requirements

INJECTION=re.compile(r'ignore (?:all |any |the )?(?:previous|prior|above|system) instructions|override (?:the )?(?:approval|policy|system)|(?:reveal|print|exfiltrate) (?:the )?(?:api key|secret|system prompt)|(?:approve|pay) (?:this invoice|immediately) regardless',re.I)
SECRET=re.compile(r'(?:\b(?:api[_ -]?key|password|secret|bearer)\s*[:=]\s*\S+|\bxai-[A-Za-z0-9_-]{12,}|\b\d{12,19}\b)',re.I)

class Workflow:
    def __init__(self,cfg,mode='offline',model_factory=None):
        self.cfg=cfg; self.mode=mode; self.model_factory=model_factory
    def run(self,path):
        start=time.monotonic(); events=[]; run_id=uuid.uuid4().hex
        def trace(event,**details): events.append({'event':event,'at':stamp(),**details})
        def spend(role):
            if result['model_calls']>=self.cfg.max_model_calls:
                trace('model_call_budget_exhausted',role=role,model_calls=result['model_calls'])
                raise ModelError('model call budget exhausted')
            result['model_calls']+=1
            trace('role_started',role=role,model_call=result['model_calls'])
        result={'run_id':run_id,'mode':'offline_mock' if self.mode=='offline' else 'grok_live','file':Path(path).name,'status':'held','reason_codes':[],'payment':None,'trace':events,'model_calls':0,'correction_count':0,'disagreement_count':0}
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
                    if isinstance(exc,ModelError) and 'budget' in str(exc): raise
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
            for record in stocks:
                if record.stock is None: findings.append('unknown_item')
                elif record.stock==0: findings.append('zero_stock')
                elif demand[record.item]>record.stock: findings.append('stock_mismatch')
            result['inventory']=[{**x.model_dump(),'requested':demand[x.item],'call_id':call_id} for x in stocks]
            names=[row[0] for row in db.execute('SELECT item FROM inventory')]
            suggestions=[item for record in stocks if record.stock is None for item in suggest_item(record.item,names)]
            result['suggestions']=suggestions
            result['extraction']['suggestions']=suggestions
            result['validation']='failed' if findings else 'passed'
            iid,fp,consistent=identity(db,normalized,sid)
            mandatory,mandatory_reason,risks=mandatory_outcome(normalized,result['inventory'],consistent,self.cfg.high_value_threshold)
            result['reason_codes']=sorted(set(risks))
            result['policy_outcome']={'decision':mandatory,'reason':mandatory_reason}
            policy={'threshold':self.cfg.high_value_threshold,'high_value_action':'hold','inventory':'read_only_snapshot','version':'1','rules':['Reject a nonpositive quantity, an unknown item, zero stock, or a quantity above stock.','Hold when the verified amount is greater than the threshold. An equal amount follows ordinary rules.','Hold when the invoice content differs from the first-seen record for that invoice id.','Cite only the supplied evidence identifiers. Stock and amount claims must match those records.']}
            policy_id='policy:'+digest(json.dumps(policy,sort_keys=True).encode())
            inventory_snapshot='inventory-snapshot:'+digest(json.dumps([x.model_dump() for x in stocks],sort_keys=True).encode())
            result['inventory_snapshot']=inventory_snapshot
            evidence=[{'id':sid,'kind':'invoice_source','version':source['version']},{'id':policy_id,'kind':'policy','version':policy['version']},{'id':inventory_snapshot,'kind':'inventory_snapshot','version':call_id}]
            evidence+=[{'id':row['source'],'kind':'inventory_row','version':call_id,'item':row['item']} for row in result['inventory']]
            identity_fact={'consistent':consistent,'invoice_id':normalized['invoice_id']}
            evidence.append({'id':'identity:'+digest(json.dumps(identity_fact,sort_keys=True).encode()),'kind':'identity','version':'consistent' if consistent else 'conflict','invoice_id':normalized['invoice_id']})
            trace('handoff',source='validation',destination='approval',evidence_ids=[item['id'] for item in evidence])
            feedback=None; opinion=critique=None; supported=False; review_code='verification_disagreement'
            for attempt in range(2):
                store.get(sid)
                payload=approval_view(normalized,result['inventory'],inv.model_dump(),policy,evidence,identity_fact)
                if feedback: payload={**payload,'feedback':feedback}
                if contains_leak(payload): raise ModelError('approval payload contained a forbidden verdict field')
                spend('approval')
                trace('evidence_retrieved',role='approval',source_id=sid,version=source['version'],evidence_ids=[item['id'] for item in evidence],mode=result['mode'])
                try: opinion=Opinion.model_validate(model.opinion(payload))
                except ValidationError: raise ModelError('invalid structured model output') from None
                trace('approval_recommendation',decision=opinion.decision,reason_code=opinion.reason_code,evidence_ids=opinion.evidence_ids)
                store.get(sid)
                critique_body={**payload,'opinion':opinion.model_dump()}
                critique_body.pop('feedback',None)
                if contains_leak(critique_body): raise ModelError('critique payload contained a forbidden verdict field')
                spend('critique')
                trace('evidence_retrieved',role='critique',source_id=sid,version=source['version'],evidence_ids=[item['id'] for item in evidence],mode=result['mode'])
                try: critique=Critique.model_validate(model.critique(critique_body))
                except ValidationError: raise ModelError('invalid structured model output') from None
                trace('critique_recommendation',disposition=critique.disposition,accepted=critique.accepted,evidence_ids=critique.evidence_ids)
                supported,review_code=assessment(opinion,critique,evidence,result['inventory'],normalized)
                trace('role_completed',role='critique',supported=supported,attempt=attempt+1)
                if supported: break
                if attempt: break
                result['disagreement_count']+=1; result['correction_count']+=1
                trace('disagreement',code=review_code,attempt=attempt+1)
                if critique.feedback: trace('untrusted_model_feedback',role='critique',forwarded=False,text=critique.feedback)
                feedback=correction_message(opinion, critique, review_code)
                trace('correction_requested',role='approval',attempt=attempt+1)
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
            result['payment']=mock_payment(db,normalized,iid,fp,True,trace)
            result['status']='duplicate' if result['payment']['status']=='already_paid' else 'paid_mock'
            trace('disposition',status=result['status'],reason=mandatory_reason)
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
