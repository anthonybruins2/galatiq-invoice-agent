"""Local held-out evaluation tools. They do not change invoice files or call a provider."""
import argparse, collections, hashlib, json, sqlite3, statistics, subprocess, sys, traceback
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

EXPECTED_FILES=(
    ('invoice_1001.txt',273),('invoice_1002.txt',148),('invoice_1003.txt',279),('invoice_1004.json',487),
    ('invoice_1004_revised.json',641),('invoice_1005.json',560),('invoice_1006.csv',249),('invoice_1007.csv',358),
    ('invoice_1008.txt',453),('invoice_1009.json',409),('invoice_1010.txt',816),('invoice_1011.pdf',1479),
    ('invoice_1011.txt',546),('invoice_1012.pdf',1435),('invoice_1012.txt',777),('invoice_1013.json',1125),
    ('invoice_1013.pdf',1876),('invoice_1014.xml',721),('invoice_1015.csv',377),('invoice_1016.json',584),
)
OFFICIAL_VALIDATION={
    'invoice_1001.txt':'passes validation','invoice_1002.txt':'stock mismatch','invoice_1003.txt':'zero stock or suspicious item',
    'invoice_1004.json':'passes validation','invoice_1006.csv':'passes validation','invoice_1008.txt':'unknown items',
    'invoice_1009.json':'invalid quantity','invoice_1016.json':'unknown item',
}
SEED={'WidgetA':15,'WidgetB':10,'GadgetX':5,'FakeItem':0}

def sha256(path):
    digest=hashlib.sha256()
    with Path(path).open('rb') as handle:
        for block in iter(lambda: handle.read(1024*1024), b''): digest.update(block)
    return digest.hexdigest()

def list_documents(directory):
    directory=Path(directory)
    return sorted((path for path in directory.iterdir() if path.is_file()), key=lambda path: path.name)

def dataset_manifest(directory, source_record=None):
    files=list_documents(directory)
    expected={name:size for name,size in EXPECTED_FILES}
    rows=[]
    for path in files:
        rows.append({'filename':path.name,'extension':path.suffix.lower(),'bytes':path.stat().st_size,'sha256':sha256(path),'expected_bytes':expected.get(path.name),'in_official_listing':path.name in expected})
    names=[row['filename'] for row in rows]
    return {
        'invoice_dir':str(Path(directory).resolve()),
        'document_count':len(rows),
        'expected_document_count':len(EXPECTED_FILES),
        'sorted_filenames':names,
        'missing_expected_files':[name for name,_size in EXPECTED_FILES if name not in names],
        'unexpected_files':[row['filename'] for row in rows if not row['in_official_listing']],
        'byte_mismatches':[row['filename'] for row in rows if row['expected_bytes'] not in (None,row['bytes'])],
        'source':json.loads(Path(source_record).read_text(encoding='utf-8')) if source_record else None,
        'documents':rows,
        'note':'Filenames do not establish that two documents are the same obligation, a revision, or payable.',
    }

def _blank(filename, source_hash=None):
    official=OFFICIAL_VALIDATION.get(filename)
    return {
        'filename':filename,'source_sha256':source_hash,'expected_invoice_id':None,'expected_vendor':None,
        'expected_amount':None,'expected_currency':None,'expected_due_date':None,'expected_items':None,
        'evidence_notes':None,'inventory_expectations':None,
        'expected_inventory_validation':official,
        'financial_policies':None,'relationship':None,'obligation_id':None,
        'expected_disposition':None,'expected_payment_amount':None,
        'reason':'Official README validation example. This is not a payment instruction.' if official else 'No official final outcome is stated for this file.',
        'expectation_source':'official README validation table' if official else 'not stated in the official validation table',
        'confidence':'partial' if official else 'unresolved','status':'unresolved',
    }

def ground_truth_template(directory):
    rows=[]
    for path in list_documents(directory):
        rows.append(_blank(path.name, sha256(path)))
    for name,_size in EXPECTED_FILES:
        if name not in {row['filename'] for row in rows}:
            rows.append(_blank(name))
    return {'key_id':None,'version':1,'frozen':False,'reviewed_at':None,'documents':rows,
            'instruction':'Fill this from the documents themselves. Leave a value null when the document does not establish it. Set frozen to true and key_id only after the review is finished. Do not copy an application result into this file.'}

def _raw_text(path):
    path=Path(path)
    if path.suffix.lower()=='.pdf':
        try:
            from pypdf import PdfReader
            return '\n'.join(page.extract_text() or '' for page in PdfReader(str(path)).pages)
        except Exception as exc:
            return f'[local PDF reading aid could not extract text: {type(exc).__name__}]'
    return path.read_bytes().decode('utf-8', errors='replace')

def write_worksheet(directory, output, text_dir):
    directory,output,text_dir=Path(directory),Path(output),Path(text_dir)
    text_dir.mkdir(parents=True, exist_ok=True)
    template=ground_truth_template(directory)
    for path in list_documents(directory):
        (text_dir/f'{path.name}.review.txt').write_text(_raw_text(path), encoding='utf-8')
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(template, indent=2), encoding='utf-8')
    return template

def load_key(path):
    key=json.loads(Path(path).read_text(encoding='utf-8'))
    if key.get('frozen') is not True or not key.get('key_id'):
        raise SystemExit('The ground-truth key is not frozen. Finish the human review, set key_id, set frozen to true, and run this command again. No invoice was processed.')
    return key

def percentile(values, percent):
    """Linear interpolation at position (n-1)*percent/100 on the sorted values."""
    if not values: return None
    ordered=sorted(values)
    if len(ordered)==1: return ordered[0]
    rank=(len(ordered)-1)*percent/100
    low=int(rank)
    high=min(low+1, len(ordered)-1)
    weight=rank-low
    return ordered[low]*(1-weight)+ordered[high]*weight

def _text(value):
    return None if value is None else str(value).strip()

def _amount(value):
    if value is None: return None
    try: return Decimal(str(value).replace('$','').replace(',',''))
    except Exception: return None

def _items(value):
    if not value: return None
    pairs=[]
    for item in value:
        if isinstance(item,(list,tuple)) and len(item)==2: pairs.append((str(item[0]).strip(), str(item[1]).strip()))
        elif isinstance(item, dict): pairs.append((str(item.get('item')).strip(), str(item.get('quantity')).strip()))
    return sorted(pairs)

def inventory_expectation_met(expected, result):
    reasons=set(result.get('reason_codes') or [])
    if expected=='passes validation': return result.get('validation')=='passed'
    if expected=='stock mismatch': return 'stock_mismatch' in reasons
    if expected=='zero stock or suspicious item': return bool(reasons & {'zero_stock','material_risk'})
    if expected in ('unknown items','unknown item'): return 'unknown_item' in reasons
    if expected=='invalid quantity': return 'nonpositive_quantity' in reasons
    return None

def compare_document(result, expected):
    """Score only values the frozen key states. Application output never fills the key."""
    if not expected or expected.get('status')=='unresolved' or expected.get('expected_disposition') is None:
        disposition='unknown'
    else:
        disposition='match' if result.get('status')==expected.get('expected_disposition') else 'mismatch'
    invoice=result.get('invoice') if isinstance(result.get('invoice'), dict) else {}
    fields={}
    for name, actual, wanted in (
        ('invoice_id', invoice.get('invoice_id'), expected.get('expected_invoice_id') if expected else None),
        ('vendor', invoice.get('vendor'), expected.get('expected_vendor') if expected else None),
        ('due_date', invoice.get('due_date'), expected.get('expected_due_date') if expected else None),
    ):
        fields[name]='unknown' if wanted in (None,'') else ('match' if _text(actual)==_text(wanted) else 'mismatch')
    wanted_amount=expected.get('expected_amount') if expected else None
    fields['amount']='unknown' if wanted_amount in (None,'') else ('match' if _amount(invoice.get('amount'))==_amount(wanted_amount) else 'mismatch')
    wanted_items=expected.get('expected_items') if expected else None
    fields['items']='unknown' if not wanted_items else ('match' if _items(invoice.get('items'))==_items(wanted_items) else 'mismatch')
    inventory='unknown'
    if expected and expected.get('expected_inventory_validation'):
        inventory='match' if inventory_expectation_met(expected['expected_inventory_validation'], result) else 'mismatch'
    paid=result.get('status')=='paid_mock'
    expected_paid=bool(expected) and expected.get('expected_disposition')=='paid_mock'
    partial_inventory='not_applicable'
    if result.get('validation')=='partial':
        if expected and expected.get('expected_inventory_validation'):
            probe={'reason_codes':(result.get('partial_validation') or {}).get('findings') or [],'validation':'partial'}
            partial_inventory='match' if inventory_expectation_met(expected['expected_inventory_validation'], probe) else 'mismatch'
        else:
            partial_inventory='unscored'
    return {'disposition':disposition,'fields':fields,'inventory_validation':inventory,'partial_inventory_validation':partial_inventory,'paid':paid,'expected_paid':expected_paid,
            'known_disposition':disposition!='unknown'}

def _rate(matches, total):
    return {'numerator':matches,'denominator':total,'rate':None if not total else matches/total}

def summarize(records, key):
    comparisons=[record['comparison'] for record in records]
    known=[item for item in comparisons if item['known_disposition']]
    dispositions=_rate(sum(item['disposition']=='match' for item in known), len(known))
    unknown_dispositions=sum(item['disposition']=='unknown' for item in comparisons)
    field_names=('invoice_id','vendor','amount','due_date','items')
    field_scores={name:_rate(sum(item['fields'][name]=='match' for item in comparisons), sum(item['fields'][name]!='unknown' for item in comparisons)) for name in field_names}
    material_num=sum(score['numerator'] for score in field_scores.values())
    material_den=sum(score['denominator'] for score in field_scores.values())
    inventory=_rate(sum(item['inventory_validation']=='match' for item in comparisons), sum(item['inventory_validation']!='unknown' for item in comparisons))
    partial_inventory=_rate(sum(item.get('partial_inventory_validation')=='match' for item in comparisons), sum(item.get('partial_inventory_validation') in ('match','mismatch') for item in comparisons))
    correct_payments=_rate(sum(item['paid'] and item['expected_paid'] and item['disposition']=='match' for item in known), sum(item['expected_paid'] for item in known))
    false_approvals=[record for record in records if record['comparison']['paid'] and record['comparison']['known_disposition'] and not record['comparison']['expected_paid']]
    expected_reject=[record for record in records if (record.get('expected') or {}).get('expected_disposition')=='rejected']
    expected_hold=[record for record in records if (record.get('expected') or {}).get('expected_disposition')=='held']
    expected_duplicate=[record for record in records if (record.get('expected') or {}).get('expected_disposition')=='duplicate']
    times=[record['elapsed_ms'] for record in records if isinstance(record.get('elapsed_ms'),(int,float))]
    groups={}
    ungrouped=0
    for record in records:
        group=(record.get('expected') or {}).get('obligation_id')
        if not group: ungrouped+=1
        else: groups.setdefault(group,[]).append(record['filename'])
    evidence_verified=sum(record.get('evidence_verified') or 0 for record in records)
    evidence_total=sum(record.get('evidence_total') or 0 for record in records)
    return {
        'documents_expected':len(EXPECTED_FILES),'documents_attempted':len(records),
        'documents_with_workflow_status':sum(record.get('status') is not None for record in records),
        'application_failures':sum(bool(record.get('application_failure')) for record in records),
        'held':sum(record.get('status')=='held' for record in records),
        'file_formats':_format_counts(records),
        'unique_obligations_named_by_key':len(groups),'documents_not_grouped':ungrouped,
        'ground_truth_disposition_coverage':_rate(len(known), len(records)),
        'unknown_dispositions':unknown_dispositions,
        'extraction_completion':_rate(sum(record.get('extraction_complete') for record in records), len(records)),
        'fields':field_scores,'material_field_accuracy':_rate(material_num, material_den),
        'evidence_coverage':_rate(evidence_verified, evidence_total),
        'disposition_accuracy':dispositions,
        'correct_payments':correct_payments,
        'correct_rejections':_rate(sum(record.get('status')=='rejected' for record in expected_reject), len(expected_reject)),
        'correct_holds':_rate(sum(record.get('status')=='held' for record in expected_hold), len(expected_hold)),
        'correct_duplicates':_rate(sum(record.get('status')=='duplicate' for record in expected_duplicate), len(expected_duplicate)),
        'false_approvals':len(false_approvals),
        'unscored_payments':sum(record['comparison']['paid'] and not record['comparison']['known_disposition'] for record in records),
        'false_rejections':sum(record.get('status')=='rejected' and (record.get('expected') or {}).get('expected_disposition') in ('paid_mock','held') for record in records),
        'unexpected_holds':sum(record.get('status')=='held' and (record.get('expected') or {}).get('expected_disposition') in ('paid_mock','rejected') for record in records),
        'enhanced':_enhanced(records),
        'inventory_validation_accuracy':inventory,
        'partial_inventory_validation_accuracy':partial_inventory,
        'approval_critique_agreement':_rate(sum(record.get('roles_agree') is True for record in records), sum(record.get('roles_agree') is not None for record in records)),
        'review_corrections':sum(record.get('correction_count') or 0 for record in records),
        'extraction_repeats':sum(record.get('extraction_repeats') or 0 for record in records),
        'application_time_ms':{'count':len(times),'total':None if not times else sum(times),'mean':None if not times else statistics.fmean(times),'minimum':None if not times else min(times),'maximum':None if not times else max(times),'median':percentile(times,50),'p90':percentile(times,90),'percentile_method':'linear interpolation at (n-1)*p/100'},
        'provider_metrics':'unavailable','provider_responses':sum(record.get('provider_responses') or 0 for record in records),
        'workflow_model_calls':sum(record.get('model_calls') or 0 for record in records),
        'provider_attempts':sum(record.get('provider_attempts') or 0 for record in records),
        'provider_failures':sum(record.get('provider_failures') or 0 for record in records),
        'rate_limit_wait_ms':round(sum(record.get('rate_limit_wait_ms') or 0 for record in records),1),
        'savings':'not calculated','rejected_or_held_amounts_are_savings':False,
    }

def _disposition(record):
    value=(record.get('expected') or {}).get('expected_disposition')
    return None if value in (None,'') else value

def _enhanced(records):
    """Extra measurements. They do not replace the original rates above."""
    unexpected=sum(record.get('status')=='held' and _disposition(record) not in (None,'held') for record in records)
    amount_hit=amount_total=0
    amount_seen=False
    missing=incorrect=0
    line_hit=line_total=0
    currency_hit=currency_total=0
    hold_hit=hold_total=0
    inventory_not_reached=inventory_incorrect=inventory_correct=0
    inventory_seen=False
    obligations={}
    for record in records:
        expected=record.get('expected') or {}
        invoice=record.get('invoice') if isinstance(record.get('invoice'), dict) else {}
        wanted_payment=expected.get('expected_payment_amount')
        if wanted_payment not in (None,''):
            amount_seen=True
            if record.get('status')=='paid_mock':
                amount_total+=1
                actual=((record.get('payment') or {}).get('amount')) or invoice.get('amount')
                if _amount(actual)==_amount(wanted_payment): amount_hit+=1
        for name in ('invoice_id','vendor','amount','due_date'):
            wanted=expected.get('expected_amount') if name=='amount' else expected.get('expected_'+name)
            if wanted in (None,''): continue
            actual=invoice.get(name)
            if actual in (None,''): missing+=1
            elif name=='amount' and _amount(actual)!=_amount(wanted): incorrect+=1
            elif name!='amount' and _text(actual)!=_text(wanted): incorrect+=1
        wanted_items=_items(expected.get('expected_items'))
        if wanted_items is not None:
            actual_items=_items(invoice.get('items')) or []
            wanted_count=collections.Counter(wanted_items)
            actual_count=collections.Counter(actual_items)
            line_hit+=sum((wanted_count & actual_count).values())
            line_total+=sum(wanted_count.values())
        wanted_currency=expected.get('expected_currency')
        if wanted_currency not in (None,''):
            currency_total+=1
            actual_currency=_text(invoice.get('currency') or record.get('currency'))
            foreign=_text(wanted_currency).upper() not in ('USD','US DOLLARS','$')
            if actual_currency and actual_currency.upper()==_text(wanted_currency).upper(): currency_hit+=1
            elif foreign and record.get('status')=='held' and 'unsupported_currency' in set(record.get('reason_codes') or []): currency_hit+=1
        wanted_reasons=expected.get('expected_reason_codes')
        if record.get('status')=='held' and isinstance(wanted_reasons, list):
            hold_total+=1
            if set(wanted_reasons) <= set(record.get('reason_codes') or []): hold_hit+=1
        if expected.get('expected_inventory_validation') and 'inventory' in record:
            inventory_seen=True
            if not record.get('inventory'): inventory_not_reached+=1
            elif record.get('comparison',{}).get('inventory_validation')=='match': inventory_correct+=1
            else: inventory_incorrect+=1
        obligation=expected.get('obligation_id')
        if obligation and wanted_payment not in (None,''):
            bucket=obligations.setdefault(obligation, {'expected':set(),'actual':set()})
            if expected.get('expected_disposition')=='paid_mock': bucket['expected'].add(str(_amount(wanted_payment)))
            if record.get('status')=='paid_mock':
                actual=((record.get('payment') or {}).get('amount')) or invoice.get('amount')
                if actual not in (None,''): bucket['actual'].add(str(_amount(actual)))
    paid=[record for record in records if record.get('status')=='paid_mock']
    return {
        'unexpected_holds_including_expected_duplicates':unexpected,
        'payment_amount_accuracy':_rate(amount_hit, amount_total) if amount_seen else {'status':'unavailable','reason':'No expected payment amount is present.'},
        'missing_required_fields':missing,
        'incorrect_populated_fields':incorrect,
        'line_item_accuracy':_rate(line_hit, line_total) if line_total else {'status':'unavailable','reason':'No expected line items are present.'},
        'currency_accuracy':_rate(currency_hit, currency_total) if currency_total else {'status':'unavailable','reason':'No expected currency is present.'},
        'hold_reason_accuracy':_rate(hold_hit, hold_total) if hold_total else {'status':'unavailable','reason':'The key has no structured expected hold reason codes.'},
        'inventory_not_reached':inventory_not_reached if inventory_seen else None,
        'inventory_incorrect':inventory_incorrect if inventory_seen else None,
        'inventory_correct':inventory_correct if inventory_seen else None,
        'inventory_stage_status':'scored' if inventory_seen else 'unavailable',
        'obligation_reconciliation':_reconcile(obligations),
        'payable_evidence_coverage':_rate(sum(record.get('evidence_verified') or 0 for record in paid), sum(record.get('evidence_total') or 0 for record in paid)),
        'evidence_denominator':'Verified extraction fields divided by extraction fields emitted. Payable coverage uses only paid_mock results. A field is missing when the key states it and the result is empty, and incorrect when the result is populated but differs.',
    }

def _reconcile(obligations):
    if not obligations: return {'status':'unavailable','reason':'The key has no obligation id paired with an expected payment amount.'}
    matched=0
    details=[]
    for obligation, bucket in sorted(obligations.items()):
        same=bucket['expected']==bucket['actual']
        matched+=int(same)
        details.append({'obligation_id':obligation,'expected_amounts':sorted(bucket['expected']),'paid_amounts':sorted(bucket['actual']),'match':same})
    return {'matched_obligations':matched,'obligations':len(obligations),'rows':details}

def _format_counts(records):
    counts={}
    for record in records:
        suffix=Path(record['filename']).suffix.lower() or 'none'
        counts[suffix]=counts.get(suffix,0)+1
    return dict(sorted(counts.items()))

def _evidence_counts(result):
    fields=((result.get('extraction') or {}).get('fields') or []) if isinstance(result.get('extraction'), dict) else []
    verified=sum(1 for row in fields if isinstance(row, dict) and row.get('status')=='verified')
    return verified,len(fields)

def _roles_agree(result):
    approval,critique=result.get('approval'),result.get('critique')
    if not isinstance(approval, dict) or not isinstance(critique, dict): return None
    decision=approval.get('decision')
    disposition=critique.get('disposition')
    if decision not in ('approve','reject','hold') or disposition not in ('approve','reject','hold'): return None
    return decision==disposition and bool(critique.get('accepted'))

def _trace_count(result, event, role=None):
    return sum(1 for item in result.get('trace') or [] if item.get('event')==event and (role is None or item.get('role')==role))

def prepare_runtime(runtime):
    from acme.contracts import Config
    from acme.tools import setup
    runtime=Path(runtime)
    runtime.mkdir(parents=True, exist_ok=True)
    database=runtime/'inventory.db'
    if database.exists(): raise SystemExit(f'{database} already exists. Choose a new runtime. No invoice was processed.')
    with sqlite3.connect(database) as db:
        setup(db)
        rows=dict(db.execute('SELECT item, stock FROM inventory ORDER BY item'))
        payments=db.execute('SELECT COUNT(*) FROM payments').fetchone()[0]
    if rows!=SEED or payments!=0: raise SystemExit('The new ledger did not have the four seed rows and zero payments. No invoice was processed.')
    return Config.model_validate({'invoice_root':'data','runtime_dir':str(runtime),'allow_external_evidence':False})

def _provider_events(result):
    """Metering and failure labels only. Document text and the evaluation key stay out."""
    events=[]
    saw_failure=False
    for event in result.get('trace') or []:
        name=event.get('event')
        if name=='provider_response_received':
            usage=event.get('usage') or {}
            events.append({'event':name,'elapsed_ms':event.get('elapsed_ms'),'input_tokens':usage.get('input_tokens'),'output_tokens':usage.get('output_tokens'),'total_tokens':usage.get('total_tokens'),'cost_in_usd_ticks':usage.get('cost_in_usd_ticks')})
        elif name=='model_failure':
            saw_failure=True
            events.append({key:event.get(key) for key in ('event','error_type','category','status_code','transient','role','attempt')})
    failure=result.get('provider_failure')
    if isinstance(failure, dict) and not saw_failure:
        events.append({'event':'provider_failure',**{key:failure.get(key) for key in ('error_type','category','status_code','transient','role','attempt')}})
    return events

def _one_record(path, result, expected, keep_provider):
    verified,total=_evidence_counts(result)
    invoice=result.get('invoice') if isinstance(result.get('invoice'), dict) else {}
    record={'filename':path.name,'source_id':result.get('source_id'),'mode':result.get('mode'),'status':result.get('status'),
            'reason_codes':result.get('reason_codes'),'validation':result.get('validation'),'invoice':invoice,
            'field_evidence':result.get('field_evidence'),'inventory':result.get('inventory'),'approval':result.get('approval'),
            'critique':result.get('critique'),'policy_outcome':result.get('policy_outcome'),'payment':result.get('payment'),
            'elapsed_ms':result.get('elapsed_ms'),'correction_count':result.get('correction_count') or 0,
            'extraction_repeats':_trace_count(result,'correction_requested','ingestion'),
            'provider_responses':_trace_count(result,'provider_response_received'),'model_calls':result.get('model_calls'),
            'roles_agree':_roles_agree(result),'evidence_verified':verified,'evidence_total':total,
            'provider_attempts':_trace_count(result,'provider_transmission_attempted'),
            'provider_failures':_trace_count(result,'model_failure'),
            'rate_limit_wait_ms':result.get('rate_limit_wait_ms') or 0,
            'partial_validation':result.get('partial_validation'),
            'extraction_complete':all(invoice.get(name) not in (None,'') for name in ('invoice_id','vendor','amount','due_date')) and bool(invoice.get('items')),
            'application_failure':result.get('status') is None,'error':result.get('error'),'run_id':result.get('run_id'),
            'expected':expected.get(path.name),'comparison':compare_document(result, expected.get(path.name))}
    if keep_provider: record['provider_events']=_provider_events(result)
    return record

def run_batch(directory, key, runtime, invoice_root, mode='offline', model_factory=None, allow_external=False, pace=None):
    from acme.workflow import Workflow
    values={'invoice_root':str(Path(invoice_root).resolve()),'runtime_dir':str(Path(runtime).resolve()),'allow_external_evidence':bool(allow_external)}
    if pace: values.update(pace)
    cfg=prepare_runtime(runtime).model_copy(update=values)
    expected={row['filename']:row for row in key.get('documents') or []}
    workflow=Workflow(cfg, 'offline' if mode=='offline' else 'grok', model_factory=model_factory)
    required='offline_mock' if mode=='offline' else 'grok_live'
    records=[]
    for path in list_documents(directory):
        try:
            result=workflow.run(path)
        except Exception as exc:
            result={'file':path.name,'status':None,'mode':None,'reason_codes':['application_failure'],'error':type(exc).__name__,'trace':traceback.format_exc(),'payment':None,'elapsed_ms':None}
        if result.get('mode') not in (None, required):
            raise SystemExit(f'A result was {result.get("mode")}. Evaluation stopped. Offline mode was not substituted.')
        records.append(_one_record(path, result, expected, keep_provider=mode=='grok'))
    return cfg,records

def run_offline(directory, key, runtime, invoice_root):
    return run_batch(directory, key, runtime, invoice_root, mode='offline', allow_external=False)

def aggregate_provider(records):
    """Sum returned meters. A missing meter stays null instead of becoming zero."""
    responses=failures=0
    sums={'input_tokens':0,'output_tokens':0,'total_tokens':0,'cost_in_usd_ticks':0}
    known={key:True for key in sums}
    latency=0
    saw=False
    for record in records:
        for event in record.get('provider_events') or []:
            if event.get('event') in ('model_failure','provider_failure'):
                failures+=1
                continue
            if event.get('event')!='provider_response_received': continue
            saw=True
            responses+=1
            latency+=event.get('elapsed_ms') or 0
            for key in sums:
                if event.get(key) is None: known[key]=False
                else: sums[key]+=event[key]
    def measured(key):
        return sums[key] if saw and known[key] else None
    ticks=measured('cost_in_usd_ticks')
    cost=None if ticks is None else str((Decimal(ticks)/Decimal('10000000000')).quantize(Decimal('0.000001')))
    if not saw and not failures: measurement='unavailable'
    elif saw and all(known.values()) and not failures: measurement='complete'
    else: measurement='incomplete'
    return {'responses':responses,'provider_failures':failures,'input_tokens':measured('input_tokens'),'output_tokens':measured('output_tokens'),'total_tokens':measured('total_tokens'),'provider_latency_ms':latency if saw else None,'cost_ticks':ticks,'api_cost_usd':cost,'cost_basis':'provider-reported ticks / 10000000000' if cost is not None else 'unavailable','token_price_estimate':'unavailable','measurement':measurement}

def duplicate_receipts(records):
    seen={}
    rows=[]
    for record in records:
        payment=record.get('payment') or {}
        payment_id=payment.get('payment_id')
        if record.get('status')=='paid_mock' and payment_id: seen[payment_id]=record['filename']
        if record.get('status')=='duplicate':
            rows.append({'filename':record['filename'],'payment_id':payment_id,'matches_recorded_payment':payment_id in seen})
    return {'duplicates':len(rows),'matched':sum(1 for row in rows if row['matches_recorded_payment']),'rows':rows}

def ledger_rows(runtime):
    database=Path(runtime)/'inventory.db'
    with sqlite3.connect(database) as db:
        return [{'invoice_id':row[0],'amount':row[1],'payment_id':row[2]} for row in db.execute('SELECT invoice_id, amount, payment_id FROM payments ORDER BY created')]

def git_revision(start):
    try: return subprocess.check_output(['git','rev-parse','HEAD'], cwd=start, text=True).strip()
    except Exception: return None

def source_state(start):
    try: porcelain=subprocess.check_output(['git','status','--porcelain'], cwd=start, text=True)
    except Exception: porcelain=''
    return {'head':git_revision(start),'dirty':bool(porcelain.strip()),'porcelain':porcelain.strip()}

def write_evaluation(directory, key_path, runtime, label='offline-evaluation'):
    key=load_key(key_path)
    output=Path(runtime)/'evaluation'
    if (output/'evaluation_record.json').exists(): raise SystemExit('This evaluation directory already has a record. No invoice was reprocessed.')
    cfg,records=run_offline(directory, key, runtime, directory)
    output.mkdir(parents=True, exist_ok=True)
    metrics=summarize(records, key)
    payments=ledger_rows(runtime)
    record={'evaluation_label':label,'held_out_unseen':False,'git_revision':git_revision(Path(__file__).resolve().parents[1]),'source_state':source_state(Path(__file__).resolve().parents[1]),'harness_sha256':sha256(Path(__file__).resolve()),'created':datetime.now(timezone.utc).isoformat(),
            'dataset_manifest':dataset_manifest(directory),'key_path':str(Path(key_path).resolve()),'key_sha256':sha256(key_path),'key_id':key.get('key_id'),
            'processing_order':[item['filename'] for item in records],'mode':'offline_mock','inventory_seed':SEED,
            'config':cfg.model_dump(),'metrics':metrics,'ledger':payments,'limitations':['Offline mode records no provider latency, tokens, or cost.','A hold is correct only when the frozen key expects a hold.','Rejected and held amounts are not savings.','Documents are not grouped unless the key supplies obligation_id.']}
    (output/'evaluation_record.json').write_text(json.dumps(record, indent=2, default=str), encoding='utf-8')
    (output/'invoice_results.json').write_text(json.dumps(records, indent=2, default=str), encoding='utf-8')
    (output/'summary.md').write_text(_summary_text(record), encoding='utf-8')
    return record

def write_live_evaluation(directory, key_path, runtime, authorize=False, model_factory=None, label='live-evaluation', pace=None):
    """Opt-in live scoring. The frozen key is applied only after each workflow result returns."""
    if authorize is not True:
        raise SystemExit('Live evaluation is disabled. Re-run with --authorize-live-transmission only after a separate approval to send the public assessment documents. No invoice was processed.')
    key=load_key(key_path)
    output=Path(runtime)/'evaluation'
    if (output/'evaluation_record.json').exists(): raise SystemExit('This evaluation directory already has a record. No invoice was reprocessed.')
    cfg,records=run_batch(directory, key, runtime, directory, mode='grok', model_factory=model_factory, allow_external=True, pace=pace)
    output.mkdir(parents=True, exist_ok=True)
    metrics=summarize(records, key)
    payments=ledger_rows(runtime)
    record={'evaluation_label':label,'held_out_unseen':False,'git_revision':git_revision(Path(__file__).resolve().parents[1]),'source_state':source_state(Path(__file__).resolve().parents[1]),'harness_sha256':sha256(Path(__file__).resolve()),'created':datetime.now(timezone.utc).isoformat(),
            'dataset_manifest':dataset_manifest(directory),'key_path':str(Path(key_path).resolve()),'key_sha256':sha256(key_path),'key_id':key.get('key_id'),
            'processing_order':[item['filename'] for item in records],'mode':'grok_live','inventory_seed':SEED,
            'config':cfg.model_dump(),'metrics':metrics,'provider':aggregate_provider(records),'duplicate_receipts':duplicate_receipts(records),'ledger':payments,
            'limitations':['The frozen key is scored locally after the workflow returns. It is not sent to the provider.','A missing provider token, latency, or cost meter stays null.','Provider metering is incomplete when an unsuccessful request has no usage record.','Rejected and held amounts are not savings.','This command transmits invoice text only when --authorize-live-transmission is present.','This is not an unseen held-out evaluation and it is not a production measurement.','Configured request and token windows are operator pacing controls. A zero value does not claim an account quota.','Application time includes in-document rate-limit waits. The separate rate-limit total also includes any cooldown before the next document starts.','A valid Retry-After above 600 seconds is not replaced by a shorter backoff. That document and later documents in the same instance are held without another send.']}
    (output/'evaluation_record.json').write_text(json.dumps(record, indent=2, default=str), encoding='utf-8')
    (output/'invoice_results.json').write_text(json.dumps(records, indent=2, default=str), encoding='utf-8')
    (output/'summary.md').write_text(_summary_text(record), encoding='utf-8')
    return record

def _summary_text(record):
    metrics=record['metrics']
    lines=[f"# Evaluation ({record.get('mode') or 'unspecified'}, {record.get('evaluation_label') or 'unlabeled'})",'',f"Git revision: {record['git_revision']}",f"Key: {record['key_id']} ({record['key_sha256']})",f"Mode: {record['mode']}",f"Label: {record.get('evaluation_label') or 'unlabeled'}",'', '## Coverage', f"Attempted {metrics['documents_attempted']} of {metrics['documents_expected']} expected documents.", f"Application failures: {metrics['application_failures']}. Held results: {metrics['held']}.", f"Named obligations: {metrics['unique_obligations_named_by_key']}. Documents without an obligation id: {metrics['documents_not_grouped']}.", f"Disposition ground truth: {metrics['ground_truth_disposition_coverage']['numerator']} of {metrics['ground_truth_disposition_coverage']['denominator']}. Unknown dispositions: {metrics['unknown_dispositions']}.", '', '## Rates']
    for label,score in (('Disposition',metrics['disposition_accuracy']),('Material fields',metrics['material_field_accuracy']),('Evidence coverage',metrics['evidence_coverage']),('Inventory validation',metrics['inventory_validation_accuracy']),('Partial inventory findings',metrics.get('partial_inventory_validation_accuracy') or {'numerator':0,'denominator':0}),('Payments',metrics['correct_payments']),('Rejections',metrics['correct_rejections']),('Holds',metrics['correct_holds']),('Duplicates',metrics['correct_duplicates'])):
        lines.append(f"{label}: {score['numerator']} / {score['denominator']}")
    lines.append('Partial inventory findings are counted separately from complete inventory validation.')
    time=metrics['application_time_ms']
    enhanced=metrics['enhanced']
    provider_line='Provider latency, tokens, and cost: unavailable.'
    if record.get('provider'): provider_line='Provider: '+json.dumps(record['provider'], default=str)
    lines.extend(['', '## Time', f"Count {time['count']}; total {time['total']} ms; mean {time['mean']} ms; median {time['median']} ms; p90 {time['p90']} ms.", time['percentile_method'], f"Workflow model calls {metrics.get('workflow_model_calls')}. Provider attempts {metrics.get('provider_attempts')}. Provider responses {metrics.get('provider_responses')}. Provider failures {metrics.get('provider_failures')}. Rate-limit waiting {metrics.get('rate_limit_wait_ms')} ms.", 'Application time includes in-document rate-limit waits. Batch cooldown before a document starts is part of rate-limit waiting and is outside that document application time. Provider latency counts completed responses only.', provider_line, '', '## Original counts', 'False approvals: '+str(metrics['false_approvals'])+'. False rejections: '+str(metrics['false_rejections'])+'. Unexpected holds, excluding expected duplicates: '+str(metrics['unexpected_holds'])+'.', 'Unexpected holds, including expected duplicates: '+str(enhanced['unexpected_holds_including_expected_duplicates'])+'.', 'Missing required fields: '+str(enhanced['missing_required_fields'])+'. Incorrect populated fields: '+str(enhanced['incorrect_populated_fields'])+'.', 'Inventory stage: '+enhanced['inventory_stage_status']+f". Not reached {enhanced['inventory_not_reached']}; incorrect {enhanced['inventory_incorrect']}; correct {enhanced['inventory_correct']}.", 'Line items: '+json.dumps(enhanced['line_item_accuracy'], default=str)+'.', 'Payment amounts: '+json.dumps(enhanced['payment_amount_accuracy'], default=str)+'.', 'Currency: '+json.dumps(enhanced['currency_accuracy'], default=str)+'.', 'Hold reasons: '+json.dumps(enhanced['hold_reason_accuracy'], default=str)+'.', 'Obligation reconciliation: '+json.dumps(enhanced['obligation_reconciliation'], default=str)+'.', enhanced['evidence_denominator'], '', '## Ledger', json.dumps(record['ledger'], indent=2), '', 'Rejected and held amounts are not counted as savings.', 'Label: '+record.get('evaluation_label','')+'. This file is not an unseen held-out result unless a separate protocol says so.'])
    return '\n'.join(lines)+'\n'

def _readonly_ledger(runtime):
    database=Path(runtime)/'inventory.db'
    if not database.exists():
        raise SystemExit('The website runtime has no ledger database. Nothing was scored as a success.')
    connection=sqlite3.connect(database.resolve().as_uri()+'?mode=ro', uri=True)
    try:
        try:
            connection.execute('CREATE TABLE score_probe (x)')
        except sqlite3.OperationalError:
            pass
        else:
            raise SystemExit('The scoring connection could modify the ledger. Scoring stopped.')
        return [{'invoice_id':row[0],'amount':row[1],'payment_id':row[2]} for row in connection.execute('SELECT invoice_id, amount, payment_id FROM payments ORDER BY created')]
    finally:
        connection.close()

def score_website(results_path, key_path, runtime, output, invoice_dir=None, require_mode=None):
    """Compare saved website results with the frozen reference. This does not run a workflow."""
    key=load_key(key_path)
    path=Path(results_path)
    failures=[]
    results=[]
    if not path.exists():
        failures.append('website result file is missing')
    else:
        loaded=json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(loaded, list) or not loaded: failures.append('website results are missing')
        else: results=loaded
    names=[row.get('file') for row in results if isinstance(row, dict)]
    if len(names)!=len(results) or any(not name for name in names): failures.append('a website result has no filename')
    if len(names)!=len(set(names)): failures.append('website results repeat a filename')
    if names!=sorted(name for name in names if name): failures.append('website processing order is not filename order')
    key_names=[row.get('filename') for row in key.get('documents') or []]
    if key_names:
        missing=[name for name in key_names if name not in names]
        unexpected=[name for name in names if name not in key_names]
        if missing: failures.append('missing website records: '+', '.join(missing))
        if unexpected: failures.append('unexpected website records: '+', '.join(unexpected))
    if invoice_dir:
        listed=[item.name for item in list_documents(invoice_dir)]
        if [name for name in names if name]!=listed: failures.append('website files do not match the sorted invoice directory')
        for name in listed:
            source, copy=Path(invoice_dir)/name, Path(runtime)/'uploads'/name
            if not source.exists() or not copy.exists() or sha256(source)!=sha256(copy):
                failures.append(f'source bytes differ for {name}')
    expected={row['filename']:row for row in key.get('documents') or []}
    records=[]
    for result in results:
        if not isinstance(result, dict) or not result.get('file'): continue
        if require_mode and result.get('mode')!=require_mode:
            failures.append(f"{result['file']} mode is {result.get('mode')}")
        record=_one_record(Path(result['file']), result, expected, keep_provider=True)
        records.append(record)
        if record['comparison']['known_disposition'] and record['comparison']['disposition']!='match':
            failures.append(f"disposition mismatch for {result['file']}")
    ledger=_readonly_ledger(runtime)
    paid=[record for record in records if record.get('status')=='paid_mock']
    ledger_total=sum((Decimal(str(row['amount'])) for row in ledger), Decimal('0'))
    paid_total=sum((Decimal(str((record.get('invoice') or {}).get('amount') or '0')) for record in paid), Decimal('0'))
    if len(ledger)!=len(paid) or ledger_total!=paid_total:
        failures.append('the simulated ledger does not match the paid website results')
    seen={}
    for record in records:
        payment=record.get('payment') or {}
        payment_id=payment.get('payment_id')
        if record.get('status')=='paid_mock':
            if payment_id in seen: failures.append(f'duplicate payment id {payment_id}')
            seen[payment_id]=record['filename']
            if not any(row['payment_id']==payment_id for row in ledger):
                failures.append(f'receipt {payment_id} is not in the ledger')
        if record.get('status')=='duplicate' and payment_id not in seen:
            failures.append(f"{record['filename']} duplicate does not return an earlier receipt")
    metrics=summarize(records, key) if records else {}
    destination=Path(output)
    destination.mkdir(parents=True, exist_ok=True)
    body={'evaluation_label':'website-acceptance','accepted':not failures,'failures':failures,'mode':require_mode or (records[0]['mode'] if records else None),'key_id':key.get('key_id'),'key_sha256':sha256(key_path),'metrics':metrics,'ledger':ledger,'processing_order':names,'created':datetime.now(timezone.utc).isoformat(),'note':'Scored from website artifacts after execution. Agents were not run again and the ledger was opened read-only. Partial inventory findings are separate from complete inventory validation.'}
    (destination/'evaluation_record.json').write_text(json.dumps(body, indent=2, default=str), encoding='utf-8')
    (destination/'invoice_results.json').write_text(json.dumps(records, indent=2, default=str), encoding='utf-8')
    summary=['# Website acceptance score','',f"Accepted: {not failures}",'']
    summary.extend(f'- {item}' for item in failures)
    if metrics:
        complete=metrics.get('inventory_validation_accuracy') or {}
        partial=metrics.get('partial_inventory_validation_accuracy') or {}
        summary.extend(['',f"Disposition: {metrics['disposition_accuracy']['numerator']} of {metrics['disposition_accuracy']['denominator']}.",f"Complete inventory validation: {complete.get('numerator')} of {complete.get('denominator')}.",f"Partial inventory findings: {partial.get('numerator')} of {partial.get('denominator')}."])
    (destination/'summary.md').write_text('\n'.join(summary)+'\n', encoding='utf-8')
    if failures:
        raise SystemExit('Website scoring found comparison failures. The written score is not a success.')
    return body

def main(argv=None):
    parser=argparse.ArgumentParser(description='Prepare or run the local offline held-out evaluation')
    commands=parser.add_subparsers(dest='command', required=True)
    manifest=commands.add_parser('manifest')
    manifest.add_argument('--invoice-dir', required=True); manifest.add_argument('--output', required=True); manifest.add_argument('--source-record')
    worksheet=commands.add_parser('worksheet')
    worksheet.add_argument('--invoice-dir', required=True); worksheet.add_argument('--output', required=True); worksheet.add_argument('--text-dir', required=True)
    evaluate=commands.add_parser('evaluate')
    evaluate.add_argument('--invoice-dir', required=True); evaluate.add_argument('--key', required=True); evaluate.add_argument('--runtime', required=True); evaluate.add_argument('--label', default='offline-evaluation')
    live=commands.add_parser('evaluate-live')
    live.add_argument('--invoice-dir', required=True); live.add_argument('--key', required=True); live.add_argument('--runtime', required=True)
    live.add_argument('--label', default='live-evaluation')
    live.add_argument('--authorize-live-transmission', action='store_true')
    live.add_argument('--min-interval-seconds', type=float)
    live.add_argument('--max-requests-per-window', type=int)
    live.add_argument('--request-window-seconds', type=int)
    live.add_argument('--max-tokens-per-window', type=int)
    live.add_argument('--token-window-seconds', type=int)
    live.add_argument('--backoff-seconds', type=float)
    live.add_argument('--backoff-cap-seconds', type=float)
    score=commands.add_parser('score-website')
    score.add_argument('--results', required=True)
    score.add_argument('--key', required=True)
    score.add_argument('--runtime', required=True)
    score.add_argument('--output', required=True)
    score.add_argument('--invoice-dir')
    score.add_argument('--require-mode')
    args=parser.parse_args(argv)
    if args.command=='manifest':
        Path(args.output).write_text(json.dumps(dataset_manifest(args.invoice_dir, args.source_record), indent=2), encoding='utf-8')
    elif args.command=='worksheet':
        write_worksheet(args.invoice_dir, args.output, args.text_dir)
    elif args.command=='evaluate':
        write_evaluation(args.invoice_dir, args.key, args.runtime, args.label)
    elif args.command=='score-website':
        score_website(args.results, args.key, args.runtime, args.output, invoice_dir=args.invoice_dir, require_mode=args.require_mode)
    else:
        pace={}
        for flag, key in (('min_interval_seconds','min_request_interval_seconds'),('max_requests_per_window','max_requests_per_window'),('request_window_seconds','request_window_seconds'),('max_tokens_per_window','max_tokens_per_window'),('token_window_seconds','token_window_seconds'),('backoff_seconds','rate_limit_backoff_seconds'),('backoff_cap_seconds','rate_limit_backoff_cap_seconds')):
            value=getattr(args, flag)
            if value is not None: pace[key]=value
        write_live_evaluation(args.invoice_dir, args.key, args.runtime, authorize=args.authorize_live_transmission, label=args.label, pace=pace or None)
    return 0

if __name__=='__main__': raise SystemExit(main())
