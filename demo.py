"""Reproducible offline demonstration; isolated ledger and known outcomes."""
import argparse,json,tempfile
from pathlib import Path
from acme.contracts import Config
from acme.workflow import Workflow

EXPECTED={'clean.txt':'paid_mock','clean.csv':'paid_mock','clean.xml':'paid_mock','clean.pdf':'paid_mock','mismatch.json':'rejected'}
def main():
    p=argparse.ArgumentParser();p.add_argument('--out');a=p.parse_args()
    root=Path(__file__).parent/'data'/'fixtures'
    with tempfile.TemporaryDirectory() as td:
        cfg=Config(invoice_root=str(root),runtime_dir=td)
        w=Workflow(cfg); results=[w.run(root/f) for f in EXPECTED]
        duplicate=w.run(root/'clean.txt');results.append(duplicate)
        checks=[r['status']==EXPECTED[r['file']] for r in results[:-1]]+[duplicate['status']=='duplicate']
        print('ACME / OFFLINE MOCK DEMO — no bank or model API calls')
        print(f'{"FILE":<20} {"STATUS":<14} {"MS":>9}  REASONS')
        for r in results: print(f'{r["file"]:<20} {r["status"]:<14} {r["elapsed_ms"]:>9.2f}  {", ".join(r["reason_codes"]) or "-"}')
        print(f'Expected dispositions: {sum(checks)}/{len(checks)}')
        report={'mode':'offline_mock','checks_passed':sum(checks),'checks_total':len(checks),'live_model_calls':0,'results':results}
        if a.out: Path(a.out).write_text(json.dumps(report,indent=2),encoding='utf-8')
        return 0 if all(checks) else 1
if __name__=='__main__': raise SystemExit(main())
