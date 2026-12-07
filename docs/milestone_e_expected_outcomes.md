# Milestone E expected outcomes

These rows were written before any Milestone E live request. They use two existing synthetic fixtures and a new ledger. They are not measured provider results. A mocked transport that emits `provider_response_received` is not this evidence.

The workflow uses `grok-4.7` through the existing `Grok` adapter and `POST https://api.x.ai/v1/responses`. `--mode grok` does not substitute `Offline`. If the key is missing, the config does not authorize external evidence, or the provider call fails, the invoice stays `held` with `model_failure` and no payment.

Inventory for these fixtures is the seed: WidgetA 15, WidgetB 10, GadgetX 5, FakeItem 0. The application, not the model, applies stock and payment rules.

| Fixture | Verified facts if extraction succeeds | Required business result | Payments in the fresh ledger |
|---|---|---|---|
| `data/fixtures/clean.txt` | DEMO-001, Example Supplier, 125.00, due 2027-01-15, WidgetA quantity 2 | `paid_mock` when Grok's extraction verifies and approval plus critique both accept. One correction is allowed. | 1 |
| `data/fixtures/mismatch.json` | DEMO-002, Example Supplier, 500.00, due 2027-01-15, GadgetX quantity 20 | `rejected` with `stock_mismatch` when extraction verifies and the review pair accepts that rejection. Quantity 20 is above stock 5. A model approval cannot pay it. The first live pair was fact-matching and was held only because the critique cited a rule outside the allowlist; that citation no longer blocks the rejection. An unsupported approval of the same stock failure still holds and stays unpaid. | still 1; this invoice adds none |

Both results must have `mode` `grok_live`. Each successful model call records `provider_transmission_attempted` and `provider_response_received` with a provider response id, `elapsed_ms`, and the numeric usage fields the provider returned: `input_tokens`, `output_tokens`, `total_tokens`, and `cost_in_usd_ticks` when present. A clean agreement is five model calls: extraction, inventory tool request, tool continuation, approval, and critique. A single correction can add calls, up to the configured maximum of eight. The trace must include `retrieval_coverage` with `complete` true, one `lookup_inventory` request and completion with the same call id, `tool_result_delivered`, and the approval and critique handoffs.

`clean.txt` is a simulated payment only. `mismatch.json` must leave `payment` null. Summing `cost_in_usd_ticks` and dividing by 10,000,000,000 is the provider-reported dollar figure when those ticks are present. Do not invent a cost when the field is absent. The workflow trace does not record the `x-zero-data-retention` header; the 4 December connectivity probe remains the only measurement of that header, and it was false. This run must not change the account retention setting.

A provider or schema failure on either invoice is a recorded blocker, not an offline pass. Do not point this config at an existing ledger, the repository `runtime` directory, or `data/invoices`.

## Second-run commands

Use a new ledger. The first ledger already contains the DEMO-001 payment, so repeating `clean.txt` there would be a duplicate rather than a new payment. Do not send another request until these commands are the ones you intend to run.

```powershell
Set-Location 'C:\Users\abrui\OneDrive\Desktop\Galatiq\Technical Assessment Materials\acme-invoice-agent'
$ledger = Join-Path $env:LOCALAPPDATA 'acme-invoice-agent\runtime\milestone-e-2'
$private = Split-Path (Split-Path $ledger)
New-Item -ItemType Directory -Force -Path $ledger | Out-Null
$cfg = Get-Content -Raw .\config.example.json | ConvertFrom-Json
$cfg.runtime_dir = $ledger
$cfg.invoice_root = (Resolve-Path .\data).Path
$cfg | Add-Member -NotePropertyName allow_external_evidence -NotePropertyValue $true -Force
$config = Join-Path $private 'milestone-e-2.json'
$utf8 = New-Object System.Text.UTF8Encoding $false
[System.IO.File]::WriteAllText($config, ($cfg | ConvertTo-Json), $utf8)
$secret = Read-Host 'xAI API key' -AsSecureString
$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
try { $env:XAI_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr) } finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }
$out = Join-Path $private 'milestone-e-2-results'
New-Item -ItemType Directory -Force -Path $out | Out-Null
.\.venv\Scripts\python.exe main.py --mode grok --config $config --invoice_path data/fixtures/clean.txt | Out-File -Encoding utf8 (Join-Path $out 'clean.json')
Write-Output "clean exit $LASTEXITCODE"
.\.venv\Scripts\python.exe main.py --mode grok --config $config --invoice_path data/fixtures/mismatch.json | Out-File -Encoding utf8 (Join-Path $out 'mismatch.json')
Write-Output "mismatch exit $LASTEXITCODE"
Remove-Item Env:XAI_API_KEY
.\.venv\Scripts\python.exe -c "import json,sqlite3,pathlib; root=pathlib.Path(r'$out'); db=sqlite3.connect(pathlib.Path(r'$ledger')/'inventory.db'); print('payments', db.execute('select invoice_id, amount, payment_id from payments').fetchall());
for name in ('clean.json','mismatch.json'):
 data=json.loads((root/name).read_text(encoding='utf-8-sig')); events=data.get('trace') or []; usage=[e.get('usage') or {} for e in events if e.get('event')=='provider_response_received']; fe=data.get('field_evidence') or {}; fields={k:(v.get('value') if isinstance(v, dict) else None) for k,v in fe.items()}; print(name, data.get('mode'), data.get('status'), data.get('reason_codes'), data.get('policy_outcome'), 'fields', fields, 'inventory', data.get('inventory'), 'approval', {k:(data.get('approval') or {}).get(k) for k in ('decision','reason_code','evidence_ids','rule_refs','stock_claims','amount_claim')}, 'critique', {k:(data.get('critique') or {}).get(k) for k in ('accepted','disposition','issue_code','evidence_ids','rule_refs','discrepancies')}, 'corrections', data.get('correction_count'), 'provider_responses', len(usage), 'elapsed_ms', sum(e.get('elapsed_ms') or 0 for e in events if e.get('event')=='provider_response_received'), 'tokens', sum(u.get('total_tokens') or 0 for u in usage), 'cost_ticks', sum(u.get('cost_in_usd_ticks') or 0 for u in usage))"
```

Expected second run, if extraction verifies: `clean.txt` is `paid_mock` with one payment and full evidence coverage; `mismatch.json` is `rejected` with `stock_mismatch` and no second payment. A provider failure stays `held` and unpaid. Do not rerun either invoice in offline mode and treat that as this result.

The operator executed that second run. The inspected result files and ledger are recorded in `docs/evaluation.md`. Milestone E is accepted for those two synthetic invoices. The first-run numbers and the citation defect remain in that record. Original assessment invoices remain unevaluated.

## First-run commands

These commands produced the recorded first run. Do not run them again for the acceptance decision. The operator's actual ledger directory was `milestone-e-20261206-225820-343`, and its result files are the inspected evidence.

```powershell
Set-Location 'C:\Users\abrui\OneDrive\Desktop\Galatiq\Technical Assessment Materials\acme-invoice-agent'
$ledger = Join-Path $env:LOCALAPPDATA 'acme-invoice-agent\runtime\milestone-e'
$private = Split-Path $ledger
New-Item -ItemType Directory -Force -Path $ledger | Out-Null
$cfg = Get-Content -Raw .\config.example.json | ConvertFrom-Json
$cfg.runtime_dir = $ledger
$cfg.invoice_root = (Resolve-Path .\data).Path
$cfg | Add-Member -NotePropertyName allow_external_evidence -NotePropertyValue $true -Force
$config = Join-Path $private 'milestone-e.json'
$utf8 = New-Object System.Text.UTF8Encoding $false
[System.IO.File]::WriteAllText($config, ($cfg | ConvertTo-Json), $utf8)
$secret = Read-Host 'xAI API key' -AsSecureString
$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
try { $env:XAI_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr) } finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }
$out = Join-Path $private 'milestone-e-results'
New-Item -ItemType Directory -Force -Path $out | Out-Null
.\.venv\Scripts\python.exe main.py --mode grok --config $config --invoice_path data/fixtures/clean.txt | Out-File -Encoding utf8 (Join-Path $out 'clean.json')
Write-Output "clean exit $LASTEXITCODE"
.\.venv\Scripts\python.exe main.py --mode grok --config $config --invoice_path data/fixtures/mismatch.json | Out-File -Encoding utf8 (Join-Path $out 'mismatch.json')
Write-Output "mismatch exit $LASTEXITCODE"
Remove-Item Env:XAI_API_KEY
.\.venv\Scripts\python.exe -c "import json,sqlite3,pathlib; root=pathlib.Path(r'$out'); db=sqlite3.connect(pathlib.Path(r'$ledger')/'inventory.db'); rows=db.execute('select invoice_id, amount, payment_id from payments').fetchall(); print('payments', rows);
for name in ('clean.json','mismatch.json'):
 p=root/name; data=json.loads(p.read_text(encoding='utf-8-sig')); events=data.get('trace') or []; usage=[e.get('usage') or {} for e in events if e.get('event')=='provider_response_received']; print(name, data.get('mode'), data.get('status'), data.get('reason_codes'), data.get('payment'), 'model_calls', data.get('model_calls'), 'provider_responses', len(usage), 'elapsed_ms', sum(e.get('elapsed_ms') or 0 for e in events if e.get('event')=='provider_response_received'), 'tokens', sum(u.get('total_tokens') or 0 for u in usage), 'cost_ticks', sum(u.get('cost_in_usd_ticks') or 0 for u in usage))"
```

`paid_mock` and `rejected` exit 0. A hold exits 2. Keep the JSON files local; they contain the synthetic invoice fields and the trace, not the API key.
