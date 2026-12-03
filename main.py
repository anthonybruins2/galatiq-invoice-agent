import argparse,json,sqlite3
from pathlib import Path
from acme.contracts import Config
from acme.workflow import Workflow

def main():
    p=argparse.ArgumentParser(description='Acme invoice processor — simulated payments only')
    g=p.add_mutually_exclusive_group(required=True); g.add_argument('--invoice_path'); g.add_argument('--batch'); g.add_argument('--revoke_source'); g.add_argument('--refresh_source')
    p.add_argument('--replacement'); p.add_argument('--effective_date')
    p.add_argument('--config',default='config.example.json'); p.add_argument('--mode',choices=['offline','grok'],default='offline')
    a=p.parse_args(); cfg=Config.model_validate_json(Path(a.config).read_text())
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
    results=[Workflow(cfg,a.mode).run(x) for x in paths]
    print(json.dumps(results if a.batch else results[0],indent=2,ensure_ascii=False))
    return 0 if all(r['status'] in ('paid_mock','duplicate','rejected') or r['reason_codes']==['high_value_manual_review'] for r in results) else 2
if __name__=='__main__': raise SystemExit(main())
