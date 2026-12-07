# Acme Invoice Agent

A local Python prototype that reads an invoice, checks it against a SQLite inventory, asks an approval role and an independent critique role for a recommendation, and either records a simulated payment or a documented rejection or hold.

The application owns routing, tool execution, financial policy, and payment. A model recommendation cannot authorize a payment by itself. Every payment in this repository is simulated.

The accepted functional checkpoint is `fcaece49482c82ea2fd425f82a24aa7cc1f4719f` on `development`.

## Start here

The case describes a $2 million annual loss, a 30 percent error rate, and five-day delays. Those figures are the business prompt. This prototype does not claim to have removed them.

The working solution extracts an invoice, checks SQLite stock, obtains an approval recommendation and an independent critique, and records a simulated payment or a documented rejection or hold. The application, not the model, authorizes payment.

On the twenty public case invoices, the operator's live website session recorded:

- 20/20 financial dispositions matched the operator-approved reference.
- 17/20 complete extractions.
- 17/19 complete inventory validations, plus 2/2 partial inventory findings.
- All eight official validation examples addressed, including the two partial findings.
- Seven simulated payments totaling $36,300.00, with zero incorrect payments and zero additional duplicate payments.
- 87 successful provider responses and zero provider failures.
- $0.484174 recorded API cost.
- 26.55 seconds average document processing time.
- 259 passing regression tests at the accepted checkpoint.

The invoice set is the known public case. The $36,300.00 ledger is simulated. It is not money transferred and it is not business savings.

Run the offline demonstration with no API key:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
.\.venv\Scripts\python.exe demo.py
.\.venv\Scripts\python.exe main.py --invoice_path=data/fixtures/clean.txt
.\.venv\Scripts\python.exe -m streamlit run streamlit_app.py
```

`demo.py` should report 6 of 6. Leave the website on **Offline Demonstration**. The longer install notes, the pinned invoice checkout, and the optional Grok Live procedure are in sections 17 through 21.

Further reading:

- [Architecture](docs/architecture.md)
- [Reviewer demonstration](docs/reviewer_demonstration.md)
- [Measured website results](docs/public_evaluation.md)
- [Business impact](docs/business_impact.md)
- [Requirement matrix](docs/submission_matrix.md)
- [Evaluation history](docs/evaluation.md)

Those documents are the engineering record:

- The opening and the requirement matrix state the operational problem and the checks the prototype has to meet.
- The architecture keeps model recommendations separate from evidence checks, SQLite inventory, financial policy, and the simulated ledger.
- Extraction, approval, and critique return structured outputs. The application retrieves the source passages and runs the inventory query.
- Duplicate detection, revision holds, and the payment gate are the financial controls.
- The evaluation history retains the unsuccessful runs and the accepted website measurement.
- The CLI, the Streamlit application, and the install commands above are the reproducible path.
- The business-impact note keeps measured results separate from illustrative projections.

## 1. Project overview

Acme's staff receive invoices as text, PDF, CSV, JSON, and XML. This prototype ingests those files, extracts the invoice id, vendor, amount, line items, quantities, and due date, validates stock, and records a simulated outcome. Offline mode runs with no API key. Grok Live uses `grok-4.7` through the xAI Responses API and does not fall back to offline.

## 2. Business problem

The case states that manual invoice handling is associated with a $2 million annual loss, a 30 percent error rate, and five-day delays. Those figures are the assessment's business case. This prototype does not measure or eliminate them. What it measures is accuracy, time, token use, and recorded API cost on the supplied invoices. See [docs/business_impact.md](docs/business_impact.md).

## 3. Solution and key capabilities

- Evidence-linked extraction for TXT, PDF, CSV, JSON, and XML.
- Local retrieval of the original passages. Inventory values come from exact SQL.
- Structured extraction, approval, and critique outputs.
- One bounded extraction repeat and one bounded review correction.
- A deterministic policy for unknown items, zero stock, excess quantity, nonpositive quantity, amounts above $10,000, unsupported currency, duplicates, and unauthorized revisions.
- A simulated ledger with one payment row per obligation.
- Partial inventory findings when an invoice is incomplete, without creating a payment.
- A Streamlit screen on the same workflow, with filename ordering and the loaded execution settings.

## 4. Architecture

```mermaid
flowchart TD
  cli[CLI main.py] --> workflow[Workflow]
  ui[Streamlit] --> uploads[Sorted uploads and one scheduler]
  uploads --> workflow
  workflow --> retrieve[Local evidence retrieval]
  retrieve --> extract[Extraction role]
  extract --> verify[Field verification]
  verify --> inventory[SQLite lookup_inventory]
  inventory --> approve[Approval role]
  approve --> critique[Critique role]
  critique -->|one correction| approve
  critique --> policy[Application policy gate]
  policy --> ledger[Simulated payment ledger]
  verify -->|incomplete source| partial[Partial stock findings]
  partial --> hold[Hold and no payment]
```

The extraction, approval, and critique steps are the model roles in Grok Live. Field verification, SQL inventory, the policy gate, and the ledger write are application code. [docs/architecture.md](docs/architecture.md) explains the boundaries.

## 5. Multi-agent workflow

`acme/workflow.py` runs one invoice at a time and one batch on one workflow instance.

1. Ingestion stores the original bytes and proposes fields from the retrieved passages.
2. Validation requests `lookup_inventory` and receives the SQLite rows.
3. Approval recommends a disposition from the verified facts, inventory, and policy text.
4. Critique reviews that recommendation independently.
5. The application computes the mandatory outcome and is the only writer of a simulated payment.

Offline mode uses a labeled `offline_mock` substitute for the model roles. It is not Grok.

## 6. Retrieval and evidence grounding

Each document is stored by its SHA-256. Passages keep locators such as a text line, PDF page and line, CSV cell, JSON path, or XML path. A small invoice is retrieved whole. A quote is accepted only when it occurs in the cited passage and the value occurs in that quote. The amount must be the invoice amount, the vendor must be the supplier, the date must be the due date, and each quantity must belong to its item. Conflicts hold. This is lexical retrieval over the stored document, not a vector index.

## 7. SQLite inventory and tool calling

`acme/tools.py` creates `inventory(item, stock)` and seeds WidgetA 15, WidgetB 10, GadgetX 5, and FakeItem 0. `lookup_inventory` selects those rows by exact item name. The model may request the tool. The application executes it. `mock_payment` is not a model tool. Stock is not decremented.

## 8. Structured model outputs

`acme/contracts.py` defines the configuration and the extraction, approval, and critique schemas. Invalid model output is a model failure and the invoice stays held. Live mode does not replace that failure with the offline substitute.

## 9. Independent approval and critique

Approval and critique each see the verified invoice, inventory rows, evidence identifiers, and policy text. They do not receive an expected verdict. Payment requires the application to allow payment, approval to approve, and critique to accept that approval. A model may recommend a more conservative hold. It cannot turn a mandatory rejection into a payment.

## 10. Bounded self-correction

The extraction role may be repeated once after a field-verification failure. The approval and critique pair may be repeated once with an application-written correction. The final website session recorded two extraction repeats and zero review corrections.

## 11. Deterministic financial decision gate

`acme/review.py` computes the mandatory outcome with `Decimal` amounts. Unknown items, zero stock, quantity above stock, and nonpositive quantity reject when validation is complete. Missing evidence, conflicts, and an unsupported currency hold. An amount above $10,000 holds. An amount of exactly $10,000 uses the ordinary rules. A relative date such as "yesterday" is not converted into an absolute date.

## 12. Simulated payment ledger

`acme/ledger.py` inserts one payment inside `BEGIN IMMEDIATE` under a unique obligation constraint. The receipt is a simulated identifier. The final website ledger contains seven rows totaling $36,300.00. Rejected, held, and duplicate amounts are not payments and are not savings.

## 13. Duplicate and material revision handling

The same vendor and invoice id with the same canonical content returns the existing receipt. A cross-format copy does the same. Changed content for an unpaid obligation holds until an operator authorizes that exact source pair. A paid obligation is not paid again. A different vendor on the same invoice id is held for review and is not merged automatically.

## 14. Partial validation and exception handling

When required fields cannot be established, the application still reports item and quantity facts that the source itself supports, looks those items up in SQLite, and labels the result partial. INV-1003 shows FakeItem quantity 100 against stock 0, with the due date unresolved. INV-1009 shows WidgetA quantity -5 against stock 15, with vendor, amount, and due date unresolved. Both stay held. Partial validation is not a completed validation and does not authorize payment.

## 15. Shared provider pacing and recovery

One `RequestScheduler` serves the whole batch. The accepted website session used a 6-second minimum interval, 10 requests per 60 seconds, an unset token cap, a 30-second initial backoff, and a 60-second backoff cap. A usable `Retry-After` is honored. A wait beyond the supported budget holds the document instead of sending early. Transient transport failures get one bounded retry. Authentication and billing failures do not. These settings are operator controls, not a verified account quota.

## 16. Repository structure

| Path | Role |
|---|---|
| `main.py` | CLI |
| `streamlit_app.py` | Local website |
| `demo.py` | Six-file offline demonstration |
| `acme/` | Workflow, evidence, models, tools, ledger, and pacing |
| `config.example.json` | Sample configuration with no secrets |
| `data/fixtures/` | Synthetic demo invoices |
| `tests/` | Regression suite |
| `docs/` | Architecture, evaluation, business impact, and reviewer instructions |
| `requirements.txt` | Direct package pins |
| `requirements.lock.txt` | Full environment used for the accepted Windows run |

`data/invoices/` is gitignored. The twenty public case files are obtained separately.

`AGENTS.md` and `.cursor/rules/acme-invoice.mdc` are historical development instructions. They record the V1 offline baseline and the milestone sequence used while the application was built. The accepted implementation is commit `fcaece49482c82ea2fd425f82a24aa7cc1f4719f` on `development`. Tag `v1.0-offline-baseline` and `main` remain at `af954ca8f40bf08399e43315092b8eabba2fbe61`. Running the application uses this README, the public repository, and the commands below.

## 17. Prerequisites and installation

The accepted Windows run used Python 3.14.10, SQLite 3.50.4, pydantic 2.14.4, pypdf 6.21.4, defusedxml 0.7.1, pytest 9.2.0, and streamlit 1.68.0.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
.\.venv\Scripts\python.exe -m pip check
```

On macOS or Linux, create the virtual environment with `python3 -m venv .venv` and call `.venv/bin/python`. If the lock file does not match that platform, install `requirements.txt` and then confirm `pip check`.

The original invoices are public at [galatiq-ai/galatiq-case-invoices](https://github.com/galatiq-ai/galatiq-case-invoices), revision `2f150152b962ccd24b35e515e56b04f673d410bc`.

```powershell
git clone https://github.com/galatiq-ai/galatiq-case-invoices.git $env:TEMP\galatiq-case-invoices
git -C $env:TEMP\galatiq-case-invoices checkout 2f150152b962ccd24b35e515e56b04f673d410bc
New-Item -ItemType Directory -Force data\invoices | Out-Null
Copy-Item $env:TEMP\galatiq-case-invoices\data\invoices\* data\invoices\
```

Run the commands from the repository root. A reviewer can reproduce execution from this public repository, the pinned assessment invoices, and, for Grok Live, their own authorized credentials. Offline mode needs no API key. Exact formal scoring against the original evaluation reference requires the privately preserved reference. That file is not in this repository. The published measurements are in section 24 and in [docs/public_evaluation.md](docs/public_evaluation.md).

`scripts/prepare_original_dataset.ps1` clones the repository tip. Use the checkout above when the measured revision is required.

## 18. Credential-free offline quickstart

```powershell
.\.venv\Scripts\python.exe demo.py
.\.venv\Scripts\python.exe main.py --invoice_path=data/fixtures/clean.txt
.\.venv\Scripts\python.exe -m streamlit run streamlit_app.py
```

Leave the website on **Offline Demonstration**. The example configuration has `allow_external_evidence` set to false and contains no API key. `demo.py` expects 6 of 6 outcomes: four simulated payments, one stock-mismatch rejection, and one duplicate receipt.

## 19. Required CLI usage

```powershell
.\.venv\Scripts\python.exe main.py --invoice_path=data/fixtures/clean.txt
.\.venv\Scripts\python.exe main.py --batch data/invoices
```

Batch mode sorts filenames and uses one workflow. `--mode grok` sends documents only when the selected configuration sets `allow_external_evidence` to true and `XAI_API_KEY` is present in that terminal. A live failure stays held.

## 20. Genuine Grok Live configuration

Create the private file with the application model so Windows paths and decimals serialize correctly. Do not put the API key in the file.

```powershell
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$env:ACME_WEBSITE_RUNTIME = Join-Path $env:LOCALAPPDATA "acme-invoice-agent\runtime\reviewer-live-$stamp"
$env:ACME_WEBSITE_CONFIG = Join-Path $env:LOCALAPPDATA "acme-invoice-agent\runtime\reviewer-live-$stamp.json"
@'
from acme.contracts import Config
from pathlib import Path
import os
example = Config.model_validate_json(Path("config.example.json").read_text(encoding="utf-8"))
updated = example.model_copy(update={
    "runtime_dir": os.environ["ACME_WEBSITE_RUNTIME"],
    "model": "grok-4.7",
    "allow_external_evidence": True,
    "min_request_interval_seconds": 6,
    "max_requests_per_window": 10,
    "request_window_seconds": 60,
    "max_tokens_per_window": 0,
    "token_window_seconds": 60,
    "rate_limit_backoff_seconds": 30,
    "rate_limit_backoff_cap_seconds": 60,
    "timeout_seconds": 30,
    "run_deadline_seconds": 180,
    "max_model_calls": 8,
    "high_value_threshold": "10000.00",
})
payload = updated.model_dump_json(indent=2)
Config.model_validate_json(payload)
Path(os.environ["ACME_WEBSITE_CONFIG"]).write_text(payload + "\n", encoding="utf-8")
print("CONFIG_PATH=" + os.environ["ACME_WEBSITE_CONFIG"])
print("RUNTIME_PATH=" + os.environ["ACME_WEBSITE_RUNTIME"])
'@ | Set-Content -Encoding utf8 "$env:TEMP\write_reviewer_config.py"
.\.venv\Scripts\python.exe "$env:TEMP\write_reviewer_config.py"
```

In the same terminal, set the key without printing it, then start the website:

```powershell
$secure = Read-Host -AsSecureString "XAI API key"
$pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try { $env:XAI_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer) }
finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer) }
Remove-Variable secure, pointer
.\.venv\Scripts\python.exe -m streamlit run streamlit_app.py
```

Paste the printed configuration path into **Config file**. Leave **Runtime directory** blank. Choose **Grok Live** and select the acknowledgment. The effective-configuration panel should show external evidence authorized, offline fallback disabled, and the pacing values above. Token budget should read `unset`.

## 21. Streamlit website launch

Offline:

```powershell
.\.venv\Scripts\python.exe -m streamlit run streamlit_app.py
```

Upload one or more invoices, read the filename order, and choose **Process Invoices** once. The screen states that payments are simulated. A second run of a paid invoice returns the existing receipt.

The walkthrough of the twenty case invoices is [docs/reviewer_demonstration.md](docs/reviewer_demonstration.md).

## 22. Representative examples

| Example | What the application does |
|---|---|
| Synthetic `clean.txt` | Simulated payment for WidgetA within stock |
| Synthetic `mismatch.json` | Rejection because requested quantity exceeds stock |
| INV-1001 | Complete evidence and a simulated payment |
| INV-1002 | Rejection for a stock mismatch |
| INV-1003 | Partial zero-stock finding for FakeItem and a hold |
| INV-1008 | Rejection for an unknown item |
| INV-1009 | Partial negative-quantity finding and a hold |
| Revised INV-1004 | Hold because the changed content was not authorized |
| INV-1011 and INV-1012 text copies | Duplicate receipts and no second payment |
| INV-1014 | Hold for an unsupported currency |

The case README's validation table is an inventory example, not an official payment answer key. The comparison reference used for scoring was prepared with AI assistance and approved by the operator.

## 23. Regression testing

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe demo.py
```

The accepted checkpoint recorded 259 passing tests and a 6 of 6 demonstration. A passing suite is not a claim that every future invoice will be handled correctly.

## 24. Final live website evaluation

The operator ran all twenty original invoices once through the Streamlit interface in Grok Live. Scoring then read the saved website results and the ledger. It did not run the agents again.

| Result | Measured value |
|---|---|
| Mode and model | `grok_live`, `grok-4.7` |
| Dispositions | 20/20 |
| Payments, rejections, holds, duplicates | 7, 7, 4, 2 |
| Incorrect payments | 0 |
| Simulated ledger | $36,300.00 |
| Complete extraction | 17/20 |
| Material field groups | 85/97, with 85/85 populated groups correct |
| Evidence on emitted fields | 176/178 |
| Evidence on payable invoices | 64/64 |
| Complete inventory validation | 17/19, and 17/17 of the validations that completed |
| Partial inventory findings | 2/2 |
| Official validation examples | 8/8, including the two partial findings |
| Additional duplicate payments | 0 |
| Approval and critique agreement | 16/16 |
| Provider responses | 87/87, with 0 failures |
| Tokens | 212,741 input, 38,294 output, 251,035 total |
| Recorded API cost | $0.484174, or $0.0242087 per document |
| Average document processing time | 26.55 seconds (26,547.58 ms) |
| Summed document processing time | 530,951.67 ms |
| Recorded provider latency | 339,035 ms |
| Recorded scheduler waiting | 212,900.8 ms |

The website's batch measurement label is `partial` because at least one document, the unsupported-currency hold, has no provider response while the completed responses are metered. The formal score file leaves its aggregate `provider_metrics` field as `unavailable` because that scorer does not recompute the provider aggregate. Adding the 87 response records reproduces the token, latency, and cost totals above. All 87 records contain input tokens, output tokens, total tokens, cost ticks, and latency. Scheduler waiting and provider latency are separate measurements. Their sum is not the batch wall-clock time.

A reviewer can run the application from this repository and the pinned invoices. Grok Live uses that reviewer's own authorized credentials. Repeating the formal comparison requires the privately preserved evaluation reference.

## 25. Business impact summary

On this dataset the prototype matched every compared financial disposition and recorded $0.484174 of provider-reported API cost. Illustrative API-only projections at the same $0.0242087 per document are $24.21 for 1,000 documents, $242.09 for 10,000, $2,420.87 for 100,000, and $24,208.70 for 1,000,000. Those figures assume the same model price, invoice complexity, and request pattern. They exclude human review, integration, infrastructure, and maintenance. The $36,300.00 ledger is simulated. It is not money moved and it is not savings. The full framework is in [docs/business_impact.md](docs/business_impact.md).

## 26. Limitations and production recommendations

- The twenty invoices are the known public case, and the reference was operator-approved. This is not an unseen-data accuracy claim.
- Three invoices remain incompletely extracted. Two of those expose partial stock findings and stay held.
- There is no OCR, vendor master, purchase-order match, tax check, or fraud determination.
- There is no real bank connection and no multi-user authentication.
- Historical retrieval by an earlier date is not implemented.
- A production deployment needs identity, encryption, retention review, monitored queues, human exception handling, and a measured cost and labor baseline.

## Engineering Approach

Developed by Anthony Bruins for Galatiq's Forward-Deployed Engineer technical assessment.

The project applies a business-first engineering approach to invoice automation, translating operational requirements into a modular, evidence-grounded, multi-agent application.

Development prioritized financial integrity, reliability, extensibility, measurable performance, and usability. An iterative engineering process addressed extraction inconsistencies, agent decision disagreements, provider rate limitations, duplicate transactions, and incomplete financial evidence.

The resulting prototype achieved 20/20 matching financial dispositions against an operator-approved evaluation reference, reconciled $36,300 in simulated payments without incorrect payments, and passed 259 regression tests.

The application was developed using an AI-assisted engineering workflow with Grok Builder and ChatGPT under candidate direction, review, and acceptance.
