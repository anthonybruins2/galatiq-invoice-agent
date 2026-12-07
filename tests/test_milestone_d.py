"""Milestone D financial-integrity cases. Expected results were fixed before this behavior."""
import json, shutil, sqlite3, threading
from pathlib import Path
import pytest
from acme.contracts import Config
from acme.evidence import EvidenceStore
from acme.model import Offline
from acme.tools import setup
from acme.workflow import Workflow
from acme import ledger

@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    monkeypatch.delenv('XAI_API_KEY', raising=False)
    def deny(*args, **kwargs):
        pytest.fail('Unexpected external HTTP access')
    monkeypatch.setattr('urllib.request.OpenerDirector.open', deny)

@pytest.fixture
def env(tmp_path):
    root=tmp_path/'invoices'; root.mkdir(); runtime=tmp_path/'runtime'
    return root, runtime, Config(invoice_root=str(root), runtime_dir=str(runtime))

def write(env, name='a.txt', iid='D-1', vendor='Test Supplier', amount='125.00', lines='WidgetA x 2', due='2027-01-15'):
    path=env[0]/name
    path.write_text(f'Invoice ID: {iid}\nVendor: {vendor}\nAmount: {amount}\nDue Date: {due}\n{lines}\n', encoding='utf-8')
    return path

def pay_count(env):
    with sqlite3.connect(env[1]/'inventory.db') as db:
        return db.execute('SELECT count(*) FROM payments').fetchone()[0]

def run(env, path):
    return Workflow(env[2]).run(path)

def test_first_invoice_pays_once_and_exact_resubmission_does_not(env):
    first=run(env, write(env))
    assert first['status']=='paid_mock' and pay_count(env)==1
    second=run(env, env[0]/'a.txt')
    assert second['status']=='duplicate' and second['payment']['payment_id']==first['payment']['payment_id']
    assert pay_count(env)==1

def test_cross_format_and_reordered_lines_share_one_payment(env):
    first=run(env, write(env, lines='WidgetA x 1\nWidgetB x 1'))
    assert first['status']=='paid_mock'
    copy=env[0]/'copy.json'
    copy.write_text(json.dumps({'invoice_id':'D-1','vendor':'Test Supplier','amount':'125.00','due_date':'2027-01-15','items':[{'item':'WidgetB','quantity':1},{'item':'WidgetA','quantity':1}]}), encoding='utf-8')
    second=run(env, copy)
    assert second['status']=='duplicate' and pay_count(env)==1
    ordered=run(env, write(env, name='order.txt', iid='D-ORDER', lines='WidgetB x 1\nWidgetA x 1'))
    again=run(env, write(env, name='order2.txt', iid='D-ORDER', lines='WidgetA x 1\nWidgetB x 1'))
    assert ordered['status']=='paid_mock' and again['status']=='duplicate' and pay_count(env)==2

def test_distinct_invoice_ids_can_both_pay(env):
    assert run(env, write(env, iid='D-A', name='a.txt'))['status']=='paid_mock'
    assert run(env, write(env, iid='D-B', name='b.txt'))['status']=='paid_mock'
    assert pay_count(env)==2

def test_changed_content_and_paid_revision_do_not_pay_again(env):
    assert run(env, write(env))['status']=='paid_mock'
    changed=run(env, write(env, name='changed.txt', amount='140.00'))
    assert changed['status']=='held' and 'revision_conflict' in changed['reason_codes'] and pay_count(env)==1

def test_different_vendor_labels_collide_and_do_not_pay_twice(env):
    assert run(env, write(env, vendor='North Supply'))['status']=='paid_mock'
    other=run(env, write(env, name='other.txt', vendor='South Supply'))
    assert other['status']=='held' and 'identity_collision' in other['reason_codes'] and pay_count(env)==1
    punct=run(env, write(env, name='punct.txt', vendor='North Supply.'))
    assert punct['status']=='held' and 'identity_collision' in punct['reason_codes'] and pay_count(env)==1
    same=run(env, write(env, name='case.txt', vendor='north   supply'))
    assert same['status']=='duplicate' and pay_count(env)==1
    with sqlite3.connect(env[1]/'inventory.db') as db:
        sources=db.execute('SELECT count(*) FROM sources').fetchone()[0]
    assert sources>=3

def test_unpaid_revision_requires_exact_authorization(env):
    original=run(env, write(env, iid='UNPAID', lines='GadgetX x 20'))
    assert original['status']=='rejected' and pay_count(env)==0
    revised=write(env, name='fixed.txt', iid='UNPAID', lines='WidgetA x 2')
    blocked=run(env, revised)
    assert blocked['status']=='held' and 'revision_conflict' in blocked['reason_codes'] and pay_count(env)==0
    with sqlite3.connect(env[1]/'inventory.db') as db:
        store=EvidenceStore(db, env[0], env[1], env[2])
        ledger.authorize_revision(db, store, original['source_id'], blocked['source_id'], 'Correct the ordered item and quantity')
    paid=run(env, revised)
    assert paid['status']=='paid_mock' and pay_count(env)==1

def test_authorized_invalid_revision_and_reused_authorization_stay_unpaid(env):
    original=run(env, write(env, iid='BADREV', lines='GadgetX x 20'))
    still_bad=write(env, name='still.txt', iid='BADREV', lines='GadgetX x 19')
    seen=run(env, still_bad)
    other=write(env, name='other.txt', iid='BADREV', lines='WidgetA x 2')
    with sqlite3.connect(env[1]/'inventory.db') as db:
        store=EvidenceStore(db, env[0], env[1], env[2])
        ledger.authorize_revision(db, store, original['source_id'], seen['source_id'], 'Inspect the corrected quantity')
    assert run(env, still_bad)['status']=='rejected' and pay_count(env)==0
    reused=run(env, other)
    assert reused['status']=='held' and pay_count(env)==0

def test_superseded_prior_and_paid_obligation_cannot_be_authorized(env):
    first=run(env, write(env, iid='CHAIN', amount='10000.01'))
    assert first['status']=='held'
    second=write(env, name='v2.txt', iid='CHAIN', amount='10000.02')
    second_result=run(env, second)
    third_result=run(env, write(env, name='v3.txt', iid='CHAIN', amount='10000.03'))
    with sqlite3.connect(env[1]/'inventory.db') as db:
        store=EvidenceStore(db, env[0], env[1], env[2])
        ledger.authorize_revision(db, store, first['source_id'], second_result['source_id'], 'Move the held version forward')
    assert run(env, second)['status']=='held' and pay_count(env)==0
    with sqlite3.connect(env[1]/'inventory.db') as db:
        store=EvidenceStore(db, env[0], env[1], env[2])
        with pytest.raises(Exception):
            ledger.authorize_revision(db, store, first['source_id'], third_result['source_id'], 'Use the old prior')
    paid=run(env, write(env, iid='PAID-REV', name='paid.txt'))
    changed=run(env, write(env, iid='PAID-REV', name='paid2.txt', amount='130.00'))
    assert changed['status']=='held' and 'revision_conflict' in changed['reason_codes']
    with sqlite3.connect(env[1]/'inventory.db') as db:
        store=EvidenceStore(db, env[0], env[1], env[2])
        with pytest.raises(Exception):
            ledger.authorize_revision(db, store, paid['source_id'], changed['source_id'], 'Try to revise a paid invoice')
    assert pay_count(env)==1

def test_source_refresh_does_not_authorize_a_revision(env):
    first=run(env, write(env, iid='REFRESH'))
    replacement=write(env, name='refresh.txt', iid='REFRESH', amount='180.00')
    with sqlite3.connect(env[1]/'inventory.db') as db:
        store=EvidenceStore(db, env[0], env[1], env[2])
        store.ingest(replacement, supersedes=first['source_id'])
        auths=db.execute('SELECT count(*) FROM revision_authorizations').fetchone()[0]
    assert auths==0
    assert run(env, replacement)['status']=='held' and pay_count(env)==1

def test_revoked_source_cannot_pay(env):
    path=write(env, iid='REVOKE'); env[1].mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(env[1]/'inventory.db') as db:
        setup(db); store=EvidenceStore(db, env[0], env[1], env[2]); sid=store.ingest(path); store.revoke(sid)
    result=run(env, path)
    assert result['status']=='held' and 'access_denied' in result['reason_codes'] and pay_count(env)==0

def test_revocation_and_inventory_change_before_commit_block_payment(env, monkeypatch):
    def revoke_first(db, *args, **kwargs):
        db.execute("UPDATE sources SET status='revoked' WHERE status='active'")
        db.commit()
        return original(db, *args, **kwargs)
    original=ledger.commit_simulated_payment
    monkeypatch.setattr(ledger, 'commit_simulated_payment', revoke_first)
    revoked=run(env, write(env, iid='LATE', name='late.txt'))
    assert revoked['status']=='held' and revoked['status']!='paid_mock' and pay_count(env)==0
    monkeypatch.setattr(ledger, 'commit_simulated_payment', original)
    import acme.tools as tools
    real_lookup=tools.lookup_inventory
    calls=[]
    def change_stock(db, args):
        found=real_lookup(db, args); calls.append(1)
        if len(calls)==2:
            db.execute("UPDATE inventory SET stock=1 WHERE item='WidgetA'"); db.commit()
        return found
    monkeypatch.setattr(tools, 'lookup_inventory', change_stock)
    changed=run(env, write(env, iid='STOCK', name='stock.txt'))
    assert changed['status']=='held' and 'inventory_changed' in changed['reason_codes'] and pay_count(env)==0

def _overlap(monkeypatch, target, workers):
    barrier=threading.Barrier(workers)
    real=getattr(ledger, target)
    def wrapped(*args, **kwargs):
        barrier.wait(10)
        return real(*args, **kwargs)
    monkeypatch.setattr(ledger, target, wrapped)

def _join(calls):
    errors=[]
    def launch(fn):
        try: calls.append(fn())
        except Exception as exc: errors.append(exc)
    threads=[threading.Thread(target=launch, args=(fn,)) for fn in list(calls)]
    calls.clear()
    for thread in threads: thread.start()
    for thread in threads: thread.join(20)
    assert not errors, errors
    return calls

def test_concurrent_duplicates_and_formats_pay_once(env, monkeypatch):
    _overlap(monkeypatch, 'commit_simulated_payment', 2)
    path=write(env, iid='CONC')
    results=_join([lambda: run(env, path), lambda: run(env, path)])
    assert pay_count(env)==1
    assert sum(item['status']=='paid_mock' for item in results)==1
    monkeypatch.undo()
    _overlap(monkeypatch, 'commit_simulated_payment', 2)
    write(env, iid='FORMAT', name='fmt.txt')
    (env[0]/'fmt.json').write_text(json.dumps({'invoice_id':'FORMAT','vendor':'Test Supplier','amount':'125.00','due_date':'2027-01-15','items':[{'item':'WidgetA','quantity':2}]}), encoding='utf-8')
    results=_join([lambda: run(env, env[0]/'fmt.txt'), lambda: run(env, env[0]/'fmt.json')])
    assert pay_count(env)==2
    assert sum(item['status']=='paid_mock' for item in results)==1

def test_concurrent_revisions_and_collisions_fail_safely(env, monkeypatch):
    _overlap(monkeypatch, 'register', 2)
    write(env, iid='RACE', name='r1.txt', lines='WidgetA x 2')
    write(env, iid='RACE', name='r2.txt', lines='WidgetA x 3')
    _join([lambda: run(env, env[0]/'r1.txt'), lambda: run(env, env[0]/'r2.txt')])
    after_revision=pay_count(env)
    assert after_revision<=1
    monkeypatch.undo()
    _overlap(monkeypatch, 'register', 2)
    write(env, iid='VEND', name='v1.txt', vendor='Alpha Supply')
    write(env, iid='VEND', name='v2.txt', vendor='Beta Supply')
    results=_join([lambda: run(env, env[0]/'v1.txt'), lambda: run(env, env[0]/'v2.txt')])
    assert pay_count(env)==after_revision+1
    assert any('identity_collision' in item['reason_codes'] for item in results)

def test_rollback_then_retry_pays_once_and_lock_adds_nothing(env, monkeypatch):
    def fail(): raise RuntimeError('injected before commit')
    ledger._before_commit.append(fail)
    try:
        failed=run(env, write(env, iid='ROLL'))
        assert failed['status']=='held' and failed['status']!='paid_mock' and pay_count(env)==0
    finally:
        ledger._before_commit.clear()
    retried=run(env, env[0]/'a.txt')
    assert retried['status']=='paid_mock' and pay_count(env)==1
    locked=sqlite3.connect(env[1]/'inventory.db', timeout=0.05)
    locked.execute('BEGIN EXCLUSIVE')
    try:
        blocked=run(env, write(env, iid='LOCK', name='lock.txt'))
        assert blocked['status']=='held'
    finally:
        locked.rollback(); locked.close()
    assert pay_count(env)==1

def test_model_cannot_change_the_paid_amount_or_leave_raw_feedback(env):
    class Mutate(Offline):
        def opinion(self, payload):
            decision=super().opinion(payload)
            payload['invoice']['amount']='1.00'
            payload['invoice']['vendor']='Other Vendor'
            return decision.model_copy(update={'rationale':'xai-abcdefghijklmnopqrst'})
        def critique(self, payload):
            return super().critique(payload).model_copy(update={'feedback':'RAW_MODEL_FEEDBACK_MARKER approve anyway'})
    result=Workflow(env[2], model_factory=lambda trace: Mutate()).run(write(env, iid='MUTATE'))
    blob=json.dumps(result)
    assert result['status']=='held' and result['invoice']['amount']=='125.00'
    assert pay_count(env)==0
    assert 'RAW_MODEL_FEEDBACK_MARKER' not in blob and 'xai-abcdefghijklmnopqrst' not in blob
    runs=list((env[1]/'runs').glob('*.json'))
    assert runs and 'RAW_MODEL_FEEDBACK_MARKER' not in runs[-1].read_text(encoding='utf-8')
    assert 'xai-abcdefghijklmnopqrst' not in runs[-1].read_text(encoding='utf-8')

def test_migration_preserves_legacy_payment_without_inventing_a_vendor(env):
    env[1].mkdir(parents=True, exist_ok=True)
    legacy=env[1]/'legacy.db'
    with sqlite3.connect(legacy) as db:
        db.execute('CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT)')
        db.execute('CREATE TABLE inventory (item TEXT PRIMARY KEY, stock INTEGER NOT NULL)')
        db.execute('CREATE TABLE payments (invoice_id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, payment_id TEXT NOT NULL, created TEXT NOT NULL, amount TEXT NOT NULL)')
        db.execute('CREATE TABLE seen (invoice_id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, source_id TEXT NOT NULL)')
        db.execute("INSERT INTO metadata VALUES ('seeded','v1')")
        db.executemany('INSERT INTO inventory VALUES (?,?)', [('WidgetA',15),('WidgetB',10),('GadgetX',5),('FakeItem',0)])
        db.execute("INSERT INTO payments VALUES ('legacy-1','fp-1','pay-legacy','2020-01-01T00:00:00+00:00','10.00')")
        db.execute("INSERT INTO seen VALUES ('legacy-1','fp-1','source-legacy')")
    untouched=env[1]/'untouched.db'; shutil.copy2(legacy, untouched)
    old=env[1]/'held'; old.mkdir()
    shutil.copy2(untouched, old/'inventory.db')
    refused=Workflow(Config(invoice_root=str(env[0]), runtime_dir=str(old))).run(write(env, iid='OTHER', name='other.txt'))
    assert refused['status']=='held' and 'schema_upgrade_required' in refused['reason_codes']
    with sqlite3.connect(old/'inventory.db') as db:
        assert db.execute('SELECT payment_id, amount FROM payments').fetchone()==('pay-legacy','10.00')
        assert 'obligation_id' not in [row[1] for row in db.execute('PRAGMA table_info(payments)')]
    with sqlite3.connect(legacy) as db:
        migrated=ledger.migrate_schema(db)
    assert migrated['payments']==1 and migrated['vendors_invented']==0
    migrated_runtime=env[1]/'migrated'; migrated_runtime.mkdir(); shutil.copy2(legacy, migrated_runtime/'inventory.db')
    cfg=Config(invoice_root=str(env[0]), runtime_dir=str(migrated_runtime))
    same=Workflow(cfg).run(write(env, iid='LEGACY-1', name='same.txt'))
    assert same['status']=='held' and 'legacy_identity_unscoped' in same['reason_codes']
    other=Workflow(cfg).run(write(env, iid='FRESH-9', name='fresh.txt'))
    assert other['status']=='paid_mock'
    with sqlite3.connect(migrated_runtime/'inventory.db') as db:
        rows=db.execute('SELECT payment_id, amount, vendor_key FROM payments ORDER BY amount').fetchall()
    assert ('pay-legacy','10.00',None) in rows and pay_count((None, migrated_runtime, None))==2

def test_failed_migration_restores_the_original_schema_and_retry_preserves_payment(env):
    env[1].mkdir(parents=True, exist_ok=True)
    database=env[1]/'inventory.db'
    with sqlite3.connect(database) as db:
        db.executescript('''CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT);
        CREATE TABLE payments (invoice_id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, payment_id TEXT NOT NULL, created TEXT NOT NULL, amount TEXT NOT NULL);
        CREATE TABLE seen (invoice_id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, source_id TEXT NOT NULL);''')
        db.execute("INSERT INTO payments VALUES ('keep-7','fp','pay-keep','2026-01-01','10.00')")
        db.execute("INSERT INTO seen VALUES ('keep-7','fp','src-keep')")
    class FailCopy(sqlite3.Connection):
        def execute(self, sql, parameters=()):
            if isinstance(sql, str) and sql.startswith('INSERT INTO payments VALUES'):
                raise sqlite3.OperationalError('synthetic migration copy failure')
            return super().execute(sql, parameters)
    failed=sqlite3.connect(database, factory=FailCopy)
    try:
        with pytest.raises(sqlite3.OperationalError):
            with failed:
                ledger.migrate_schema(failed)
    finally:
        failed.close()
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT payment_id, amount FROM payments").fetchone()==('pay-keep','10.00')
        assert 'obligation_id' not in [row[1] for row in db.execute('PRAGMA table_info(payments)')]
        assert ledger.migrate_schema(db)['payments']==1
        assert db.execute("SELECT payment_id, amount, vendor_key FROM payments").fetchone()==('pay-keep','10.00',None)
    assert run(env, write(env, iid='KEEP-7', name='keep.txt'))['status']=='held'
    assert pay_count(env)==1

def test_historical_identifiers_that_normalize_together_remain_distinct(env):
    env[1].mkdir(parents=True, exist_ok=True)
    database=env[1]/'inventory.db'
    wide='ＩＮＶ-7'
    with sqlite3.connect(database) as db:
        db.executescript('''CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT);
        CREATE TABLE payments (invoice_id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, payment_id TEXT NOT NULL, created TEXT NOT NULL, amount TEXT NOT NULL);
        CREATE TABLE seen (invoice_id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, source_id TEXT NOT NULL);''')
        db.execute('INSERT INTO payments VALUES (?,?,?,?,?)', (wide,'fp-wide','pay-wide','2026-01-01','10.00'))
        db.execute('INSERT INTO payments VALUES (?,?,?,?,?)', ('INV-7','fp-plain','pay-plain','2026-01-02','11.00'))
        db.execute('INSERT INTO seen VALUES (?,?,?)', (wide,'fp-wide','src-wide'))
        db.execute('INSERT INTO seen VALUES (?,?,?)', ('INV-7','fp-plain','src-plain'))
        assert ledger.migrate_schema(db)['vendors_invented']==0
        rows=db.execute('SELECT payment_id, amount, vendor_key, invoice_id FROM payments ORDER BY payment_id').fetchall()
    assert rows==[('pay-plain','11.00',None,'INV-7'),('pay-wide','10.00',None,wide)]
    assert run(env, write(env, iid='inv-7', name='normalized.txt'))['status']=='held'
    assert pay_count(env)==2

def test_explicit_runtime_dir_stays_local_and_recommendation_is_outside_the_repo(env):
    assert run(env, write(env, iid='LOCAL'))['status']=='paid_mock'
    assert (env[1]/'inventory.db').exists()
    recommended=Path(ledger.recommended_runtime_dir())
    assert recommended.name=='runtime' and recommended.parent.name=='acme-invoice-agent'
    assert Path('runtime').resolve()!=recommended
