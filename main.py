import argparse,json,sqlite3
from pathlib import Path
from acme.contracts import Config
from acme.workflow import Workflow

def main():
    p=argparse.ArgumentParser(description='Acme invoice processor — simulated payments only')
    g=p.add_mutually_exclusive_group(required=True); g.add_argument('--invoice_path'); g.add_argument('--batch'); g.add_argument('--revoke_source'); g.add_argument('--refresh_source'); g.add_argument('--inspect_revision',action='store_true'); g.add_argument('--authorize_revision',action='store_true'); g.add_argument('--migrate_schema',action='store_true')
    p.add_argument('--replacement'); p.add_argument('--effective_date'); p.add_argument('--prior_source'); p.add_argument('--proposed_source'); p.add_argument('--reason'); p.add_argument('--confirm_backup',action='store_true')
    p.add_argument('--config',default='config.example.json'); p.add_argument('--mode',choices=['offline','grok'],default='offline')
    a=p.parse_args(); cfg=Config.model_validate_json(Path(a.config).read_text())
    if a.inspect_revision or a.authorize_revision or a.migrate_schema:
        return _operate(a, cfg)
    if a.revoke_source or a.refresh_source:
        from acme.evidence import EvidenceStore
        from acme.tools import setup
        from acme.contracts import InputError,AccessError
        runtime=Path(cfg.runtime_dir); runtime.mkdir(parents=True,exist_ok=True)
        try:
            with sqlite3.connect(runtime/'inventory.db') as db:
                setup(db); store=EvidenceStore(db,cfg.invoice_root,runtime,cfg)
                if a.revoke_source:
                    store.revoke(a.revoke_source); result={'status':'revoked','source_id':a.revoke_source}
                else:
                    if not a.replacement: p.error('--refresh_source requires --replacement')
                    sid=store.ingest(a.replacement,supersedes=a.refresh_source,effective=a.effective_date)
                    result={'status':'refreshed','source_id':sid,'superseded':a.refresh_source}
            print(json.dumps(result,indent=2));return 0
        except (InputError,AccessError) as e:
            print(json.dumps({'status':'held','error':str(e)},indent=2));return 2
    if a.invoice_path: paths=[Path(a.invoice_path)]
    else: paths=sorted(x for x in Path(a.batch).iterdir() if x.is_file())
    workflow=Workflow(cfg,a.mode)
    results=[workflow.run(x) for x in paths]
    print(json.dumps(results if a.batch else results[0],indent=2,ensure_ascii=False))
    return 0 if all(r['status'] in ('paid_mock','duplicate','rejected') or r['reason_codes']==['high_value_manual_review'] for r in results) else 2
def _backup_database(source, dest):
    """Consistent SQLite backup, including WAL pages. Stop other writers before migrating."""
    origin=sqlite3.connect(source)
    try:
        origin.execute('PRAGMA wal_checkpoint(FULL)')
        copy=sqlite3.connect(dest)
        try: origin.backup(copy)
        finally: copy.close()
    finally: origin.close()

def _operate(a, cfg):
    import sqlite3
    from acme.evidence import EvidenceStore
    from acme.tools import setup
    from acme.contracts import InputError, AccessError
    from acme import ledger
    runtime=Path(cfg.runtime_dir); runtime.mkdir(parents=True,exist_ok=True)
    database=runtime/'inventory.db'
    try:
        if a.migrate_schema:
            if not a.confirm_backup: raise InputError('migration requires --confirm-backup after you have copied the runtime database')
            if not database.exists(): raise InputError('no runtime database exists at the configured runtime_dir')
            from acme.evidence import stamp
            backup=runtime/('inventory-backup-'+stamp().replace(':','-').replace('+','')+'.db')
            _backup_database(database, backup)
            with sqlite3.connect(database) as db:
                migrated=ledger.migrate_schema(db)
            print(json.dumps({**migrated,'backup':backup.name},indent=2)); return 0
        if not a.prior_source or not a.proposed_source: raise InputError('revision inspection requires --prior-source and --proposed-source')
        with sqlite3.connect(database) as db:
            setup(db); store=EvidenceStore(db,cfg.invoice_root,runtime,cfg)
            if a.inspect_revision: report=ledger.inspect_revision(db,store,a.prior_source,a.proposed_source)
            else: report=ledger.authorize_revision(db,store,a.prior_source,a.proposed_source,a.reason or '')
        print(json.dumps(report,indent=2,default=list)); return 0
    except (InputError, AccessError) as exc:
        print(json.dumps({'status':'held','error':str(exc)},indent=2)); return 2

if __name__=='__main__': raise SystemExit(main())
