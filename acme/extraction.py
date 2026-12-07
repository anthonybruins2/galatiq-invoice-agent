"""Conservative deterministic extraction for offline fixtures and independent live corroboration."""
import re, json
from decimal import Decimal, InvalidOperation
from datetime import date, datetime
from .contracts import Fact, Line, Invoice, InputError

ALIASES={'invoice_id':{'invoiceid','invoicenumber','invoice','invoiceno','id','invoice#','invoiceref','inv#','invno'},'vendor':{'vendor','supplier','vendorname','suppliername','vndr'},'amount':{'amount','total','totalamount','invoicetotal','amountdue','grandtotal','totaldue','totalinvoiceamount','amt'},'due_date':{'duedate','paymentdue','due','duedt'},'item':{'item','name','product','sku','itemname','description','productname'},'quantity':{'qty','quantity','units'}}
VENDOR_CONTAINERS={'vendor','supplier','seller','billedfrom'}
LINE_CONTAINERS={'items','lines','line','lineitem','lineitems','row','rows','products','parts','entries'}
LINE_RE=re.compile(r'\s*(?:[-*]\s*)?([\w -]+?)\s+(?:[xX×]\s*|\(?(?:qty|quantity)\s*[:=]?\s*)(-?\d+)\)?\s*',re.I)
_SUMMARY_LINE=re.compile(r'^(?:subtotal|grand\s*total|total|tax|sales\s*tax|shipping|amount|balance|payment|terms|notes|thank|rate)\b',re.I)
_QUALIFIER=re.compile(r'\s*\((?:rush order|expedited|expedite|replacement|sample|volume discount)\)\s*$',re.I)
_RELATIVE_DATE=re.compile(r'(?i)yesterday|today|tomorrow|next week|last week')
def keynorm(s): return re.sub(r'[^a-z0-9#]','',s.lower())
def parent_container(anchor):
    if anchor.startswith('$') and '.' in anchor: leaf=anchor.rsplit('.',1)[0].split('.')[-1]
    elif anchor.startswith('/') and '/' in anchor[1:]: leaf=anchor.rsplit('/',1)[0].split('/')[-1]
    else: return ''
    return keynorm(re.sub(r'\[\d+\]','',leaf))
def repair_numeric_token(value):
    return re.sub(r'(?<=[\d.])O(?=[\d.])|(?<=\d)O(?=\d)', '0', value or '')
def parse_money(value):
    if value is None: return None
    text=repair_numeric_token(str(value).strip())
    if not re.fullmatch(r'\$?\s*(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d{1,2})?', text): return None
    amount=Decimal(text.replace('$','').replace(',','').strip())
    if amount<=0: return None
    return amount
def parse_date(value):
    if not value: return None
    text=str(value).strip()
    if _RELATIVE_DATE.fullmatch(text): return None
    text=re.sub(r'(?<=\d)O(?=\d)', '0', text)
    for fmt in ('%Y-%m-%d','%m/%d/%Y','%B %d, %Y','%b %d, %Y','%B %d %Y','%b %d %Y','%d-%b-%Y','%d-%B-%Y'):
        try: return datetime.strptime(text,fmt).date()
        except ValueError: pass
    return None
def normalize_item(value):
    """Remove a trailing order qualifier or one space before a single letter. The source text stays in the quote."""
    text=_QUALIFIER.sub('',str(value).strip()).strip()
    match=re.fullmatch(r'([A-Za-z][A-Za-z0-9]*)\s+([A-Za-z0-9])', text)
    return match.group(1)+match.group(2) if match else text
def line_item_parts(text):
    """One item and one quantity. A trailing unit price or line amount is not another quantity."""
    raw=text.strip()
    if not raw or raw.startswith('---') or ':' in raw and not re.search(r'\b(?:qty|quantity)\b', raw, re.I): return None
    if len(re.findall(r'\b(?:qty|quantity)\b', raw, re.I))>1 or len(re.findall(r'[xX×]\s*\d+', raw))>1: return None
    found=re.fullmatch(r'(?:[-*]\s*)?(.+?)\s+(?:qty|quantity)\s*[:=]?\s*(-?\d+)\b.*', raw, re.I)
    if not found: found=re.fullmatch(r'(?:[-*]\s*)?(.+?)\s+(?:x|×)\s*(-?\d+)\b.*', raw)
    if not found: found=re.fullmatch(r'(.+?)\s+(-?\d{1,9})\s+\$?\s*\d[\d,]*(?:\.\d{1,2})?(?:\s+\$?\s*\d[\d,]*(?:\.\d{1,2})?)?(?:\s+\S.*)?', raw)
    if not found: return None
    item=found.group(1).strip(' -*')
    qty=found.group(2)
    if not re.search(r'[A-Za-z]', item) or _SUMMARY_LINE.match(item): return None
    masked=re.sub(r'\$?\s*\d[\d,]*\.\d+|\$\s*\d[\d,]*', ' ', repair_numeric_token(raw))
    if re.findall(r'\d+', masked)!=[qty.lstrip('-')]: return None
    return item, qty
def bare_invoice_id(text):
    match=re.fullmatch(r'(?:invoice|inv)\s*#\s*([A-Za-z0-9][\w-]*)', text.strip(), re.I)
    return match.group(1) if match else None
def parse_label(text):
    if ':' not in text: return None,None
    label,value=text.split(':',1)
    # JSON paths and XML labels
    leaf=re.split(r'[./]',label)[-1]; leaf=re.sub(r'\[\d+\]','',leaf)
    value=value.strip()
    if value.startswith('"'):
        try: value=json.loads(value)
        except ValueError: pass
    return keynorm(leaf),str(value)
def offline_extract(passages):
    fields={k:[] for k in ('invoice_id','vendor','amount','due_date')}; items=[]; current=None; groups={}
    def add(field,v,a,t): fields[field].append(Fact(value=v,anchor=a,quote=t))
    for anchor,text in passages.items():
        bare=bare_invoice_id(text)
        if bare: add('invoice_id',bare,anchor,text)
        k,v=parse_label(text)
        if k in ('currency','currencycode') and v and v.upper() not in ('USD','US DOLLARS','$'): raise InputError('unsupported currency; USD only')
        if k=='from' and v and '@' not in v: add('vendor',v,anchor,text)
        if k=='name' and parent_container(anchor) in VENDOR_CONTAINERS and v not in ('','null','None'): add('vendor',v,anchor,text); k=None
        for f in fields:
            if f=='amount' and parent_container(anchor) in LINE_CONTAINERS: continue
            if k in ALIASES[f] and v not in ('','null','None'): add(f,v,anchor,text)
        group=None
        if anchor.startswith('row:'): group=anchor.split('/col:')[0]
        elif anchor.startswith('$') and '.' in anchor: group=anchor.rsplit('.',1)[0]
        elif anchor.startswith('/') and '/' in anchor[1:]: group=anchor.rsplit('/',1)[0]
        if k in ALIASES['item'] and v not in ('','null','None'):
            fact=Fact(value=v,anchor=anchor,quote=text)
            if group is not None: groups.setdefault(group,{}).setdefault('item',[]).append(fact)
            else:
                if current is not None: raise InputError('item without quantity')
                current=fact
        elif k in ALIASES['quantity'] and v not in (None,'','null','None'):
            fact=Fact(value=v,anchor=anchor,quote=text)
            if group is not None: groups.setdefault(group,{}).setdefault('quantity',[]).append(fact)
            elif current:
                items.append(Line(item=current,quantity=fact)); current=None
            else: raise InputError('quantity without item')
        else:
            parsed=line_item_parts(text)
            if parsed and not current:
                items.append(Line(item=Fact(value=parsed[0],anchor=anchor,quote=text),quantity=Fact(value=parsed[1],anchor=anchor,quote=text)))
            elif re.search(r'\b(?:qty|quantity)\s*[:=]',text,re.I) and k not in ALIASES['quantity']:
                raise InputError('ambiguous item quantity expression')
    if current: raise InputError('item without quantity')
    pending=None
    for group,parts in groups.items():
        if set(parts)=={'item','quantity'} and all(len(values)==1 for values in parts.values()):
            items.append(Line(item=parts['item'][0],quantity=parts['quantity'][0]))
        elif set(parts)=={'item'} and len(parts['item'])==1:
            if pending: raise InputError('ambiguous structured line item')
            pending=parts['item'][0]
        elif set(parts)=={'quantity'} and len(parts['quantity'])==1 and pending is not None:
            items.append(Line(item=pending,quantity=parts['quantity'][0])); pending=None
        elif parts: raise InputError('ambiguous structured line item')
    if pending: raise InputError('ambiguous structured line item')
    result={}
    for k,fs in fields.items():
        if len({f.value for f in fs})>1: raise InputError('conflicting values: '+k)
        result[k]=fs[0] if fs else None
    return Invoice(**result,items=items)

def check_anchors(candidate,baseline):
    for key in ('invoice_id','vendor','amount','due_date'):
        a,b=getattr(candidate,key),getattr(baseline,key)
        if a is None or b is None or a.anchor!=b.anchor: raise InputError('field locator differs from independent parser')
    def locs(inv): return sorted((line.item.anchor,line.quantity.anchor) for line in inv.items)
    if locs(candidate)!=locs(baseline): raise InputError('line locator differs from independent parser')

def canonical(inv,passages):
    def check(f):
        if not f or not f.value.strip() or f.anchor not in passages or not f.quote or f.quote not in passages[f.anchor] or f.value not in f.quote:
            raise InputError('missing or unsupported field evidence')
        return f.value.strip()
    iid=check(inv.invoice_id); vendor=check(inv.vendor); amt=check(inv.amount); due=check(inv.due_date)
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,98}(?: [A-Za-z0-9][A-Za-z0-9._-]{0,98})?',iid) or len(vendor)>200: raise InputError('invalid invoice ID or vendor')
    amount=parse_money(amt)
    if amount is None or amount>Decimal('1000000000'): raise InputError('amount must be unambiguous positive USD number')
    amount=amount.quantize(Decimal('.01'))
    parsed=parse_date(due)
    if not parsed: raise InputError('missing or invalid due date')
    parsed=parsed.isoformat()
    if not inv.items or len(inv.items)>100: raise InputError('missing or oversized item list')
    items=[]
    for line in inv.items:
        item=normalize_item(check(line.item)); qty=check(line.quantity)
        if not re.fullmatch(r'-?\d{1,9}',qty) or len(item)>200: raise InputError('invalid item or quantity')
        items.append((item,int(qty)))
    return {'invoice_id':iid,'vendor':vendor,'amount':str(amount),'due_date':parsed,'items':sorted(items)}
