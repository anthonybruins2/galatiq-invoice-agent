"""Scoped function registry and atomic simulated payment ledger."""
import json, hashlib, sqlite3, uuid, time
from .contracts import Lookup, Stock, AccessError, InputError
from .evidence import stamp
SEED={'WidgetA':15,'WidgetB':10,'GadgetX':5,'FakeItem':0}

def setup(db):
    db.execute('CREATE TABLE IF NOT EXISTS inventory (item TEXT PRIMARY KEY, stock INTEGER NOT NULL CHECK(stock>=0))')
    db.execute('CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT)')
    db.execute('CREATE TABLE IF NOT EXISTS payments (invoice_id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, payment_id TEXT NOT NULL, created TEXT NOT NULL, amount TEXT NOT NULL)')
    db.execute('CREATE TABLE IF NOT EXISTS seen (invoice_id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, source_id TEXT NOT NULL)')
    with db:
        if not db.execute("SELECT 1 FROM metadata WHERE key='seeded'").fetchone():
            db.executemany('INSERT OR IGNORE INTO inventory VALUES (?,?)',SEED.items())
            db.execute("INSERT INTO metadata VALUES ('seeded','v1')")

def fingerprint(invoice): return hashlib.sha256(json.dumps(invoice,sort_keys=True).encode()).hexdigest()

def lookup_inventory(db,args):
    records=[]
    for name in args.items:
        row=db.execute('SELECT stock FROM inventory WHERE item=?',(name,)).fetchone()
        records.append(Stock(item=name,stock=row[0] if row else None,source='sqlite:inventory/item='+name))
    return records

class Registry:
    def __init__(self,db,trace):
        self.db=db; self.trace=trace
        self.specs={'lookup_inventory':('validation',Lookup,lookup_inventory)}
        self.used=set()
    def execute(self,role,name,raw,call_id,allowed_items):
        if not isinstance(call_id,str) or not call_id or call_id in self.used: raise AccessError('invalid or repeated tool call ID')
        if name not in self.specs or self.specs[name][0]!=role: raise AccessError('tool not permitted')
        _,schema,handler=self.specs[name]
        try: args=schema.model_validate(raw)
        except Exception: raise InputError('invalid tool arguments') from None
        if len(args.items)!=len(set(args.items)) or set(args.items)!=set(allowed_items): raise AccessError('tool scope or coverage violation')
        self.used.add(call_id)
        for attempt in range(2):
            try: result=[Stock.model_validate(x) for x in handler(self.db,args)]; break
            except sqlite3.OperationalError as e:
                if attempt or 'locked' not in str(e).lower(): raise
                self.trace('recovery',procedure='retry_read_once',call_id=call_id); time.sleep(.05)
        if {x.item for x in result}!=set(allowed_items) or len(result)!=len(allowed_items) or any(x.stock is not None and x.stock<0 for x in result): raise InputError('invalid tool result')
        self.trace('tool_completed',role=role,tool=name,call_id=call_id,record_count=len(result))
        return result

def identity(db,invoice,sid):
    fp=fingerprint(invoice); iid=invoice['invoice_id'].casefold()
    with db:
        db.execute('INSERT OR IGNORE INTO seen VALUES (?,?,?)',(iid,fp,sid))
        row=db.execute('SELECT fingerprint FROM seen WHERE invoice_id=?',(iid,)).fetchone()
    return iid,fp,row[0]==fp

def mock_payment(db,invoice,iid,fp,authorized,trace):
    if authorized is not True: raise AccessError('payment gate closed')
    # Atomic unique key; no external banking connection exists.
    pid='mock-'+uuid.uuid4().hex; cid=uuid.uuid4().hex
    with db:
        row=db.execute('SELECT fingerprint,payment_id FROM payments WHERE invoice_id=?',(iid,)).fetchone()
        if row:
            if row[0]!=fp: raise AccessError('payment identity conflict')
            return {'status':'already_paid','payment_id':row[1]}
        db.execute('INSERT INTO payments VALUES (?,?,?,?,?)',(iid,fp,pid,stamp(),invoice['amount']))
    trace('tool_completed',role='executor',tool='mock_payment',call_id=cid)
    return {'status':'simulated_success','payment_id':pid,'call_id':cid}
