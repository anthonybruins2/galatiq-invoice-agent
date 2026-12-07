"""Vendor-scoped obligations, revision authorization, and the simulated payment transaction.

The vendor key is a deterministic label. It is not a verified legal entity, and nothing in this module creates a vendor alias registry.
"""
import hashlib, json, os, re, sqlite3, unicodedata, uuid
from .contracts import AccessError, InputError
from .evidence import source_block_reason, stamp
from .extraction import canonical, offline_extract
from .review import inventory_requirements, mandatory_outcome

SCHEMA_VERSION='2'
_UNIT='\x1f'

def _begin(db):
    """Use a real immediate transaction even when the connection is in Python's default mode."""
    if db.in_transaction: db.commit()
    db.isolation_level=None
    db.execute('BEGIN IMMEDIATE')
# Test seam. Production leaves this empty. A hook runs after the payment checks and before the insert.
_before_commit=[]

def vendor_key(value):
    """Casefold and collapse whitespace. Punctuation and suffixes stay, so distinct labels stay distinct."""
    if not isinstance(value, str): raise InputError('missing vendor')
    text=re.sub(r'\s+', ' ', unicodedata.normalize('NFKC', value).strip().casefold())
    if not text: raise InputError('missing vendor')
    return text

def invoice_key(value):
    if not isinstance(value, str): raise InputError('missing invoice id')
    text=re.sub(r'\s+', ' ', unicodedata.normalize('NFKC', value).strip().casefold())
    if not text: raise InputError('missing invoice id')
    return text

def obligation_id(vkey, ikey):
    return hashlib.sha256(f'{vkey}{_UNIT}{ikey}'.encode()).hexdigest()

def canonical_fingerprint(invoice):
    """Line order is not material. Every item and quantity pair is kept, so a quantity change still changes the hash."""
    pairs=sorted((str(name), int(qty)) for name, qty in invoice['items'])
    body={'invoice_key':invoice_key(invoice['invoice_id']),'vendor_key':vendor_key(invoice['vendor']),'amount':str(invoice['amount']),'due_date':str(invoice['due_date']),'items':pairs}
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()

def recommended_runtime_dir():
    base=os.environ.get('LOCALAPPDATA') or os.environ.get('XDG_DATA_HOME') or os.path.join(os.path.expanduser('~'), '.local', 'share')
    return os.path.join(base, 'acme-invoice-agent', 'runtime')

def _columns(db, table):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone(): return None
    return [row[1] for row in db.execute(f'PRAGMA table_info({table})')]

def _version(db):
    columns=_columns(db, 'metadata')
    if not columns: return None
    row=db.execute("SELECT value FROM metadata WHERE key='schema_version'").fetchone()
    return row[0] if row else None

def prepare(db):
    """Open a current database. Refuse an older ledger instead of migrating it."""
    version=_version(db)
    payment_columns=_columns(db, 'payments')
    if version==SCHEMA_VERSION: return
    if version is None and payment_columns is None and _columns(db, 'seen') is None:
        _create_current(db); return
    raise InputError('This runtime database is not schema version 2. Back up the file and run main.py --migrate-schema --confirm-backup. Processing will not migrate it automatically.', codes=['schema_upgrade_required'])

_SCHEMA=('''
CREATE TABLE IF NOT EXISTS obligations (
    obligation_id TEXT PRIMARY KEY,
    vendor_key TEXT NOT NULL,
    vendor_value TEXT NOT NULL,
    invoice_key TEXT NOT NULL,
    invoice_value TEXT NOT NULL,
    fingerprint TEXT NOT NULL,
    source_id TEXT NOT NULL,
    version INTEGER NOT NULL
)''','''
CREATE TABLE IF NOT EXISTS versions (
    obligation_id TEXT NOT NULL,
    version INTEGER NOT NULL,
    fingerprint TEXT NOT NULL,
    source_id TEXT NOT NULL,
    canonical TEXT NOT NULL,
    created TEXT NOT NULL,
    PRIMARY KEY (obligation_id, version)
)''','''
CREATE TABLE IF NOT EXISTS payments (
    obligation_id TEXT PRIMARY KEY,
    invoice_id TEXT NOT NULL,
    fingerprint TEXT NOT NULL,
    payment_id TEXT NOT NULL,
    created TEXT NOT NULL,
    amount TEXT NOT NULL,
    source_id TEXT,
    vendor_key TEXT
)''','''
CREATE TABLE IF NOT EXISTS legacy_seen (
    invoice_key TEXT PRIMARY KEY,
    fingerprint TEXT NOT NULL,
    source_id TEXT NOT NULL
)''','''
CREATE TABLE IF NOT EXISTS collisions (
    collision_id TEXT PRIMARY KEY,
    invoice_key TEXT NOT NULL,
    existing_obligation_id TEXT,
    existing_vendor_key TEXT,
    existing_source_id TEXT,
    candidate_vendor_key TEXT NOT NULL,
    candidate_vendor_value TEXT NOT NULL,
    candidate_source_id TEXT NOT NULL,
    candidate_fingerprint TEXT NOT NULL,
    created TEXT NOT NULL
)''','''
CREATE TABLE IF NOT EXISTS revision_authorizations (
    authorization_id TEXT PRIMARY KEY,
    obligation_id TEXT NOT NULL,
    prior_fingerprint TEXT NOT NULL,
    proposed_fingerprint TEXT NOT NULL,
    prior_source TEXT NOT NULL,
    proposed_source TEXT NOT NULL,
    reason TEXT NOT NULL,
    created TEXT NOT NULL,
    status TEXT NOT NULL,
    UNIQUE (obligation_id, prior_source, proposed_source)
)''','CREATE INDEX IF NOT EXISTS obligations_invoice ON obligations(invoice_key)','CREATE INDEX IF NOT EXISTS collisions_invoice ON collisions(invoice_key)')

def _create_tables(db):
    for statement in _SCHEMA: db.execute(statement)
    db.execute('CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT)')

def _mark_current(db):
    db.execute("INSERT OR REPLACE INTO metadata VALUES ('schema_version', ?)", (SCHEMA_VERSION,))

def _create_current(db):
    """Create schema 2. Restore the caller's transaction mode so later reads stay grouped."""
    previous=db.isolation_level
    _begin(db)
    try:
        _create_tables(db); _mark_current(db)
        db.commit()
    except Exception:
        if db.in_transaction: db.rollback()
        raise
    finally:
        db.isolation_level=previous

def migrate_schema(db):
    """Upgrade one explicitly selected ledger. A failure restores that file's original schema.

    Run this only while no other process is writing the file. The CLI copies a consistent
    SQLite backup, including any journal or WAL pages, before it starts.
    Historical invoice ids are kept as stored. Lookup uses the current invoice-key
    normalization, and distinct historical payments that normalize together are both kept.
    """
    version=_version(db)
    if version==SCHEMA_VERSION: return {'status':'already_current','payments':_payment_count(db)}
    columns=_columns(db, 'payments')
    if columns is None or 'invoice_id' not in columns or 'obligation_id' in columns:
        raise InputError('this file is not a recognized version-1 ledger')
    seen=_columns(db, 'seen')
    legacy_payments=db.execute('SELECT invoice_id, fingerprint, payment_id, created, amount FROM payments').fetchall()
    legacy_rows=db.execute('SELECT invoice_id, fingerprint, source_id FROM seen').fetchall() if seen else []
    for invoice_id, *_rest in legacy_payments+legacy_rows: invoice_key(invoice_id)
    _begin(db)
    try:
        db.execute('ALTER TABLE payments RENAME TO payments_v1')
        if seen: db.execute('ALTER TABLE seen RENAME TO seen_v1')
        _create_tables(db)
        for invoice_id, fingerprint, payment_id, created, amount in legacy_payments:
            db.execute('INSERT INTO payments VALUES (?,?,?,?,?,?,?,?)', ('legacy:'+invoice_id, invoice_id, fingerprint, payment_id, created, amount, None, None))
        for invoice_id, fingerprint, source_id in legacy_rows:
            db.execute('INSERT INTO legacy_seen VALUES (?,?,?)', (invoice_id, fingerprint, source_id))
        copied=db.execute('SELECT payment_id, amount FROM payments').fetchall()
        if len(copied)!=len(legacy_payments) or sorted(copied)!=sorted((row[2], row[4]) for row in legacy_payments):
            raise InputError('migration did not preserve every historical payment')
        if db.execute('SELECT count(*) FROM legacy_seen').fetchone()[0]!=len(legacy_rows):
            raise InputError('migration did not preserve every historical identity record')
        _mark_current(db)
        db.commit()
    except Exception:
        if db.in_transaction: db.rollback()
        raise
    return {'status':'migrated','payments':len(legacy_payments),'legacy_seen':len(legacy_rows),'vendors_invented':0}

def _payment_count(db):
    if _columns(db, 'payments') is None: return 0
    return db.execute('SELECT count(*) FROM payments').fetchone()[0]

def _canonical_from_store(store, source_id):
    passages=store.get(source_id)
    invoice=offline_extract(passages)
    return canonical(invoice, passages)

def _diff(prior, proposed):
    changes=[]
    for field in ('invoice_id','vendor','amount','due_date','items'):
        left=prior.get(field); right=proposed.get(field)
        if field=='items':
            left=sorted((name, int(qty)) for name, qty in left)
            right=sorted((name, int(qty)) for name, qty in right)
        if left!=right: changes.append({'field':field,'prior':left,'proposed':right})
    return changes

def _obligation_for(db, invoice):
    vkey, ikey=vendor_key(invoice['vendor']), invoice_key(invoice['invoice_id'])
    return db.execute('SELECT obligation_id, vendor_key, vendor_value, invoice_key, invoice_value, fingerprint, source_id, version FROM obligations WHERE obligation_id=?', (obligation_id(vkey, ikey),)).fetchone()

def _paid(db, oid):
    return db.execute('SELECT payment_id, fingerprint, amount FROM payments WHERE obligation_id=?', (oid,)).fetchone()

def inspect_revision(db, store, prior_source, proposed_source):
    prior=_canonical_from_store(store, prior_source)
    proposed=_canonical_from_store(store, proposed_source)
    row=_obligation_for(db, prior)
    payment=_paid(db, row[0]) if row else None
    return {'operator_authentication':'local operating-system user; not an independently verified identity','prior_source':prior_source,'proposed_source':proposed_source,'prior_fingerprint':canonical_fingerprint(prior),'proposed_fingerprint':canonical_fingerprint(proposed),'vendor_key':vendor_key(prior['vendor']),'invoice_id':prior['invoice_id'],'active_fingerprint':None if not row else row[5],'active_source':None if not row else row[6],'version':None if not row else row[7],'payment_status':'none' if not payment else 'paid','payment_id':None if not payment else payment[0],'differences':_diff(prior, proposed)}

def authorize_revision(db, store, prior_source, proposed_source, reason):
    if not isinstance(reason, str) or not reason.strip() or len(reason)>500: raise InputError('an operator reason of at most 500 characters is required')
    report=inspect_revision(db, store, prior_source, proposed_source)
    if prior_source==proposed_source: raise InputError('revision sources must be different documents')
    if report['differences'] and any(item['field'] in ('invoice_id','vendor') for item in report['differences']):
        raise InputError('a vendor or invoice-id change is a collision review, not a revision authorization')
    _begin(db)
    try:
        prior=_canonical_from_store(store, prior_source)
        proposed=_canonical_from_store(store, proposed_source)
        row=_obligation_for(db, prior)
        if not row: raise InputError('no financial obligation matches the prior document')
        if row[5]!=report['prior_fingerprint'] or row[6]!=prior_source: raise InputError('the prior document is not the active version')
        if canonical_fingerprint(proposed)!=report['proposed_fingerprint']: raise InputError('the proposed document does not match the inspected fingerprint')
        if vendor_key(proposed['vendor'])!=row[1] or invoice_key(proposed['invoice_id'])!=row[3]: raise InputError('the proposed document is not the same financial obligation')
        if _paid(db, row[0]): raise InputError('a paid obligation cannot be authorized for another payment')
        existing=db.execute('SELECT authorization_id, status FROM revision_authorizations WHERE obligation_id=? AND prior_source=? AND proposed_source=?', (row[0], prior_source, proposed_source)).fetchone()
        if existing and existing[1]=='active':
            db.commit(); report['authorization_id']=existing[0]; report['status']='already_authorized'; return report
        if existing: raise InputError('that authorization is no longer active')
        aid='auth-'+uuid.uuid4().hex
        db.execute('INSERT INTO revision_authorizations VALUES (?,?,?,?,?,?,?,?,?)', (aid, row[0], report['prior_fingerprint'], report['proposed_fingerprint'], prior_source, proposed_source, reason.strip(), stamp(), 'active'))
        db.commit()
    except Exception:
        if db.in_transaction: db.rollback()
        raise
    report['authorization_id']=aid
    report['status']='authorized'
    return report

def _same_invoice_key(stored, ikey):
    if not isinstance(stored, str): return False
    try: return invoice_key(stored)==ikey
    except InputError: return False

def _legacy_hit(db, ikey):
    """Match historical ids with the current normalization. Do not require the stored text to already be normalized."""
    for (stored,) in db.execute('SELECT invoice_id FROM payments WHERE vendor_key IS NULL'):
        if _same_invoice_key(stored, ikey): return True
    if _columns(db, 'legacy_seen'):
        for (stored,) in db.execute('SELECT invoice_key FROM legacy_seen'):
            if _same_invoice_key(stored, ikey): return True
    return False

def _record(kind, **fields):
    fields['disposition']=kind
    fields['consistent']=kind=='active'
    fields['collision']=kind=='collision'
    return fields

def register(db, invoice, source_id):
    vkey, ikey=vendor_key(invoice['vendor']), invoice_key(invoice['invoice_id'])
    fp=canonical_fingerprint(invoice)
    oid=obligation_id(vkey, ikey)
    base={'obligation_id':oid,'vendor_key':vkey,'vendor_value':invoice['vendor'],'invoice_key':ikey,'invoice_value':invoice['invoice_id'],'fingerprint':fp,'source_id':source_id}
    _begin(db)
    try:
        if _legacy_hit(db, ikey):
            _collision(db, ikey, None, None, None, vkey, invoice['vendor'], source_id, fp)
            db.commit(); return _record('legacy', **base, version=None, active_fingerprint=None, payment_status='legacy')
        others=db.execute('SELECT obligation_id, vendor_key, source_id, fingerprint FROM obligations WHERE invoice_key=? AND vendor_key!=?', (ikey, vkey)).fetchall()
        if others:
            _collision(db, ikey, others[0][0], others[0][1], others[0][2], vkey, invoice['vendor'], source_id, fp)
            db.commit(); return _record('collision', **base, version=None, active_fingerprint=others[0][3], payment_status='unpaid')
        row=db.execute('SELECT fingerprint, source_id, version, vendor_value FROM obligations WHERE obligation_id=?', (oid,)).fetchone()
        if row is None:
            db.execute('INSERT INTO obligations VALUES (?,?,?,?,?,?,?,?)', (oid, vkey, invoice['vendor'], ikey, invoice['invoice_id'], fp, source_id, 1))
            db.execute('INSERT INTO versions VALUES (?,?,?,?,?,?)', (oid, 1, fp, source_id, json.dumps(invoice, default=list), stamp()))
            db.commit(); return _record('active', **base, version=1, active_fingerprint=fp, payment_status='unpaid')
        payment=_paid(db, oid)
        if row[0]==fp:
            db.commit(); return _record('active', **base, version=row[2], active_fingerprint=row[0], payment_status='paid' if payment else 'unpaid')
        if payment:
            db.commit(); return _record('revision', **base, version=row[2], active_fingerprint=row[0], payment_status='paid')
        auth=db.execute("SELECT authorization_id FROM revision_authorizations WHERE obligation_id=? AND prior_fingerprint=? AND proposed_fingerprint=? AND prior_source=? AND proposed_source=? AND status='active'", (oid, row[0], fp, row[1], source_id)).fetchone()
        db.commit()
        kind='authorized' if auth else 'revision'
        return _record(kind, **base, version=row[2], active_fingerprint=row[0], payment_status='unpaid', authorization_id=None if not auth else auth[0])
    except Exception:
        if db.in_transaction: db.rollback()
        raise

def _collision(db, ikey, existing_id, existing_vendor, existing_source, candidate_vendor, candidate_value, candidate_source, candidate_fp):
    cid=hashlib.sha256(f'{ikey}{_UNIT}{candidate_vendor}{_UNIT}{candidate_source}'.encode()).hexdigest()
    db.execute('INSERT OR IGNORE INTO collisions VALUES (?,?,?,?,?,?,?,?,?,?)', (cid, ikey, existing_id, existing_vendor, existing_source, candidate_vendor, candidate_value, candidate_source, candidate_fp, stamp()))

def apply_revision(db, invoice, source_id):
    """Make an authorized unpaid document the active version. This does not create a payment."""
    vkey, ikey=vendor_key(invoice['vendor']), invoice_key(invoice['invoice_id'])
    fp=canonical_fingerprint(invoice)
    oid=obligation_id(vkey, ikey)
    _begin(db)
    try:
        row=db.execute('SELECT fingerprint, source_id, version FROM obligations WHERE obligation_id=?', (oid,)).fetchone()
        if not row: raise InputError('no financial obligation matches this revision')
        if row[0]==fp:
            db.commit(); return {'ok':True,'fingerprint':fp,'version':row[2]}
        if _paid(db, oid):
            db.rollback(); return {'ok':False,'reason':'revision_conflict'}
        identity=db.execute('SELECT vendor_key, invoice_key FROM obligations WHERE obligation_id=?', (oid,)).fetchone()
        if not identity or identity[0]!=vkey or identity[1]!=ikey or _legacy_hit(db, ikey):
            db.rollback(); return {'ok':False,'reason':'authorization_stale'}
        if db.execute('SELECT 1 FROM collisions WHERE candidate_source_id=? OR existing_source_id=?', (source_id, row[1])).fetchone():
            db.rollback(); return {'ok':False,'reason':'identity_collision'}
        auth=db.execute("SELECT authorization_id FROM revision_authorizations WHERE obligation_id=? AND prior_fingerprint=? AND proposed_fingerprint=? AND prior_source=? AND proposed_source=? AND status='active'", (oid, row[0], fp, row[1], source_id)).fetchone()
        if not auth:
            db.rollback(); return {'ok':False,'reason':'authorization_stale'}
        if source_block_reason(db, row[1]) or source_block_reason(db, source_id):
            db.execute("UPDATE revision_authorizations SET status='stale' WHERE authorization_id=? AND status='active'", (auth[0],))
            db.commit(); return {'ok':False,'reason':'authorization_stale'}
        version=row[2]+1
        changed=db.execute('UPDATE obligations SET fingerprint=?, source_id=?, version=? WHERE obligation_id=? AND fingerprint=?', (fp, source_id, version, oid, row[0])).rowcount
        if changed!=1:
            db.rollback(); return {'ok':False,'reason':'authorization_stale'}
        db.execute('INSERT INTO versions VALUES (?,?,?,?,?,?)', (oid, version, fp, source_id, json.dumps(invoice, default=list), stamp()))
        db.execute("UPDATE revision_authorizations SET status='applied' WHERE authorization_id=?", (auth[0],))
        db.commit(); return {'ok':True,'fingerprint':fp,'version':version}
    except Exception:
        if db.in_transaction: db.rollback()
        raise

def commit_simulated_payment(db, invoice, obligation, fingerprint, source_id, expected_stock, demand, threshold, opinion_decision, critique_disposition, critique_accepted, trace):
    if opinion_decision!='approve' or critique_disposition!='approve' or critique_accepted is not True:
        return {'status':'blocked','reason':'agent_not_accepted'}
    _begin(db)
    try:
        reason=source_block_reason(db, source_id)
        if reason:
            db.rollback(); return {'status':'blocked','reason':reason}
        row=db.execute('SELECT fingerprint, vendor_key, invoice_key, source_id, version FROM obligations WHERE obligation_id=?', (obligation,)).fetchone()
        if not row or row[0]!=fingerprint or row[1]!=vendor_key(invoice['vendor']) or row[2]!=invoice_key(invoice['invoice_id']):
            db.rollback(); return {'status':'blocked','reason':'version_mismatch'}
        if db.execute('SELECT 1 FROM collisions WHERE candidate_source_id=?', (source_id,)).fetchone():
            db.rollback(); return {'status':'blocked','reason':'identity_collision'}
        if _legacy_hit(db, row[2]):
            db.rollback(); return {'status':'blocked','reason':'legacy_identity_unscoped'}
        paid=db.execute('SELECT payment_id, fingerprint FROM payments WHERE obligation_id=?', (obligation,)).fetchone()
        if paid:
            db.rollback()
            if paid[1]==fingerprint: return {'status':'already_paid','payment_id':paid[0]}
            return {'status':'blocked','reason':'revision_conflict'}
        # A revised version is authorized by its stored source, not by whichever equivalent file arrived.
        if int(row[4] or 0)>1:
            auths=db.execute("SELECT prior_source, proposed_source, prior_fingerprint, proposed_fingerprint FROM revision_authorizations WHERE obligation_id=? AND proposed_source=? AND proposed_fingerprint=? AND status='applied'", (obligation, row[3], row[0])).fetchall()
            previous=db.execute('SELECT fingerprint, source_id FROM versions WHERE obligation_id=? AND version=?', (obligation, int(row[4])-1)).fetchone()
            if len(auths)!=1 or not previous:
                db.rollback(); return {'status':'blocked','reason':'authorization_stale'}
            prior_source, proposed_source, prior_fp, proposed_fp=auths[0]
            if proposed_source!=row[3] or proposed_fp!=row[0] or prior_source!=previous[1] or prior_fp!=previous[0] or source_block_reason(db, prior_source) or source_block_reason(db, proposed_source):
                db.rollback(); return {'status':'blocked','reason':'authorization_stale'}
        for item, seen_stock in expected_stock:
            current=db.execute('SELECT stock FROM inventory WHERE item=?', (item,)).fetchone()
            actual=None if current is None else current[0]
            if actual!=seen_stock:
                db.rollback(); return {'status':'blocked','reason':'inventory_changed'}
        fresh=[]
        for item, requested in demand.items():
            current=db.execute('SELECT stock FROM inventory WHERE item=?', (item,)).fetchone()
            fresh.append({'item':item,'stock':None if current is None else current[0],'requested':requested})
        decision, _reason, _risks=mandatory_outcome(invoice, fresh, True, threshold)
        if decision!='allow':
            db.rollback(); return {'status':'blocked','reason':'policy_not_eligible'}
        for hook in tuple(_before_commit): hook()
        pid='mock-'+uuid.uuid4().hex; cid=uuid.uuid4().hex
        db.execute('INSERT INTO payments VALUES (?,?,?,?,?,?,?,?)', (obligation, invoice_key(invoice['invoice_id']), fingerprint, pid, stamp(), invoice['amount'], source_id, vendor_key(invoice['vendor'])))
        db.commit()
    except sqlite3.IntegrityError:
        if db.in_transaction: db.rollback()
        paid=db.execute('SELECT payment_id, fingerprint FROM payments WHERE obligation_id=?', (obligation,)).fetchone()
        if paid and paid[1]==fingerprint: return {'status':'already_paid','payment_id':paid[0]}
        return {'status':'blocked','reason':'payment_identity_conflict'}
    except sqlite3.OperationalError as exc:
        if db.in_transaction: db.rollback()
        if 'locked' in str(exc).lower() or 'busy' in str(exc).lower(): return {'status':'blocked','reason':'payment_contention'}
        raise
    except Exception:
        if db.in_transaction: db.rollback()
        raise
    trace('tool_completed', role='executor', tool='mock_payment', call_id=cid)
    return {'status':'simulated_success','payment_id':pid,'call_id':cid,'amount':invoice['amount']}
