# Milestone H evaluation plan

The local tools are `scripts/prepare_original_dataset.ps1` and `scripts/heldout_eval.py`. A frozen human key is required before `evaluate` will process a file. The initial offline run and the accepted corrective offline run are recorded in `docs/evaluation.md`. This checkpoint's `evaluate` command remains offline.

## Operator commands

Obtain the documents locally. This copies bytes and does not print their contents:

```powershell
Set-Location 'C:\Users\abrui\OneDrive\Desktop\Galatiq\Technical Assessment Materials\acme-invoice-agent'
.\scripts\prepare_original_dataset.ps1
$record = Join-Path $env:LOCALAPPDATA 'acme-invoice-agent\runtime\original-dataset-source.json'
.\.venv\Scripts\python.exe scripts\heldout_eval.py manifest --invoice-dir data\invoices --source-record $record --output (Join-Path $env:LOCALAPPDATA 'acme-invoice-agent\runtime\original-dataset-manifest.json')
.\.venv\Scripts\python.exe scripts\heldout_eval.py worksheet --invoice-dir data\invoices --output (Join-Path $env:LOCALAPPDATA 'acme-invoice-agent\runtime\ground-truth-review.json') --text-dir (Join-Path $env:LOCALAPPDATA 'acme-invoice-agent\runtime\ground-truth-text')
```

Read the local text files and complete `ground-truth-review.json`. Leave a field null when the document does not establish it. The official validation phrases are already filled and are not payment instructions. Set `key_id`, set `frozen` to true, and save the file. Do not copy an application result into the key.

Run the offline evaluation only after that save:

```powershell
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$runtime = Join-Path $env:LOCALAPPDATA "acme-invoice-agent\runtime\milestone-h-initial-$stamp"
.\.venv\Scripts\python.exe scripts\heldout_eval.py evaluate --invoice-dir data\invoices --key (Join-Path $env:LOCALAPPDATA 'acme-invoice-agent\runtime\ground-truth-review.json') --runtime $runtime
```

Keep that runtime directory. It is the initial score. A later run needs a new directory and must be labeled as a post-evaluation correction. Do not point a live run at this ledger.

A later live evaluation uses the same documents, sorted order, frozen key, inventory seed, and a new empty runtime. `evaluate-live` does nothing until `--authorize-live-transmission` is present. That flag is a separate approval to send the public assessment documents. The command uses the genuine Grok workflow, does not fall back to offline, and scores the key only after each result returns.

```powershell
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$runtime = Join-Path $env:LOCALAPPDATA "acme-invoice-agent\runtime\milestone-h-live-$stamp"
.\.venv\Scripts\python.exe scripts\heldout_eval.py evaluate-live --invoice-dir data\invoices --key (Join-Path $env:LOCALAPPDATA 'acme-invoice-agent\runtime\ground-truth-review-FROZEN.json') --runtime $runtime --authorize-live-transmission
```

Set `XAI_API_KEY` in that terminal before the command. Do not print the key. Do not reuse an earlier runtime. Provider token totals, latency, and cost stay null when a returned meter is missing. Cost that is present is provider-reported ticks divided by 10,000,000,000. No token-price estimate is added.

The first live run used `milestone-h-live-20261207-092222-102` and is preserved. A later corrective live run needs a new runtime, the same frozen key, and the label `post-evaluation-corrective`. Do not start it until that transmission is separately authorized:

```powershell
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$runtime = Join-Path $env:LOCALAPPDATA "acme-invoice-agent\runtime\milestone-h-live-corrective-$stamp"
.\.venv\Scripts\python.exe scripts\heldout_eval.py evaluate-live --invoice-dir data\invoices --key (Join-Path $env:LOCALAPPDATA 'acme-invoice-agent\runtime\ground-truth-review-FROZEN.json') --runtime $runtime --label post-evaluation-corrective --authorize-live-transmission
```

The second live run used `milestone-h-live-corrective-20261207-115300-789` and is preserved. A later paced run needs another new runtime. The numeric flags below are local scheduling parameters, not verified xAI account quotas. The token window stays unset until a reliable account limit is available. Zero does not claim a provider quota. `--min-interval-seconds 6` spaces requests. `--max-requests-per-window 10` is a local cap for a 60-second window. `--backoff-seconds 30` and `--backoff-cap-seconds 60` apply only when HTTP 429 arrives without a usable `Retry-After` header. A valid Retry-After above 600 seconds is not shortened into that backoff; the affected document is held. The provider timeout stays 30 seconds and the document deadline stays 180 seconds. Do not run this command until that transmission is separately authorized.

```powershell
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$runtime = Join-Path $env:LOCALAPPDATA "acme-invoice-agent\runtime\milestone-h-live-paced-$stamp"
.\.venv\Scripts\python.exe scripts\heldout_eval.py evaluate-live --invoice-dir data\invoices --key (Join-Path $env:LOCALAPPDATA 'acme-invoice-agent\runtime\ground-truth-review-FROZEN.json') --runtime $runtime --label post-evaluation-corrective --min-interval-seconds 6 --max-requests-per-window 10 --request-window-seconds 60 --max-tokens-per-window 0 --token-window-seconds 60 --backoff-seconds 30 --backoff-cap-seconds 60 --authorize-live-transmission
```


Do not run this plan until the operator authorizes it. Do not send the original files to a provider in the first run. Do not modify the files. Do not add a test or branch that names an original invoice id or its expected disposition.

## Dataset

The authoritative set is `data/invoices` in `https://github.com/galatiq-ai/galatiq-case-invoices`. It is not present in this checkout. The local destination is `data/invoices/` inside this repository. Before reading any file, confirm these 20 names and byte sizes. A size mismatch stops the run.

| File | Bytes | Base id |
|---|---:|---|
| `invoice_1001.txt` | 273 | 1001 |
| `invoice_1002.txt` | 148 | 1002 |
| `invoice_1003.txt` | 279 | 1003 |
| `invoice_1004.json` | 487 | 1004 |
| `invoice_1004_revised.json` | 641 | 1004 |
| `invoice_1005.json` | 560 | 1005 |
| `invoice_1006.csv` | 249 | 1006 |
| `invoice_1007.csv` | 358 | 1007 |
| `invoice_1008.txt` | 453 | 1008 |
| `invoice_1009.json` | 409 | 1009 |
| `invoice_1010.txt` | 816 | 1010 |
| `invoice_1011.pdf` | 1479 | 1011 |
| `invoice_1011.txt` | 546 | 1011 |
| `invoice_1012.pdf` | 1435 | 1012 |
| `invoice_1012.txt` | 777 | 1012 |
| `invoice_1013.json` | 1125 | 1013 |
| `invoice_1013.pdf` | 1876 | 1013 |
| `invoice_1014.xml` | 721 | 1014 |
| `invoice_1015.csv` | 377 | 1015 |
| `invoice_1016.json` | 584 | 1016 |

That is 20 files and 16 base identifiers. `invoice_1004_revised.json` is a second file for 1004. The pairs for 1011, 1012, and 1013 are alternate representations. Whether they are the same obligation is a content decision made after an independent reading, not a decision made from the filename.

## Ground truth

The README validation table is the only official outcome key, and it is partial:

| Official scenario | Named invoices | Official validation outcome |
|---|---|---|
| Within stock | INV-1001, INV-1004, INV-1006 | Passes validation |
| Quantity above stock | INV-1002, 20 GadgetX against stock 5 | Stock mismatch |
| Zero stock or suspicious | INV-1003, FakeItem | Out of stock or suspicious |
| Unknown item | INV-1008 and INV-1016 | Unknown item |
| Invalid quantity | INV-1009 | Data-integrity failure |

A validation pass is not automatically a payment. The $10,000 scrutiny rule, missing evidence, and identity conflicts can still hold a file. The table does not give vendors, amounts, dates, or line items. Files not named in the table have unknown expected outcomes until a person reads them.

Before the application runs, write `docs/evidence/milestone_h_key.json` from that independent reading. Each row has the filename, source hash, invoice id, vendor, amount, due date, items and quantities, and the expected disposition. Leave a field blank when the document does not support it. Do not fill a blank from the application output. Do not count a blank as correct.

Inventory and policy used for the key are the official seed and the stated rules: WidgetA 15, WidgetB 10, GadgetX 5, FakeItem 0; unknown, zero stock, quantity above stock, and nonpositive quantity fail validation; an amount above $10,000 requires additional scrutiny. USD and the stated date formats are application assumptions and must be marked as assumptions when the document uses something else.

## First run

Use a new directory, for example `%LOCALAPPDATA%\acme-invoice-agent\runtime\milestone-h-initial`. Confirm `inventory.db` is absent. Process the files in sorted filename order with the offline mode:

```powershell
.\.venv\Scripts\python.exe main.py --batch data/invoices --config <fresh-offline-config>
```

Copy the results, the run files, and the ledger query to `docs/evidence/milestone_h_initial/` before changing any code. That copy is the initial score.

A later live run, if separately authorized, uses a second empty ledger. It is not a replacement for the offline score. Label every row `offline_mock` or `grok_live`.

## How to score a file

One evaluation row is one file. A second table rolls files into obligations only after the key says the vendor, invoice id, and content are the same obligation. An alternate format of a paid obligation should not create a second payment. A revised file is judged from its content. The filename containing "revised" is not evidence. A paid obligation cannot be paid again. An unpaid change is a hold unless the key says the operator authorized that exact replacement.

A hold is correct only when the key says hold, or when the key says the required evidence is missing or conflicting. A hold is not correct merely because no payment occurred. A rejected amount is not a saving.

## Rates

Each rate uses only rows whose key has the needed expected value. The denominator is that count. The numerator is the count of matches. Rows with no expected value are unknown and are reported separately. They are not in the numerator or the denominator.

| Measure | Numerator | Denominator |
|---|---|---|
| Extraction completion | Files whose workflow produced an invoice id, vendor, amount, due date, and at least one item | 20 files |
| Field accuracy | Fields equal to the key | Key fields that are present. A blank key field is excluded |
| Evidence coverage | Verified required field instances on files the key marks payable | Required field instances on those payable files |
| Disposition accuracy | Files whose status matches the key | Files whose key names a disposition |
| Correct payments | Files the key marks payable and the ledger paid once for the right amount | Files the key marks payable |
| Correct rejections | Files the key marks rejected and the run rejected for the named reason | Files the key marks rejected |
| Correct holds | Files the key marks held and the run held | Files the key marks held |
| Correct duplicates | Files the key marks as an already represented obligation and the run did not add a payment | Those files |
| False approval | Files paid although the key does not mark them payable | All 20 files, reported as a count |
| False rejection | Files rejected although the key marks them payable or held | Files the key marks payable or held |
| Unexpected hold | Files held although the key names a payment or rejection | Files the key marks payable or rejected |
| Incorrect or extra payment | Payment rows that the key does not authorize, including a second payment for one obligation | Payment rows, and separately the obligation count |
| Inventory accuracy | Items whose pass or fail matches the key and the seed | Key line items |
| Agent agreement | Files where approval and critique support the same final disposition | Files where both roles completed |
| Correction frequency | Review corrections, reported as a count and as corrections per completed file | Completed files. This is not an accuracy rate |
| Provider or application failure | Files with `model_failure` or `internal_failure` | 20 files, reported as a count |

Latency, tokens, and cost are sums and averages of the recorded values. A file with no provider usage is excluded from the provider average and listed as unavailable. It is not zero. Application time includes every file that recorded it. The ledger reconciliation states the payment count, the amount, and whether each receipt is one of the authorized obligations.

## Per-invoice table

Use these columns: file, bytes, source hash, base id, key disposition, application mode, application status, reason codes, payment id, field matches, field denominator, evidence verified, evidence denominator, inventory result, approval, critique, corrections, application milliseconds, provider milliseconds, tokens, cost ticks, failure, and match. The match cell is yes, no, or unknown.

The aggregate states the rates above, the unknown count, the ledger total, and this sentence: the initial score is the score before any correction.

## Business framework

Complete this after the initial score exists. Keep the three layers separate.

The official baseline is the README background: $2 million a year, a 30 percent error rate, and five-day delays. Those figures are the case, not a measurement of this prototype.

The measured layer for the accepted live interface batch is an average application time of 19.734285 seconds, an average recorded API cost of $0.030823, 12 of 12 verified material field instances, 2 of 2 matching dispositions, and 0 incorrect simulated payments. The denominator for each of those rates is the two synthetic invoices. This is not production accuracy, a cost saving, or a representative processing time.

An illustrative projection may later multiply a measured unit cost by an assumed invoice volume. The volume, the human review time, and any implementation cost must be labeled as assumptions. No projected saving is valid until the original-invoice disposition accuracy and the false-payment count are known. Rejected amounts are not savings.

## OCR and unsupported data

The first run will show whether a file produces no text or an unsupported currency. Do not claim that any original file has that problem before the authorized reading. A scanned page with no extractable text holds under the current parser. That behavior is a known limit of the application, not a finding about the dataset.
