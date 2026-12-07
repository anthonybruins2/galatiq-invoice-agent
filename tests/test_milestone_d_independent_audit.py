"""Independent D audit. Synthetic local data only; no network."""
import json
import sqlite3
from pathlib import Path
import pytest
from acme import ledger
from acme.contracts import Config
from acme.evidence import EvidenceStore
from acme.model import Offline
from acme.workflow import Workflow

@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    monkeypatch.delenv('XAI_API_KEY', raising=False)
    def deny(*args, **kwargs):
        pytest.fail('Unexpected network call')
    monkeypatch.setattr('urllib.request.OpenerDirector.open', deny)

@pytest.fixture
def env(tmp_path):
    root=tmp_path/'invoices'; root.mkdir()
    runtime=tmp_path/'runtime'; runtime.mkdir()
    return root, runtime, Config(invoice_root=str(root),runtime_dir=str(runtime))

def write(env, name='a.txt', iid='AUD-D', lines='WidgetA x 2'):
    path=env[0]/name
    path.write_text(f'Invoice ID: {iid}\nVendor: Test Supplier\nAmount: 125.00\nDue Date: 2027-01-15\n{lines}\n',encoding='utf-8')
    return path

def run(env,path,model=None):
    return Workflow(env[2],model_factory=(lambda trace:model) if model else None).run(path)

def count(env):
    with sqlite3.connect(env[1]/'inventory.db') as db:
        return db.execute('SELECT count(*) FROM payments').fetchone()[0]

@pytest.mark.parametrize('field,value',[('scope','foreign:invoice'),('effective','2099-01-01')])
def test_late_source_eligibility_change_blocks_payment(env,monkeypatch,field,value):
    original=ledger.commit_simulated_payment
    def change(db,*args,**kwargs):
        db.execute(f'UPDATE sources SET {field}=?',(value,)); db.commit()
        return original(db,*args,**kwargs)
    monkeypatch.setattr(ledger,'commit_simulated_payment',change)
    result=run(env,write(env))
    assert result['status']=='held' and count(env)==0, result

def test_authorization_does_not_survive_revocation_of_prior_source(env):
    first=run(env,write(env,lines='GadgetX x 20'))
    revised=write(env,name='fixed.txt')
    held=run(env,revised)
    assert first['status']=='rejected' and held['status']=='held'
    with sqlite3.connect(env[1]/'inventory.db') as db:
        store=EvidenceStore(db,env[0],env[1],env[2])
        ledger.authorize_revision(db,store,first['source_id'],held['source_id'],'Correct ordered item')
        store.revoke(first['source_id'])
    result=run(env,revised)
    assert result['status']=='held' and count(env)==0, result

def make_legacy(db,iid):
    db.executescript('''CREATE TABLE metadata (key TEXT PRIMARY KEY,value TEXT);
    CREATE TABLE payments (invoice_id TEXT PRIMARY KEY,fingerprint TEXT NOT NULL,payment_id TEXT NOT NULL,created TEXT NOT NULL,amount TEXT NOT NULL);
    CREATE TABLE seen (invoice_id TEXT PRIMARY KEY,fingerprint TEXT NOT NULL,source_id TEXT NOT NULL);''')
    db.execute('INSERT INTO payments VALUES (?,?,?,?,?)',(iid,'fp','legacy-payment','2026-01-01','125.00'))
    db.execute('INSERT INTO seen VALUES (?,?,?)',(iid,'fp','legacy-source'))
    db.commit()

def test_migration_preserves_duplicate_protection_under_new_normalization(env):
    with sqlite3.connect(env[1]/'inventory.db') as db:
        make_legacy(db,'ａｕｄ-d')
        ledger.migrate_schema(db)
    result=run(env,write(env,iid='AUD-D'))
    assert result['status']=='held' and count(env)==1, result

def test_failed_migration_cannot_mark_empty_ledger_current(env):
    class FailCopy(sqlite3.Connection):
        def execute(self,sql,parameters=()):
            if sql.startswith('INSERT INTO payments VALUES'):
                raise sqlite3.OperationalError('synthetic migration copy failure')
            return super().execute(sql,parameters)
    database=env[1]/'inventory.db'
    with sqlite3.connect(database) as db:
        make_legacy(db,'aud-d')
    db=sqlite3.connect(database,factory=FailCopy)
    try:
        with pytest.raises(sqlite3.OperationalError):
            with db:
                ledger.migrate_schema(db)
    finally: db.close()
    result=run(env,write(env))
    assert result['status']=='held', result
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT count(*) FROM payments WHERE payment_id='legacy-payment'").fetchone()[0]==1

def test_secret_in_structured_review_fields_not_returned(env):
    marker='xai-syntheticABCDEFGHIJKLMNOP'
    class Leaky(Offline):
        def opinion(self,payload):
            return super().opinion(payload).model_copy(update={'unresolved':[marker]})
    result=run(env,write(env),Leaky())
    assert result['status']=='held' and count(env)==0
    assert marker not in json.dumps(result), result

def test_rollback_after_insert_before_commit(env,monkeypatch):
    original=sqlite3.connect
    seen=[]
    class FailCommit(sqlite3.Connection):
        def commit(self):
            if self.in_transaction and self.execute("SELECT count(*) FROM sqlite_master WHERE name='payments'").fetchone()[0] and self.execute('SELECT count(*) FROM payments').fetchone()[0]:
                seen.append(True)
                raise sqlite3.OperationalError('synthetic post-insert commit failure')
            return super().commit()
    def connect(*args,**kwargs): return original(*args,**kwargs,factory=FailCommit)
    monkeypatch.setattr(sqlite3,'connect',connect)
    result=run(env,write(env))
    monkeypatch.setattr(sqlite3,'connect',original)
    assert seen and result['status']=='held' and count(env)==0, result
    assert run(env,env[0]/'a.txt')['status']=='paid_mock' and count(env)==1
