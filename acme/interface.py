"""Presentation helpers for the local interface. The workflow remains the processor."""
import csv, io, json, sqlite3
from decimal import Decimal
from pathlib import Path
from .contracts import Config
from .workflow import Workflow

MODE_LABELS={'offline_mock':'Offline Demonstration','grok_live':'Grok Live','mocked':'Injected test transport'}
STATUS_LABELS={'paid_mock':'Simulated payment','rejected':'Rejected','held':'Held','duplicate':'Duplicate receipt'}
REASONS={
    'stock_mismatch':'A requested quantity is above the authoritative stock.',
    'unknown_item':'An item is not in the inventory snapshot.',
    'zero_stock':'The item has no available stock.',
    'nonpositive_quantity':'A line quantity is not positive.',
    'high_value_manual_review':'The verified amount is above the manual-review threshold.',
    'unsupported_currency':'The document uses a currency other than USD.',
    'revision_conflict':'Changed content for an existing obligation was not authorized, so no payment was created.',
    'invalid_extracted_value':'A required value is present but is not a supported invoice field.',
    'unsupported_claim':'A claim or an approval citation is not supported by the verified records.',
    'unsupported_evidence':'A cited evidence identifier is not in the catalog for this invoice.',
    'verification_disagreement':'The approval and verifier did not produce a supported pair.',
    'input_or_evidence_gap':'The document could not be ingested or the required evidence is incomplete.',
    'unreadable_document':'The document has no usable text.',
    'model_failure':'The selected model did not return a usable response. Offline mode was not substituted.',
    'internal_failure':'The application stopped on an internal error.',
    'access_denied':'The source is not available to this run.',
    'identity_collision':'A similar obligation needs review before payment.',
    'duplicate':'This obligation already has a simulated payment.',
    'retrieval_budget_exceeded':'The document did not fit the retrieval budget.',
    'model_input_budget_exceeded':'The evidence did not fit the model input budget.',
}

def mode_label(mode):
    return MODE_LABELS.get(mode, mode or 'unavailable')

def status_label(status):
    return STATUS_LABELS.get(status, status or 'unavailable')

def explain(code):
    return REASONS.get(code, code)

def load_config(path, runtime_dir=None):
    cfg=Config.model_validate_json(Path(path).read_text(encoding='utf-8'))
    if runtime_dir and str(runtime_dir).strip():
        cfg=cfg.model_copy(update={'runtime_dir':str(runtime_dir).strip()})
    return cfg

def workflow_mode(selection):
    """Map the screen choice to the workflow mode. There is no silent substitute."""
    if selection=='Grok Live': return 'grok'
    if selection=='Offline Demonstration': return 'offline'
    raise ValueError('unknown execution mode')

def processing_order(names):
    """Filename order, matching the CLI and evaluation harness. The name is not an obligation identity."""
    return sorted((Path(str(name)).name for name in names), key=lambda name: name)

def execution_configuration(cfg, selection, credential_configured):
    """Read the configuration object the workflow will use. Values are not copied from a sample."""
    try: mode=workflow_mode(selection)
    except ValueError: mode=None
    token_cap=cfg.max_tokens_per_window
    mode_name='offline_mock' if mode=='offline' else 'grok_live' if mode=='grok' else 'unavailable'
    return [
        {'label':'Execution mode','value':mode_label(mode_name)},
        {'label':'Workflow mode','value':mode_name},
        {'label':'Model','value':cfg.model},
        {'label':'External evidence','value':'authorized' if cfg.allow_external_evidence else 'not authorized'},
        {'label':'Provider credential','value':'configured' if credential_configured else 'not configured'},
        {'label':'Minimum request interval','value':f'{cfg.min_request_interval_seconds} seconds'},
        {'label':'Maximum requests per window','value':'unset' if not cfg.max_requests_per_window else str(cfg.max_requests_per_window)},
        {'label':'Request window','value':f'{cfg.request_window_seconds} seconds'},
        {'label':'Token budget per window','value':'unset' if not token_cap else str(token_cap)},
        {'label':'Token window','value':f'{cfg.token_window_seconds} seconds'},
        {'label':'Fallback backoff','value':f'{cfg.rate_limit_backoff_seconds} seconds, cap {cfg.rate_limit_backoff_cap_seconds} seconds'},
        {'label':'Provider timeout','value':f'{cfg.timeout_seconds} seconds'},
        {'label':'Document deadline','value':f'{cfg.run_deadline_seconds} seconds'},
        {'label':'Maximum model calls','value':str(cfg.max_model_calls)},
        {'label':'High-value threshold','value':format_usd(cfg.high_value_threshold)},
        {'label':'Payments','value':'simulated'},
        {'label':'Offline fallback','value':'disabled' if mode=='grok' else 'not used; this session is the offline demonstration'},
    ]

def store_uploads(uploads, directory):
    """Write each upload under an approved invoice root, keeping only the file name."""
    directory=Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    stored=[]
    used=set()
    for index, upload in enumerate(uploads, start=1):
        name=Path(str(upload[0])).name or f'upload-{index}'
        target=directory/name
        if name in used or target.exists():
            target=directory/f'{index}-{name}'
        used.add(target.name)
        target.write_bytes(upload[1])
        stored.append(target)
    return stored

def process_paths(paths, cfg, mode='offline'):
    """Run the existing workflow. A rerun of an already paid invoice returns the existing receipt."""
    workflow=Workflow(cfg, mode)
    return [workflow.run(path) for path in paths]

def process_uploads(uploads, cfg, selection):
    """Copy uploads into this run's runtime and approve that directory as their invoice root."""
    root=Path(cfg.runtime_dir)/'uploads'
    paths=sorted(store_uploads(uploads, root), key=lambda path: path.name)
    scoped=cfg.model_copy(update={'invoice_root':str(root)})
    results=process_paths(paths, scoped, workflow_mode(selection))
    (Path(cfg.runtime_dir)/'website-batch-results.json').write_text(json.dumps(results, indent=2, default=str), encoding='utf-8')
    return results

def _fact(value):
    return value if isinstance(value, dict) else {}

def evidence_rows(result):
    """Field values and locators from the workflow. A missing verification status is not treated as verified."""
    evidence=result.get('field_evidence') or {}
    recorded={row.get('field'):row for row in (result.get('extraction') or {}).get('fields') or [] if isinstance(row, dict)}
    source=result.get('field_evidence_source') or result.get('source_id')
    rows=[]
    def add(field, fact):
        check=recorded.get(field) or {}
        status=check.get('status')
        if status not in ('verified','unresolved'):
            status='not recorded'
        rows.append({'field':field,'value':fact.get('value'),'anchor':fact.get('anchor') or check.get('anchor'),'quote':fact.get('quote'),'source_id':source,'status':status})
    for field in ('invoice_id','vendor','amount','due_date'):
        add(field, _fact(evidence.get(field)))
    for index, line in enumerate(evidence.get('items') or []):
        line=line or {}
        add(f'items[{index}].item', _fact(line.get('item')))
        add(f'items[{index}].quantity', _fact(line.get('quantity')))
    for field, check in recorded.items():
        if field not in {row['field'] for row in rows}:
            add(field, {'anchor':check.get('anchor')})
    return rows

def inventory_rows(result):
    """Show the workflow's inventory rows. The difference is display arithmetic on those rows."""
    if result.get('inventory'):
        rows=[]
        for row in result.get('inventory') or []:
            stock, requested=row.get('stock'), row.get('requested')
            difference=stock-requested if isinstance(stock, int) and isinstance(requested, int) else None
            rows.append({'item':row.get('item'),'requested':requested,'available':stock,'difference':difference,'source':row.get('source'),'call_id':row.get('call_id'),'validation':result.get('validation') or 'not recorded','finding':None,'anchor':None,'quote':None})
        return rows
    rows=[]
    for line in (result.get('partial_validation') or {}).get('lines') or []:
        stock, requested=line.get('stock'), line.get('quantity')
        difference=stock-requested if isinstance(stock, int) and isinstance(requested, int) else None
        rows.append({'item':line.get('item'),'requested':requested,'available':stock,'difference':difference,'source':line.get('source'),'call_id':'application-partial-lookup','validation':'partial','finding':line.get('finding'),'anchor':line.get('item_anchor'),'quote':line.get('item_quote')})
    return rows

def _events(result):
    return [event for event in result.get('trace') or [] if isinstance(event, dict)]

def provider_usage(result):
    responses=[event for event in _events(result) if event.get('event')=='provider_response_received']
    if not responses:
        return {'responses':None,'latency_ms':None,'total_tokens':None,'cost_ticks':None}
    tokens=[]
    ticks=[]
    latency=0
    tokens_known=True
    cost_known=True
    for event in responses:
        usage=event.get('usage') or {}
        latency+=event.get('elapsed_ms') or 0
        if usage.get('total_tokens') is None: tokens_known=False
        else: tokens.append(usage['total_tokens'])
        if usage.get('cost_in_usd_ticks') is None: cost_known=False
        else: ticks.append(usage['cost_in_usd_ticks'])
    return {'responses':len(responses),'latency_ms':latency,'total_tokens':sum(tokens) if tokens_known else None,'cost_ticks':sum(ticks) if cost_known else None}

def execution_metrics(result):
    usage=provider_usage(result)
    elapsed=result.get('elapsed_ms')
    return {
        'model_calls':result.get('model_calls'),
        'provider_responses':usage['responses'],
        'provider_latency_ms':usage['latency_ms'],
        'application_ms':elapsed if isinstance(elapsed,(int,float)) else None,
        'total_tokens':usage['total_tokens'],
        'cost_ticks':usage['cost_ticks'],
        'correction_count':result.get('correction_count'),
        'run_id':result.get('run_id'),
        'source_id':result.get('source_id'),
        'provider_measurement':_measurement(result.get('model_calls') or 0, usage['responses'], usage['total_tokens'], usage['cost_ticks']),
    }

def _policy_text(result):
    policy=result.get('policy_outcome') or {}
    if not policy: return ''
    return f"{policy.get('decision') or 'unavailable'} / {policy.get('reason') or 'unavailable'}"

PROGRESS={'completed':'Completed','failed':'Failed','attempted':'Attempted','skipped':'Skipped','not_reached':'Not reached'}

def progress_label(value):
    return PROGRESS.get(value, value or 'Not reached')

def failure_explanation(info):
    """Say only what the sanitized diagnostic supports."""
    info=info or {}
    category=info.get('category') or 'unknown'
    status=info.get('status_code')
    status_text=f' HTTP {status}.' if isinstance(status,int) else ''
    role=f" Role: {info.get('role')}." if info.get('role') else ''
    attempt=f" Attempt: {info.get('attempt')}." if info.get('attempt') else ''
    request=f" Request: {info.get('request_id')}." if info.get('request_id') else ''
    if category=='unknown' and isinstance(status,int):
        base='The provider returned an HTTP status that this application does not classify. The cause is not known.'
    elif category=='unknown':
        base='The provider request failed. The HTTP status was not available, so the cause is not known.'
    else:
        base={
            'authentication':'The provider refused the credential. Check the local API key and account access.',
            'billing':'The provider reported an account or billing restriction.',
            'invalid_request':'The provider rejected the request as invalid.',
            'rate_limit':'The provider limited the request rate. Wait before a deliberate retry.',
            'provider_unavailable':'The provider did not complete the request. The status is treated as potentially transient.',
        }.get(category, 'The provider request failed. The HTTP status was not available, so the cause is not known.')
    text=base
    return text+status_text+role+attempt+request+' Offline mode was not substituted.'

def _measurement(calls, responses, tokens, cost):
    if responses and (responses<calls or tokens is None or cost is None): return 'partial'
    if responses: return 'complete'
    return 'unavailable'

def _disposition_text(result):
    status=result.get('status') or 'unavailable'
    reasons=', '.join(result.get('reason_codes') or []) or 'none'
    if status=='rejected': return f'Executed rejection ({status}). Reasons: {reasons}. This is a completed business decision.'
    return f'{status}. Reasons: {reasons}.'

def stages(result):
    events=_events(result)
    names={event.get('event') for event in events}
    def done(label, progress, detail):
        state={'completed':'executed','failed':'failed','attempted':'attempted'}.get(progress,'not executed')
        return {'stage':label,'state':state,'progress':progress,'progress_label':progress_label(progress),'detail':detail if progress in ('completed','failed','attempted') else ''}
    def role_progress(role, completed_event, match_role=False):
        started=[index for index,event in enumerate(events) if event.get('event')=='role_started' and event.get('role')==role]
        completed=any(event.get('event')==completed_event and (not match_role or event.get('role')==role) for event in events)
        if completed: return 'completed'
        if not started: return 'not_reached'
        start=started[-1]
        if any(event.get('event')=='model_failure' for event in events[start:]): return 'failed'
        return 'attempted'
    extraction_retry=any(event.get('event')=='correction_requested' and event.get('role')=='ingestion' for event in events)
    review_correction=any(event.get('event')=='correction_requested' and event.get('role')=='approval' for event in events) or (result.get('correction_count') or 0)>0
    payment=result.get('payment') or {}
    if 'disposition' not in names:
        payment_detail=''
        payment_done=False
    elif result.get('status')=='paid_mock':
        payment_detail='Simulated payment '+str(payment.get('payment_id') or '')
        payment_done=True
    elif result.get('status')=='duplicate':
        payment_detail='Existing receipt. No additional payment.'
        payment_done=True
    else:
        payment_detail='No payment.'
        payment_done=True
    approval=result.get('approval') or {}
    critique=result.get('critique') or {}
    extraction_progress=role_progress('extraction','role_completed',True)
    inventory_progress='completed' if 'tool_result_delivered' in names else ('attempted' if result.get('validation')=='partial' else ('failed' if 'tool_requested' in names and 'model_failure' in names and 'tool_result_delivered' not in names else ('not_reached' if 'tool_requested' not in names else 'attempted')))
    approval_decision=approval.get('decision') or next((event.get('decision') for event in reversed(events) if event.get('event')=='approval_recommendation'), '')
    approval_reason=approval.get('reason_code') or next((event.get('reason_code') for event in reversed(events) if event.get('event')=='approval_recommendation'), '')
    review_progress='completed' if review_correction else ('skipped' if 'critique_recommendation' in names else 'not_reached')
    policy_progress='completed' if 'policy_outcome' in names or isinstance(result.get('policy_outcome'), dict) else 'not_reached'
    disposition_progress='completed' if 'disposition' in names else 'not_reached'
    payment_progress='completed' if payment_done else 'not_reached'
    return [
        done('Document ingestion and evidence retrieval', 'completed' if 'retrieved' in names or 'retrieval_coverage' in names else 'not_reached', result.get('source_id') or ''),
        done('Extraction', extraction_progress, (result.get('extraction') or {}).get('coverage') or ''),
        done('Extraction retry', 'completed' if extraction_retry else ('skipped' if extraction_progress=='completed' else 'not_reached'), 'The first extraction call failed and one repeat was started.' if extraction_retry else ''),
        done('Inventory lookup', inventory_progress, ('Partial validation: '+(', '.join((result.get('partial_validation') or {}).get('findings') or []) or 'no inventory exception')) if result.get('validation')=='partial' else ', '.join(str(row.get('item')) for row in result.get('inventory') or [])),
        done('Approval decision', role_progress('approval','approval_recommendation'), f'{approval_decision} / {approval_reason}'.strip(' /')),
        done('Verification decision', role_progress('critique','critique_recommendation'), f"accepted={critique.get('accepted')}, disposition={critique.get('disposition') or 'not recorded'}" if critique else ''),
        done('Review correction', review_progress, f"{result.get('correction_count') or 0} review correction" if review_correction else ''),
        done('Application policy', policy_progress, _policy_text(result)),
        done('Financial disposition', disposition_progress, _disposition_text(result)),
        done('Simulated payment or nonpayment', payment_progress, payment_detail),
    ]

def role_view(result):
    approval=result.get('approval') if isinstance(result.get('approval'), dict) else None
    critique=result.get('critique') if isinstance(result.get('critique'), dict) else None
    def pick(payload, keys):
        return {key:payload.get(key) for key in keys} if payload else None
    return {
        'approval':pick(approval, ('decision','reason_code','evidence_ids','rule_refs','stock_claims','amount_claim','risks','unresolved')),
        'critique':pick(critique, ('accepted','disposition','issue_code','evidence_ids','rule_refs','discrepancies','unresolved')),
    }

def invoice_summary(result):
    invoice=result.get('invoice') or {}
    items=invoice.get('items') or []
    payment=result.get('payment') or {}
    amount=invoice.get('amount')
    return {
        'file':result.get('file'),
        'invoice_id':invoice.get('invoice_id'),
        'vendor':invoice.get('vendor'),
        'amount':amount,
        'amount_display':format_usd(amount),
        'due_date':invoice.get('due_date'),
        'items':[{'item':pair[0],'quantity':pair[1]} for pair in items if isinstance(pair,(list,tuple)) and len(pair)==2],
        'source_id':result.get('source_id'),
        'mode':result.get('mode'),
        'mode_label':mode_label(result.get('mode')),
        'status':result.get('status'),
        'status_label':status_label(result.get('status')),
        'reason_codes':list(result.get('reason_codes') or []),
        'reasons':[{'code':code,'explanation':explain(code)} for code in result.get('reason_codes') or []],
        'payment_status':payment.get('status'),
        'payment_id':payment.get('payment_id'),
        'validation':result.get('validation'),
        'policy':result.get('policy_outcome'),
        'error':result.get('error'),
    }

def _money(value):
    try: return Decimal(str(value))
    except Exception: return None

def batch_metrics(results):
    """Count this batch. Missing provider measurements stay unavailable instead of becoming zero."""
    counts={'processed':len(results),'paid_mock':0,'rejected':0,'held':0,'duplicate':0,'other':0}
    paid=Decimal('0')
    times=[]
    responses=0
    latency=0
    tokens=0
    ticks=0
    saw_provider=False
    tokens_known=True
    cost_known=True
    time_known=True
    for result in results:
        status=result.get('status')
        if status in counts: counts[status]+=1
        else: counts['other']+=1
        if status=='paid_mock':
            amount=_money((result.get('invoice') or {}).get('amount'))
            if amount is not None: paid+=amount
        elapsed=result.get('elapsed_ms')
        if isinstance(elapsed,(int,float)): times.append(elapsed)
        else: time_known=False
        usage=provider_usage(result)
        if usage['responses'] is None: continue
        saw_provider=True
        responses+=usage['responses']
        latency+=usage['latency_ms'] or 0
        if usage['total_tokens'] is None: tokens_known=False
        else: tokens+=usage['total_tokens']
        if usage['cost_ticks'] is None: cost_known=False
        else: ticks+=usage['cost_ticks']
    return {
        'processed':counts['processed'],
        'paid_mock':counts['paid_mock'],
        'rejected':counts['rejected'],
        'held':counts['held'],
        'duplicate':counts['duplicate'],
        'other':counts['other'],
        'simulated_payment_amount':format(paid,'f'),
        'average_application_ms':(sum(times)/len(times)) if time_known and times else None,
        'total_application_ms':sum(times) if time_known and times else None,
        'provider_responses':responses if saw_provider else None,
        'provider_latency_ms':latency if saw_provider else None,
        'total_tokens':tokens if saw_provider and tokens_known else None,
        'cost_ticks':ticks if saw_provider and cost_known else None,
        'api_cost_usd':(Decimal(ticks)/Decimal('10000000000')) if saw_provider and cost_known else None,
    }

def _csv_metric(value):
    return 'unavailable' if value is None else value

def display_metric(value, suffix=''):
    if value is None: return 'unavailable'
    if isinstance(value, Decimal): return f'{value:.6f}{suffix}'
    return f'{value}{suffix}'

def format_usd(value):
    """Display money. The workflow amount string is left unchanged for export."""
    amount=_money(value)
    if amount is None: return 'unavailable'
    return f'${amount.quantize(Decimal("0.01")):,.2f}'

def format_duration(value):
    """One primary unit, so a dashboard card does not clip a repeated value."""
    if not isinstance(value,(int,float)): return 'Unavailable'
    if value>=1000: return f'{value/1000:.2f} s'
    if value>=100: return f'{value:.0f} ms'
    return f'{value:.2f} ms'

def format_cost(ticks):
    if ticks is None: return 'Unavailable'
    return f'${(Decimal(ticks)/Decimal("10000000000")).quantize(Decimal("0.000001"))}'

def short_identifier(value):
    text='' if value is None else str(value)
    if not text: return 'unavailable'
    if len(text)<=20: return text
    return f'{text[:8]}…{text[-6:]}'

def evidence_coverage(rows):
    """Count the field instances the workflow recorded. The count is not fixed."""
    verified=sum(1 for row in rows if row.get('status')=='verified')
    unsupported=sum(1 for row in rows if row.get('status')=='unresolved')
    missing=sum(1 for row in rows if row.get('status')=='not recorded')
    return {'total':len(rows),'verified':verified,'unsupported':unsupported,'missing':missing}

def evidence_state(status):
    return {'verified':'verified','unresolved':'unsupported','not recorded':'missing'}.get(status, status or 'missing')

def inventory_note(row):
    """Describe the recorded inventory row. The workflow validation remains the status."""
    if row.get('validation')=='partial':
        finding=row.get('finding') or 'no inventory exception on this supported line'
        return f'Partial finding: {finding}. Required invoice fields remain unresolved, so this is not a completed invoice validation.'
    if row.get('available') is None: return 'The item is not in the inventory snapshot.'
    if row.get('available')==0: return 'The recorded stock is zero.'
    difference=row.get('difference')
    if isinstance(difference,int) and difference<0: return 'The requested quantity is above the recorded stock.'
    if row.get('validation')=='passed': return 'The requested quantity is within the recorded stock.'
    return 'The workflow validation status is '+str(row.get('validation') or 'not recorded')+'.'

def disposition_chart(metrics):
    if not metrics.get('processed'): return []
    return [
        {'disposition':'Simulated payment','count':metrics['paid_mock']},
        {'disposition':'Rejected','count':metrics['rejected']},
        {'disposition':'Held','count':metrics['held']},
        {'disposition':'Duplicate','count':metrics['duplicate']},
    ]

def _batch_measurement(results):
    labels={execution_metrics(result)['provider_measurement'] for result in results}
    if not results: return 'unavailable'
    if 'partial' in labels or ({'complete','unavailable'}<=labels): return 'partial'
    if labels=={'complete'}: return 'complete'
    return 'unavailable'

def batch_summary(results, ledger):
    """Dashboard and batch export share this aggregate. Ledger totals are separate."""
    metrics=batch_metrics(results)
    modes={}
    for result in results:
        label=result.get('mode') or 'unavailable'
        modes[label]=modes.get(label,0)+1
    cost=metrics['api_cost_usd']
    return {
        'batch':{
            'processed':metrics['processed'],
            'paid_mock':metrics['paid_mock'],
            'rejected':metrics['rejected'],
            'held':metrics['held'],
            'duplicate':metrics['duplicate'],
            'new_simulated_payment_count':metrics['paid_mock'],
            'new_simulated_payment_amount':metrics['simulated_payment_amount'],
            'average_application_ms':metrics['average_application_ms'],
            'total_application_ms':metrics['total_application_ms'],
            'provider_responses':metrics['provider_responses'],
            'provider_latency_ms':metrics['provider_latency_ms'],
            'total_tokens':metrics['total_tokens'],
            'cost_ticks':metrics['cost_ticks'],
            'api_cost_usd':None if cost is None else format(cost,'f'),
            'provider_measurement':_batch_measurement(results),
            'modes':modes,
        },
        'ledger':{
            'available':bool(ledger.get('available')),
            'payment_count':ledger.get('count'),
            'payment_amount':ledger.get('amount'),
            'label':'persistent ledger, separate from this batch',
        },
    }

def payment_presentation(result, ledger):
    """The ledger confirms a receipt. Identity payment_status is only a pre-payment snapshot."""
    summary=invoice_summary(result)
    payments=ledger.get('payments') or [] if ledger.get('available') else []
    receipt=summary['payment_id']
    confirmed=bool(receipt) and any(row.get('payment_id')==receipt for row in payments)
    if summary['status']=='paid_mock':
        newly_paid=summary['amount']
    elif summary['status']=='duplicate':
        newly_paid='0.00'
    else:
        newly_paid=None
    return {
        'status':summary['status'],
        'status_label':summary['status_label'],
        'invoice_amount':summary['amount'],
        'invoice_amount_display':summary['amount_display'],
        'newly_paid_amount':newly_paid,
        'newly_paid_display':format_usd(newly_paid) if newly_paid is not None else 'No payment',
        'payment_status':summary['payment_status'] or 'unavailable',
        'payment_id':receipt or 'unavailable',
        'ledger_confirms_receipt':confirmed,
        'notice':'No real funds were transferred.',
        'identity_snapshot':result.get('identity') if isinstance(result.get('identity'), dict) else None,
        'identity_note':'This identity record was captured before payment. Its payment status is a historical snapshot. The ledger is the payment record.',
    }

def ledger_payments(runtime_dir):
    database=Path(runtime_dir)/'inventory.db'
    if not database.exists(): return {'available':False,'count':None,'amount':None,'payments':[]}
    with sqlite3.connect(database) as db:
        rows=db.execute('SELECT invoice_id, amount, payment_id FROM payments ORDER BY created').fetchall()
    amount=sum((Decimal(row[1]) for row in rows), Decimal('0'))
    return {'available':True,'count':len(rows),'amount':format(amount,'f'),'payments':[{'invoice_id':row[0],'amount':row[1],'payment_id':row[2]} for row in rows]}

def export_record(result):
    return {
        'summary':invoice_summary(result),
        'evidence':evidence_rows(result),
        'inventory':inventory_rows(result),
        'roles':role_view(result),
        'stages':stages(result),
        'metrics':execution_metrics(result),
        'provider_failure':result.get('provider_failure'),
        'partial_validation':result.get('partial_validation'),
        'failure_explanation':failure_explanation(result.get('provider_failure')) if result.get('provider_failure') or 'model_failure' in (result.get('reason_codes') or []) else None,
    }

def export_json(results):
    return json.dumps([export_record(result) for result in results], indent=2, default=str)

def _summary_cell(value):
    return 'unavailable' if value is None else value

def export_batch_json(results, ledger):
    return json.dumps(batch_summary(results, ledger), indent=2, default=str)

def export_batch_csv(results, ledger):
    summary=batch_summary(results, ledger)
    batch=summary['batch']
    book=summary['ledger']
    buffer=io.StringIO()
    fields=['processed','new_simulated_payment_count','new_simulated_payment_amount','rejected','held','duplicate','average_application_ms','total_application_ms','provider_responses','provider_latency_ms','total_tokens','cost_ticks','api_cost_usd','provider_measurement','modes','ledger_payment_count','ledger_payment_amount','ledger_label']
    writer=csv.DictWriter(buffer, fieldnames=fields)
    writer.writeheader()
    writer.writerow({
        'processed':batch['processed'],
        'new_simulated_payment_count':batch['new_simulated_payment_count'],
        'new_simulated_payment_amount':batch['new_simulated_payment_amount'],
        'rejected':batch['rejected'],
        'held':batch['held'],
        'duplicate':batch['duplicate'],
        'average_application_ms':_summary_cell(batch['average_application_ms']),
        'total_application_ms':_summary_cell(batch['total_application_ms']),
        'provider_responses':_summary_cell(batch['provider_responses']),
        'provider_latency_ms':_summary_cell(batch['provider_latency_ms']),
        'total_tokens':_summary_cell(batch['total_tokens']),
        'cost_ticks':_summary_cell(batch['cost_ticks']),
        'api_cost_usd':_summary_cell(batch['api_cost_usd']),
        'provider_measurement':batch['provider_measurement'],
        'modes':json.dumps(batch['modes'], sort_keys=True),
        'ledger_payment_count':_summary_cell(book['payment_count']),
        'ledger_payment_amount':_summary_cell(book['payment_amount']),
        'ledger_label':book['label'],
    })
    return buffer.getvalue()

def export_csv(results):
    buffer=io.StringIO()
    fields=['file','invoice_id','vendor','amount','due_date','items','source_id','mode','status','reason_codes','payment_status','payment_id','validation','model_calls','provider_responses','provider_latency_ms','application_ms','total_tokens','cost_ticks','correction_count','run_id','provider_measurement','failure_category','http_status']
    writer=csv.DictWriter(buffer, fieldnames=fields)
    writer.writeheader()
    for result in results:
        summary=invoice_summary(result)
        metrics=execution_metrics(result)
        writer.writerow({
            'file':summary['file'],'invoice_id':summary['invoice_id'],'vendor':summary['vendor'],'amount':summary['amount'],'due_date':summary['due_date'],
            'items':'; '.join(f"{item['item']} x {item['quantity']}" for item in summary['items']),'source_id':summary['source_id'],'mode':summary['mode'],'status':summary['status'],
            'reason_codes':'; '.join(summary['reason_codes']),'payment_status':summary['payment_status'] or '','payment_id':summary['payment_id'] or '','validation':summary['validation'] or '',
            'model_calls':_csv_metric(metrics['model_calls']),
            'provider_responses':_csv_metric(metrics['provider_responses']),
            'provider_latency_ms':_csv_metric(metrics['provider_latency_ms']),
            'application_ms':_csv_metric(metrics['application_ms']),
            'total_tokens':_csv_metric(metrics['total_tokens']),
            'cost_ticks':_csv_metric(metrics['cost_ticks']),
            'correction_count':_csv_metric(metrics['correction_count']),
            'run_id':metrics['run_id'] or '',
            'provider_measurement':metrics['provider_measurement'],
            'failure_category':(result.get('provider_failure') or {}).get('category') or '',
            'http_status':(result.get('provider_failure') or {}).get('status_code',''),
        })
    return buffer.getvalue()
