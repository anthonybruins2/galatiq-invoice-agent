# ACME Invoice Intelligence

The local screen calls `Workflow.run`. It does not calculate a separate financial decision, and it does not record a payment except through that workflow.

## Install and launch

From the repository root:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
.\.venv\Scripts\python.exe -m streamlit run streamlit_app.py
```

Streamlit 1.68.0 is the pinned direct dependency. The earlier direct pins are unchanged.

## Offline demonstration

Offline Demonstration is selected when the screen opens. Upload one or more TXT, CSV, XML, JSON, or PDF invoices. The synthetic files in `data/fixtures` are suitable. Processing starts only at Process Invoices. The result line shows `offline_mock`. A second Process Invoices click for an already paid obligation shows a duplicate receipt. The ledger count under the batch stays at one payment.

Set Runtime directory to a new folder, for example `%LOCALAPPDATA%\acme-invoice-agent\runtime\interface`, before the first process if you do not want to use the repository `runtime` folder.

## Grok Live

Create a private config from `config.example.json`, set `allow_external_evidence` to true, and point `runtime_dir` at a new ledger. Put that path in Config file. In the same terminal that launches Streamlit, set `XAI_API_KEY` without printing it, as in the CLI instructions. Select Grok Live, select the acknowledgment, then Process Invoices. The result mode is `grok_live` when that adapter runs. If the key or the config does not authorize the call, the invoice is held with `model_failure`. The screen does not switch that run to offline. Remove the environment variable when you are finished. Do not put the key in the config file or in an upload.

## Reading a result

The batch panel counts only the current Process Invoices action. New simulated payment amount includes `paid_mock` results only. The persistent ledger panel is the authoritative payment total and is labeled separately. A duplicate shows the original invoice amount and a newly paid amount of $0.00.

Overview shows the readable disposition beside the machine status, the USD display amount, and the reason explanation. Evidence counts every recorded field instance, including each line. A field is verified only when the workflow status says so. The full source hash is in an expander. The table shows a shortened identifier so the hash does not hide the quotation. Inventory shows requested quantity, available quantity, the difference, and the workflow validation status, with the SQLite source and tool call in an expander. Agent Decisions summarizes each role and keeps the structured record in an expander. An executed rejection is a completed decision. Execution Metrics keeps application time separate from provider latency, tokens, and cost. Payment or Exception states that no real funds moved. The identity block is the pre-payment snapshot, not the ledger status.

Offline provider measurements read Unavailable. They are not shown as zero. Rejected, held, and duplicate amounts are not savings.

## Live interface acceptance

The 7 December 2026 batch under `milestone-f-live-20261207-011304-011` did not pass. Leave that ledger unchanged. The next attempt needs a new directory and an empty payments table before Process Invoices.

```powershell
Set-Location 'C:\Users\abrui\OneDrive\Desktop\Galatiq\Technical Assessment Materials\acme-invoice-agent'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$root = Join-Path $env:LOCALAPPDATA "acme-invoice-agent\runtime\milestone-f-live-$stamp"
$ledger = Join-Path $root 'ledger'
New-Item -ItemType Directory -Force -Path $ledger | Out-Null
$cfg = Get-Content -Raw .\config.example.json | ConvertFrom-Json
$cfg.runtime_dir = $ledger
$cfg.invoice_root = (Resolve-Path .\data).Path
$cfg | Add-Member -NotePropertyName allow_external_evidence -NotePropertyValue $true -Force
$config = Join-Path $root 'milestone-f-live.json'
$utf8 = New-Object System.Text.UTF8Encoding $false
[System.IO.File]::WriteAllText($config, ($cfg | ConvertTo-Json), $utf8)
if (Test-Path (Join-Path $ledger 'inventory.db')) { throw 'The new ledger already contains a database.' }
Write-Output "Config: $config"
Write-Output "Ledger: $ledger"
$secret = Read-Host 'xAI API key' -AsSecureString
$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
try { $env:XAI_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr) } finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }
.\.venv\Scripts\python.exe -m streamlit run streamlit_app.py
```

In the browser:

1. Set Config file to the printed config path and Runtime directory to the printed ledger path.
2. Select Grok Live.
3. Select the data-sharing acknowledgment. Processing before that acknowledgment does not run and does not switch to offline.
4. Upload only `data/fixtures/clean.txt` and `data/fixtures/mismatch.json`. Confirm the screen still says processing has not started.
5. Choose Process Invoices once.

If a provider call fails, read the HTTP status and category on the invoice. Stop there. Authentication means check the local key. Billing means resolve the account restriction. Rate limit means wait, then decide on one later retry. Provider unavailable may be transient. Unknown means the status was not available, so do not treat it as one of those causes. Do not start another billable batch until that status is understood.

Record, for each invoice, the mode, disposition, verified field coverage, inventory requested and available quantities, approval decision, verifier acceptance and disposition, correction count, provider response count, provider latency, tokens, cost ticks, and application processing time. Record the receipt identifier and then query the ledger:

```powershell
.\.venv\Scripts\python.exe -c "import sqlite3; db=sqlite3.connect(r'$ledger\inventory.db'); print(db.execute('select invoice_id, amount, payment_id from payments').fetchall())"
```

Stop the application with Ctrl+C in the launch terminal, then clear the credential:

```powershell
Remove-Item Env:XAI_API_KEY
```

Expected result when both extractions verify and the review pairs accept the facts: `clean.txt` is `grok_live` / `paid_mock` for $125.00, and `mismatch.json` is `grok_live` / `rejected` with `stock_mismatch` and no payment. The ledger has one row. Provider measurements should be present when the provider returned them. A partial total means at least one model call has no recorded usage. If a provider response is unsupported, that invoice stays `held` and unpaid. Do not treat an offline rerun as this acceptance.

The earlier procedure that pointed at `milestone-f-live` is retired. Do not reuse `interface-acceptance-01`, a Milestone E ledger, or `milestone-f-live-20261207-011304-011`.

## Export

Download JSON for the evidence, inventory, role, stage, and metric record. Download CSV for one row per invoice. The batch summary JSON and CSV use the same totals as the dashboard, with the ledger count and amount labeled separately. Unavailable provider measurements are the word `unavailable`, not zero. Displayed amounts use a dollar sign. Exported invoice amounts keep the original workflow string. Exports do not include the API key.

## Limitations

Offline browser acceptance and the later live retest are recorded in `docs/evaluation.md`. Milestone F is accepted for that synthetic scope. The first live interface batch failed, its HTTP status was not retained, and the successful retest does not explain that failure. The screen does not evaluate the original twenty assessment invoices. It does not authorize revisions, revoke sources, or migrate a ledger. Those commands stay on the CLI. There is no authenticated operator beyond the local operating-system user. Payments remain simulated.

## Extension

Add a parser in `PARSERS`, a tool in `Registry`, or a model adapter with `extract`, `lookup_request`, `lookup_complete`, `opinion`, and `critique`. The screen will show whatever `Workflow.run` returns. Do not add a payment control to the screen that bypasses `acme/ledger.py`.
