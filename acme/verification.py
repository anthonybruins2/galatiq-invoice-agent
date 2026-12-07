"""Independent checks of an extraction proposal against authorized source text.

The lexicon is a bounded reading aid. It does not authorize an arbitrary layout,
and a second model is not consulted. Inventory stock is not read here.
"""
import re
from collections import Counter
from datetime import datetime, timezone, date
from decimal import Decimal
from .contracts import InputError, ModelError, Invoice, Fact, Line, ExtractionHandoff, FieldVerification
from .extraction import parse_label, LINE_RE, offline_extract, canonical, check_anchors, keynorm, line_item_parts, bare_invoice_id, parent_container, parse_date, parse_money, normalize_item
from pydantic import ValidationError

PAYABLE={'amount','total','totalamount','invoicetotal','amountdue','grandtotal','totaldue','totalinvoiceamount','balancepayable','totalamountdue','balancedue','amt'}
NOT_PAYABLE={'subtotal','tax','salestax','unitprice','linetotal','lineamount','shipping','discount','amountpaid','note','taxamount','taxrate','rate','price'}
DUE={'duedate','paymentdue','due','paymentduedate','remittancedue','payby','remitby','duedt'}
NOT_DUE={'invoicedate','issuedate','shippingdate','shipdate','orderdate','shipped'}
VENDOR={'vendor','supplier','vendorname','suppliername','seller','billedfrom','vndr'}
NOT_VENDOR={'customer','billto','recipient','shipto','shippingdestination','buyer','soldto'}
ID_LABELS={'invoiceid','invoicenumber','invoice','invoiceno','id','invoice#','invoiceref','invoicereference','inv#','invno'}
NOT_ID={'purchaseorder','ponumber','po','account','accountnumber','customernumber','pono'}
ITEM={'item','name','product','sku','itemname','description','productname','productdescription'}
QTY={'qty','quantity','units','unitsordered','quantityordered','orderedqty'}
CURRENCY={'currency','currencycode'}
USD={'USD','US DOLLARS','$'}
LINE_CONTAINERS={'items','lines','line','lineitem','lineitems','row','rows','products','parts','entries'}
PARTY_CONTAINERS={'customer','buyer','recipient','shipto','shipping','billto','soldto'}
AMOUNT_RE=re.compile(r'\$?\s*(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d{1,2})?')
FINANCIAL_TOKENS=('balance','amount','total','payable')
_DIGIT_OR_CURRENCY=re.compile(r'\d|\$|\b(?:USD|EUR|GBP|CAD|AUD)\b',re.I)
_NUMBERISH=re.compile(r'^-?\$?\d[\d,]*(?:\.\d+)?$')
CONFLICTS={'conflicting_source_values','wrong_line_association','cross_invoice_evidence'}
LAYOUT_GAPS={'item without quantity','quantity without item'}

def annotate_extraction(exc):
    text=str(exc); codes=list(getattr(exc,'codes',[]) or [])
    if text.startswith('conflicting values') and 'conflicting_source_values' not in codes: codes.append('conflicting_source_values')
    if 'unsupported currency' in text and 'unsupported_currency' not in codes: codes.append('unsupported_currency')
    if codes==list(getattr(exc,'codes',[]) or []): return exc
    return InputError(text, codes=codes)

def _segments(anchor):
    if not (anchor.startswith('$') or anchor.startswith('/')): return []
    raw=re.sub(r'\[\d+\]','',anchor)
    return [keynorm(part) for part in re.split(r'[./]',raw) if part and keynorm(part)]

def _scope(anchor):
    parents=_segments(anchor)[:-1]
    if any(part in LINE_CONTAINERS for part in parents): return 'line'
    if any(part in PARTY_CONTAINERS for part in parents): return 'party'
    return 'invoice'

def _page(anchor):
    match=re.search(r'page:(\d+)',anchor)
    return match.group(1) if match else None

def _candidate_fields(text):
    """Three-field item-like rows. Recognition does not require the quantity or amount to parse."""
    raw=text.strip()
    if not raw: return None
    if '|' in raw:
        parts=[part.strip() for part in raw.split('|')]
    elif ':' in raw or raw.count(',')<2:
        return None
    else:
        parts=[part.strip() for part in raw.split(',')]
        if parts and _NUMBERISH.fullmatch(parts[0]): return None
    if len(parts)!=3 or not all(parts): return None
    if not any(_DIGIT_OR_CURRENCY.search(part) for part in parts): return None
    return parts

def classify(anchor, text):
    label,value=parse_label(text)
    if value in ('','null','None'): value=None
    scope=_scope(anchor)
    role='other'; item_value=qty_value=None
    if label and 'currency' in label: role='currency'
    elif text.strip().endswith(':') and label and value is None: role='section'
    elif _candidate_fields(text): role='unparsed_item'
    elif label:
        if label=='name' and parent_container(anchor) in ('vendor','supplier','seller','billedfrom') and value: role='vendor'
        elif label=='from' and value and '@' not in value: role='vendor'
        elif scope=='line' and label in PAYABLE: role='line_amount'
        elif scope=='party' and label in ID_LABELS: role='not_id'
        elif scope=='party' and label in VENDOR|ITEM: role='not_vendor'
        elif scope=='line' and label in ID_LABELS: role='not_id'
        elif label in NOT_PAYABLE: role='not_payable'
        elif label in PAYABLE: role='payable'
        elif label=='date': role='ambiguous_date'
        elif label in NOT_DUE: role='not_due'
        elif label in DUE: role='due'
        elif label in NOT_VENDOR: role='not_vendor'
        elif label in VENDOR: role='vendor'
        elif label in NOT_ID: role='not_id'
        elif label in ID_LABELS: role='invoice_id'
        elif label in ITEM: role='item'
        elif label in QTY: role='quantity'
        elif value and any(token in label for token in FINANCIAL_TOKENS):
            role='unresolved_financial'
    if role=='other':
        parsed=line_item_parts(text)
        if parsed: role='line_item'; item_value,qty_value=parsed
        else:
            match=LINE_RE.fullmatch(text)
            if match:
                role='line_item'; item_value=match.group(1).strip(); qty_value=match.group(2)
        bare=bare_invoice_id(text)
        if role=='other' and bare: role='invoice_id'; value=bare
    if role in ('payable','due','vendor','invoice_id','item','quantity') and not value: role='other'
    return {'anchor':anchor,'text':text,'label':label,'value':value,'role':role,'item_value':item_value,'qty_value':qty_value,'group':None,'scope':scope,'page':_page(anchor)}

def _with_groups(evidence):
    from .retrieval import passage_group
    rows=[classify(anchor,text) for anchor,text in evidence.items()]
    for row in rows: row['group']=passage_group(row['anchor'])
    return rows

def unsupported_currency(evidence):
    for row in _with_groups(evidence):
        if row['role']=='currency' and row['value'] and row['value'].upper() not in USD: return True
    return False

def _money(value):
    return parse_money(value)

def _date(value):
    return parse_date(value)

def _pairs(rows):
    """Pair item evidence once. Adjacent ungrouped labels may pair; later leftovers may not."""
    pairs=[]; consumed=set()
    for row in rows:
        if row['role']=='line_item':
            pairs.append((row,row)); consumed.add(row['anchor'])
    groups={}
    for row in rows:
        if row['scope']=='line' and row['group']:
            groups.setdefault(row['group'],[]).append(row)
        elif row['group'] and row['role'] in ('item','quantity'):
            groups.setdefault(row['group'],[]).append(row)
    for members in groups.values():
        items=[row for row in members if row['role']=='item']
        quantities=[row for row in members if row['role']=='quantity']
        extras=[row for row in members if row['role'] in ('other','unparsed_item')]
        if len(items)==1 and len(quantities)==1 and not extras:
            pairs.append((items[0],quantities[0]))
            consumed.add(items[0]['anchor']); consumed.add(quantities[0]['anchor'])
        elif extras or len(items)>1 or len(quantities)>1 or any(row['scope']=='line' and row['role'] in ('item','quantity') for row in members):
            return None,'incomplete_item_coverage'
    pending=None
    for row in rows:
        if row['anchor'] in consumed: continue
        if row['role']=='item':
            if pending is not None: return None,'incomplete_item_coverage'
            pending=row
        elif row['role']=='quantity':
            if pending is None or pending['page']!=row['page']: return None,'incomplete_item_coverage'
            pairs.append((pending,row)); consumed.add(pending['anchor']); consumed.add(row['anchor']); pending=None
        elif pending is not None and row['role'] not in ('not_payable','line_amount','currency'):
            return None,'incomplete_item_coverage'
    if pending is not None: return None,'incomplete_item_coverage'
    for row in rows:
        if row['role']=='quantity' and not row['group'] and row['anchor'] not in consumed:
            return None,'incomplete_item_coverage'
    return pairs,None

def _expected(pairs):
    found=[]
    for item,qty in pairs:
        if item['role']=='line_item': found.append((item['anchor'],normalize_item(item['item_value']),item['anchor'],item['qty_value']))
        else: found.append((item['anchor'],normalize_item(item['value']),qty['anchor'],qty['value'].strip()))
    return found

def _distinct(rows, role, parse):
    found=[]
    for row in rows:
        if row['role']!=role or not row['value']: continue
        parsed=parse(row['value'])
        if parsed is None: return None,'invalid_extracted_value'
        found.append(parsed)
    return found,None

def _source_code(source, authorized_id):
    if source.get('id')!=authorized_id: return 'cross_invoice_evidence'
    status=source.get('status')
    if status=='revoked': return 'revoked_source'
    if status=='superseded': return 'superseded_source'
    if status!='active' or source.get('scope')!='invoice:local': return 'unauthorized_source'
    effective=source.get('effective')
    if effective:
        try: current=date.fromisoformat(effective)
        except ValueError: return 'future_effective_source'
        if current>datetime.now(timezone.utc).date(): return 'future_effective_source'
    return None

def _fail(code):
    recognition='incomplete' if code in ('incomplete_item_coverage','unresolved_financial','unsupported_currency') else 'complete'
    handoff=ExtractionHandoff(
        coverage='incomplete',continue_to_validation=False,reason_codes=[code],
        conflicts=[code] if code in CONFLICTS else [],
        fields=[FieldVerification(field='invoice',status='unresolved')],
        recognition_coverage=recognition,verification_coverage='incomplete',extraction_coverage='incomplete')
    return {'ok':False,'code':code,'invoice':None,'normalized':None,'handoff':handoff}

def _success(invoice, normalized):
    fields=[
        FieldVerification(field='invoice_id',status='verified',anchor=invoice.invoice_id.anchor),
        FieldVerification(field='vendor',status='verified',anchor=invoice.vendor.anchor),
        FieldVerification(field='amount',status='verified',anchor=invoice.amount.anchor),
        FieldVerification(field='due_date',status='verified',anchor=invoice.due_date.anchor),
    ]
    for index,line in enumerate(invoice.items):
        fields.append(FieldVerification(field=f'items[{index}].item',status='verified',anchor=line.item.anchor))
        fields.append(FieldVerification(field=f'items[{index}].quantity',status='verified',anchor=line.quantity.anchor))
    handoff=ExtractionHandoff(
        coverage='complete',continue_to_validation=True,reason_codes=[],conflicts=[],fields=fields,
        retrieval_coverage='complete',recognition_coverage='complete',extraction_coverage='complete',verification_coverage='complete')
    return {'ok':True,'code':None,'invoice':invoice,'normalized':normalized,'handoff':handoff}

def _cited(fact, index):
    if fact is None or not fact.anchor: return 'missing_evidence'
    row=index.get(fact.anchor)
    if row is None or not fact.quote or fact.quote not in row['text'] or not fact.value or fact.value not in fact.quote: return 'incorrect_locator'
    return row

def verify_invoice(proposal, evidence, source, authorized_id=None):
    code=_source_code(source, source['id'] if authorized_id is None else authorized_id)
    if code: return _fail(code)
    rows=_with_groups(evidence)
    if any(row['role']=='currency' and row['value'] and row['value'].upper() not in USD for row in rows): return _fail('unsupported_currency')
    if any(row['role']=='unresolved_financial' for row in rows): return _fail('unresolved_financial')
    if any(row['role']=='unparsed_item' for row in rows): return _fail('incomplete_item_coverage')
    amounts,problem=_distinct(rows,'payable',_money)
    if problem: return _fail(problem)
    if len(set(amounts))>1: return _fail('conflicting_source_values')
    vendors,problem=_distinct(rows,'vendor',lambda value: value.strip())
    if problem: return _fail(problem)
    if len(set(vendors))>1: return _fail('conflicting_source_values')
    identifiers,problem=_distinct(rows,'invoice_id',lambda value: value.strip())
    if problem: return _fail(problem)
    if len(set(identifiers))>1: return _fail('conflicting_source_values')
    dates,problem=_distinct(rows,'due',_date)
    if problem: return _fail(problem)
    if len(set(dates))>1: return _fail('conflicting_source_values')
    pairs,problem=_pairs(rows)
    if problem: return _fail(problem)
    index={row['anchor']:row for row in rows}
    def scalar(fact, role, same):
        if fact is None: return 'missing_evidence'
        row=_cited(fact,index)
        if isinstance(row,str): return row
        if role=='due' and row['role']=='ambiguous_date': return 'ambiguous_field'
        if row['role']!=role: return 'unsupported_semantic_role'
        if not same(fact.value,row['value']): return 'invalid_extracted_value'
        return None
    if dates==[] and any(row['role']=='ambiguous_date' and row['value'] for row in rows):
        missing='ambiguous_field'
    else:
        missing=None
    checks=[
        scalar(proposal.invoice_id,'invoice_id',lambda left,right: left.strip()==right.strip()),
        scalar(proposal.vendor,'vendor',lambda left,right: left.strip()==right.strip()),
        scalar(proposal.amount,'payable',lambda left,right: _money(left) is not None and _money(left)==_money(right)),
        missing or scalar(proposal.due_date,'due',lambda left,right: _date(left) is not None and _date(left)==_date(right)),
    ]
    for code in checks:
        if code: return _fail(code)
    proposed=[]
    expected=_expected(pairs)
    for line in proposal.items:
        item=_cited(line.item,index); qty=_cited(line.quantity,index)
        if isinstance(item,str): return _fail(item)
        if isinstance(qty,str): return _fail(qty)
        if item['role'] not in ('item','line_item') or qty['role'] not in ('quantity','line_item'): return _fail('unsupported_semantic_role')
        proposed.append((line.item.anchor,normalize_item(line.item.value),line.quantity.anchor,line.quantity.value.strip()))
    if Counter(proposed)!=Counter(expected):
        return _fail('incomplete_item_coverage' if len(proposed)<len(expected) else 'wrong_line_association')
    try: normalized=canonical(proposal,evidence)
    except InputError: return _fail('invalid_extracted_value')
    return _success(proposal,normalized)

def flexible_propose(evidence):
    rows=_with_groups(evidence)
    pairs,problem=_pairs(rows)
    if problem: return None,problem
    def one(role):
        found=[row for row in rows if row['role']==role and row['value']]
        values=[]
        for row in found:
            if role=='payable':
                parsed=_money(row['value'])
            elif role=='due':
                parsed=_date(row['value'])
            else:
                parsed=row['value'].strip()
            if parsed is None: return None,'invalid_extracted_value'
            values.append((parsed,row))
        distinct={item[0] for item in values}
        if not distinct: return None,None
        if len(distinct)!=1: return None,'conflicting_source_values'
        return values[0][1],None
    chosen={}
    for role in ('invoice_id','vendor','payable','due'):
        row,problem=one(role)
        if problem: return None,problem
        if row is None: return None,'ambiguous_field' if role=='due' and any(item['role']=='ambiguous_date' and item['value'] for item in rows) else 'missing_evidence'
        chosen[role]=row
    if not pairs: return None,'missing_evidence'
    def fact(row,value=None): return Fact(value=row['value'] if value is None else value,anchor=row['anchor'],quote=row['text'])
    lines=[]
    for item,qty in pairs:
        if item['role']=='line_item':
            lines.append(Line(item=fact(item,item['item_value']),quantity=fact(item,item['qty_value'])))
        else:
            lines.append(Line(item=fact(item),quantity=fact(qty)))
    invoice=Invoice(invoice_id=fact(chosen['invoice_id']),vendor=fact(chosen['vendor']),amount=fact(chosen['payable']),due_date=fact(chosen['due']),items=lines)
    return invoice,None

def resolve_extraction(model, evidence, source, feedback=None, allow_flexible=False):
    proposal=None
    try:
        raw=model.extract(evidence,feedback)
        proposal=raw if isinstance(raw,Invoice) else Invoice.model_validate(raw)
    except InputError as exc:
        if not (allow_flexible and str(exc) in LAYOUT_GAPS):
            raise annotate_extraction(exc) from None
    except (ValidationError,TypeError,ValueError):
        raise ModelError('invalid structured model output') from None
    strict_inv=None; strict_norm=None
    try: strict_inv=offline_extract(evidence)
    except InputError as exc:
        # A layout gap can leave a real model proposal in place. It does not authorize an offline substitute.
        if str(exc) in LAYOUT_GAPS and (proposal is not None or allow_flexible):
            strict_inv=None
        else:
            raise annotate_extraction(exc) from None
    if strict_inv is not None:
        try: strict_norm=canonical(strict_inv,evidence)
        except InputError: strict_norm=None; strict_inv=None
    outcome=verify_invoice(proposal,evidence,source) if proposal is not None else _fail('missing_evidence')
    if outcome['ok'] and strict_norm is not None and outcome['normalized']!=strict_norm:
        outcome=_fail('conflicting_source_values')
    if outcome['ok'] and strict_inv is not None:
        try: check_anchors(outcome['invoice'],strict_inv)
        except InputError: outcome=_fail('incorrect_locator')
    if not outcome['ok'] and allow_flexible and strict_norm is None:
        alternative,problem=flexible_propose(evidence)
        if alternative is not None: outcome=verify_invoice(alternative,evidence,source)
        elif problem and outcome['code']=='missing_evidence': outcome=_fail(problem)
    if not outcome['ok']:
        error=InputError(outcome['code'] or 'missing or unsupported field evidence', codes=[outcome['code']] if outcome['code'] else [])
        error.handoff_dump=outcome['handoff'].model_dump()
        raise error
    return outcome

def levenshtein(left, right):
    if left==right: return 0
    previous=list(range(len(right)+1))
    for i,ca in enumerate(left,1):
        current=[i]
        for j,cb in enumerate(right,1):
            current.append(min(current[-1]+1, previous[j]+1, previous[j-1]+(ca!=cb)))
        previous=current
    return previous[-1]

def _safe_pairs(rows):
    """Keep only a line that states one item and one quantity. Ambiguous groups are omitted."""
    pairs=[]
    consumed=set()
    for row in rows:
        if row['role']=='line_item':
            pairs.append((row,row)); consumed.add(row['anchor'])
    groups={}
    for row in rows:
        if row['anchor'] in consumed or row['role'] not in ('item','quantity') or not row['group']: continue
        groups.setdefault(row['group'], []).append(row)
    for members in groups.values():
        items=[row for row in members if row['role']=='item']
        quantities=[row for row in members if row['role']=='quantity']
        if len(items)==1 and len(quantities)==1:
            pairs.append((items[0], quantities[0]))
    return pairs

def _quoted(row, value):
    return bool(value) and str(value) in (row.get('text') or '')

def _unresolved_required(rows):
    """Name required fields the source does not settle. No replacement value is created."""
    notes=[]
    specs=(('invoice_id','invoice_id',lambda value: value.strip()),('vendor','vendor',lambda value: value.strip()),('amount','payable',_money),('due_date','due',_date))
    for field, role, parse in specs:
        found=[row for row in rows if row['role']==role and row['value']]
        if not found:
            if field=='due_date' and any(row['role']=='ambiguous_date' and row['value'] for row in rows):
                notes.append({'field':field,'status':'unresolved','reason':'ambiguous_field'})
            else:
                notes.append({'field':field,'status':'missing','reason':'missing_evidence'})
            continue
        parsed=[]
        invalid=False
        for row in found:
            value=parse(row['value'])
            if value is None: invalid=True
            else: parsed.append(str(value))
        if invalid: notes.append({'field':field,'status':'unresolved','reason':'invalid_extracted_value'})
        elif len(set(parsed))>1: notes.append({'field':field,'status':'unresolved','reason':'conflicting_source_values'})
    return notes

def partial_line_facts(evidence):
    """Item and quantity facts whose own source text supports them. Other fields are not invented."""
    rows=_with_groups(evidence)
    pairs,problem=_pairs(rows)
    if problem: pairs=_safe_pairs(rows)
    facts=[]
    for item,qty in pairs or []:
        if item['role']=='line_item':
            raw_item, raw_qty=str(item.get('item_value') or '').strip(), str(item.get('qty_value') or '').strip()
            if not _quoted(item, raw_item) or not _quoted(item, raw_qty): continue
            quantity_quote=item['text']
        else:
            raw_item, raw_qty=str(item.get('value') or '').strip(), str(qty.get('value') or '').strip()
            if not _quoted(item, raw_item) or not _quoted(qty, raw_qty): continue
            quantity_quote=qty['text']
        if not re.fullmatch(r'-?\d+', raw_qty): continue
        facts.append({'item':normalize_item(raw_item),'quantity':int(raw_qty),'item_anchor':item['anchor'],'quantity_anchor':item['anchor'] if item is qty else qty['anchor'],'item_quote':item['text'],'quantity_quote':quantity_quote})
    return facts, _unresolved_required(rows)

def suggest_item(name, inventory_names):
    """A unique close spelling is a review hint. It is not an item substitution."""
    if name in inventory_names: return []
    ranked=[]
    for candidate in inventory_names:
        distance=levenshtein(name,candidate)
        if 0<distance<=2: ranked.append((distance,candidate))
    if not ranked: return []
    ranked.sort()
    best=ranked[0][0]
    winners=[candidate for distance,candidate in ranked if distance==best]
    if len(winners)!=1:
        return [{'original':name,'proposed':None,'binding':False,'reason':'not_unique'}]
    return [{'original':name,'proposed':winners[0],'binding':False,'reason':'unique_edit_distance'}]
