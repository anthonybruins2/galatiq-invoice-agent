"""Conservative deterministic extraction for offline fixtures and independent live corroboration."""
import re, json
from decimal import Decimal, InvalidOperation
from datetime import date, datetime
from .contracts import Fact, Line, Invoice, InputError

ALIASES={'invoice_id':{'invoiceid','invoicenumber','invoice','invoiceno','id','invoice#','invoiceref'},'vendor':{'vendor','supplier','vendorname','suppliername'},'amount':{'amount','total','totalamount','invoicetotal','amountdue','grandtotal','totaldue','totalinvoiceamount'},'due_date':{'duedate','paymentdue','due'},'item':{'item','name','product','sku','itemname','description','productname'},'quantity':{'qty','quantity','units'}}
LINE_RE=re.compile(r'\s*(?:[-*]\s*)?([\w -]+?)\s+(?:[xX×]\s*|\(?(?:qty|quantity)\s*[:=]?\s*)(-?\d+)\)?\s*',re.I)
def keynorm(s): return re.sub(r'[^a-z0-9#]','',s.lower())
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
        k,v=parse_label(text)
        if k in ('currency','currencycode') and v.upper() not in ('USD','US DOLLARS','$'): raise InputError('unsupported currency; USD only')
        for f in fields:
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
        elif k in ALIASES['quantity'] and v is not None:
            fact=Fact(value=v,anchor=anchor,quote=text)
            if group is not None: groups.setdefault(group,{}).setdefault('quantity',[]).append(fact)
            elif current:
                items.append(Line(item=current,quantity=fact)); current=None
            else: raise InputError('quantity without item')
        else:
            m=LINE_RE.fullmatch(text)
            if m and not current:
                items.append(Line(item=Fact(value=m[1].strip(),anchor=anchor,quote=text),quantity=Fact(value=m[2],anchor=anchor,quote=text)))
            elif re.search(r'\b(?:qty|quantity)\s*[:=]',text,re.I) and k not in ALIASES['quantity']:
                raise InputError('ambiguous item quantity expression')
    if current: raise InputError('item without quantity')
    for group,parts in groups.items():
        if set(parts)!={'item','quantity'} or any(len(x)!=1 for x in parts.values()): raise InputError('ambiguous structured line item')
        items.append(Line(item=parts['item'][0],quantity=parts['quantity'][0]))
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
    if not re.fullmatch(r'[\w.-]{1,100}',iid) or len(vendor)>200: raise InputError('invalid invoice ID or vendor')
    if not re.fullmatch(r'\$?\s*(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d{1,2})?',amt): raise InputError('amount must be unambiguous positive USD number')
    amount=Decimal(amt.replace('$','').replace(',','').strip()).quantize(Decimal('.01'))
    if amount<=0 or amount>Decimal('1000000000'): raise InputError('invalid amount')
    parsed=None
    for fmt in ('%Y-%m-%d','%m/%d/%Y','%B %d, %Y','%b %d, %Y'):
        try: parsed=datetime.strptime(due,fmt).date().isoformat(); break
        except ValueError: pass
    if not parsed: raise InputError('missing or invalid due date')
    if not inv.items or len(inv.items)>100: raise InputError('missing or oversized item list')
    items=[]
    for line in inv.items:
        item=check(line.item); qty=check(line.quantity)
        if not re.fullmatch(r'-?\d{1,9}',qty) or len(item)>200: raise InputError('invalid item or quantity')
        items.append((item,int(qty)))
    return {'invoice_id':iid,'vendor':vendor,'amount':str(amount),'due_date':parsed,'items':sorted(items)}
