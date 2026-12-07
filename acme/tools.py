"""Scoped function registry. Financial identity and payment live in acme.ledger."""
import sqlite3, time
from .contracts import Lookup, Stock, AccessError, InputError
from .ledger import canonical_fingerprint, prepare
SEED={'WidgetA':15,'WidgetB':10,'GadgetX':5,'FakeItem':0}

def setup(db):
    db.execute('CREATE TABLE IF NOT EXISTS inventory (item TEXT PRIMARY KEY, stock INTEGER NOT NULL CHECK(stock>=0))')
    db.execute('CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT)')
    prepare(db)
    with db:
        if not db.execute("SELECT 1 FROM metadata WHERE key='seeded'").fetchone():
            db.executemany('INSERT OR IGNORE INTO inventory VALUES (?,?)', SEED.items())
            db.execute("INSERT INTO metadata VALUES ('seeded','v1')")

def fingerprint(invoice): return canonical_fingerprint(invoice)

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
    from .ledger import register
    record=register(db,invoice,sid)
    return record['obligation_id'], record['fingerprint'], bool(record['consistent'] and not record['collision'])

def mock_payment(db,invoice,iid,fp,authorized,trace):
    if authorized is not True: raise AccessError('payment gate closed')
    raise AccessError('payment is only created by the application ledger transaction')
