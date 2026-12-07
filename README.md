# Acme Invoice Agent — assessment prototype

A locally executed, evidence-grounded multi-agent invoice processor. This is a working assessment prototype, not a live financial system. An isolated synthetic connectivity check against `grok-4.7` was live-verified on 4 December 2026. Milestone E then live-verified two synthetic invoices: one simulated payment and one stock-mismatch rejection. Original Galatiq invoice fixtures are intentionally held out. No real payments, external banking/ERP integrations, or hosted document collections are used.

## Quick start (Windows PowerShell)

Python 3.10+ is required. The historical Linux evaluation is in `docs/evaluation.md`. The verified Windows environment is in `docs/environment.md`. Operating rules are in `AGENTS.md`. Open this repository folder in a terminal.

```powershell
py -3 --version
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe demo.py
.\.venv\Scripts\python.exe main.py --invoice_path=data/fixtures/clean.txt
.\.venv\Scripts\python.exe -m streamlit run streamlit_app.py
```

On macOS/Linux use `python3 -m venv .venv` and `.venv/bin/python` instead. Install dependencies before disconnecting from the internet. `requirements.lock.txt` reproduces the verified Windows package set. `requirements.txt` lists the same direct packages at those pinned versions. The default `offline` mode needs no network. The demo uses a fresh temporary ledger. The regular CLI still persists records under `runtime/` because `config.example.json` says so. That folder is gitignored. Because this repository is stored in OneDrive, the recommended persistent directory for a later change is `%LOCALAPPDATA%\acme-invoice-agent\runtime`. Milestone A does not switch the default.

### Actual assessment files, after upload

Place the original files in `data/invoices/`. Do not alter them. Run:

```powershell
.\.venv\Scripts\python.exe main.py --invoice_path=data/invoices/invoice_1001.txt
.\.venv\Scripts\python.exe main.py --batch data/invoices
```

The default CLI prints JSON with disposition, reason codes, evidence, actual local tool-call records and trace. `paid_mock` = simulated ledger entry, `duplicate` = previously paid same canonical invoice, `rejected` = business-rule failure, `held` = review or technical issue. Exit 0 means recognized business disposition; exit 2 includes unresolved holds. A high-value policy hold alone is treated as an expected disposition (exit 0). Do not interpret exit 0 as payment success. A held revision is not automatically authorized to replace a prior payment. The batch processes files sequentially and includes unsupported files as holds; no concurrency claim is made.

### Local interface

`streamlit_app.py` is ACME Invoice Intelligence. Offline Demonstration is the default. Choose files, then Process Invoices. A rerun does not process again. The screen states that payments are simulated. Set Runtime directory to a folder outside OneDrive when you want the ledger kept locally. Uploaded bytes are copied under that runtime and that copy is the approved invoice root for the run. Evidence, inventory, both agent outcomes, and metrics come from the workflow result. Provider cost stays unavailable when the run has no provider usage. The batch total and the persistent ledger are shown separately. JSON and CSV downloads include the invoice results and a batch summary. A manual offline browser acceptance is recorded in `docs/evaluation.md`. Grok Live requires the acknowledgment checkbox and the same private config and environment key as the CLI. It does not fall back to offline. The first live interface batch failed and remains recorded. A later fresh-ledger retest accepted Milestone F for two synthetic invoices. The retest does not explain the earlier HTTP failure. Details are in `docs/evaluation.md`. The interface cannot authorize a revision or create a real payment. Demonstration and live-check steps are in `docs/milestone_f_interface.md`.

### Grok live mode — requires authorized external processing

The connectivity checkpoint is separate from this workflow and has already been executed. Its measured result is in `docs/grok_connectivity.md` and `docs/evidence/milestone_a1_live_summary.json`. Milestone D is accepted only offline. Milestone E is accepted for two synthetic invoices. The first live run and the second, accepted run are both in `docs/evaluation.md`. A passing connectivity probe does not by itself show that an invoice was ingested, approved, or paid through Grok. Use a fresh ledger rather than an existing `runtime` database. Original assessment invoices remain unevaluated.

1. Obtain an API key from the [xAI console](https://console.x.ai/) and confirm available model, budget, account retention, and Galatiq's interpretation of the offline requirement. No keys in chat or Git. The case is fictional, but authorization for external data transmission has not been independently confirmed.
2. Copy `config.example.json` to a private file outside Git (e.g. `runtime/live.json`, creating the directory first). Set `allow_external_evidence` to `true` only for authorized evidence. The default model is `grok-4.7`.
3. In PowerShell, obtain a session-local key without echoing it:

```powershell
$secret = Read-Host 'xAI API key' -AsSecureString
$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
try { $env:XAI_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr) } finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }
.\.venv\Scripts\python.exe main.py --mode grok --config runtime/live.json --invoice_path=data/fixtures/clean.txt
Remove-Item Env:XAI_API_KEY
```

Use a fresh runtime directory in the live config (e.g. `runtime/live-run`) to avoid the offline ledger making the first successful live result a duplicate. A successful clean live smoke test should show `mode=grok_live`, five real `model_response` events, a validated `lookup_inventory` request and completion with matching call ID, `tool_result_delivered`, approval and critique agreement, and `paid_mock`. The payment is simulated even in live mode. Then test the stock-mismatch fixture; it must not have a payment. Record actual API usage and latency. If access, schema, budget or network fails, the invoice is held; never silently fall back to offline. A model response intercepted by a test is not a real API response.

`store:false` disables stateful response storage for later retrieval, **not necessarily provider audit retention**. The official API security FAQ describes default 30-day encrypted audit retention and team-level ZDR. Verify account settings and authorization before live use. No provider retention setting is changed by this app. Only the current bounded invoice evidence and necessary derived fields/stock results are sent. The tool continuation preserves returned opaque reasoning items in memory, not logs. The offline path performs zero external calls. No secret is read from invoice text; suspicious input is held. The local user/OS is the trust boundary, not a multi-tenant access service.

## Design

```mermaid
flowchart TD
  A[Approved-root input] --> B[Local parser / content store]
  B --> C[Ingestion: Grok or deterministic substitute]
  C --> D[Independent field and locator corroboration]
  D --> E[Validation: scoped lookup_inventory]
  E --> F[Deterministic stock checks]
  F --> G[Approval agent]
  G --> H[Verifier agent]
  H -->|One bounded correction| G
  H --> I[Application payment gate]
  I -->|Allowed| J[Atomic mock payment ledger]
  I -->|Blocked| K[Held / rejected]
  J --> L[Result and trace]
  K --> L
```

| Module | Responsibility |
|---|---|
| `acme/contracts.py` | Strict Pydantic configuration and structured agent contracts |
| `acme/evidence.py` | Five format adapters, file bounds, immutable original copies, source hashes, locators, scope, revoke/refresh |
| `acme/extraction.py` | Deterministic parser for familiar labels, literal quotes, and Decimal normalization |
| `acme/retrieval.py` | Normalized passages and whole-document retrieval, with incomplete coverage when the budget is exceeded |
| `acme/verification.py` | Independent source, role, value, and line-item checks; nonbinding item suggestions |
| `acme/model.py` | Offline substitute and xAI Responses API adapter (HTTPS via Python standard library) |
| `acme/tools.py` | Scoped, validated local inventory registry |
| `acme/ledger.py` | Vendor-scoped obligation identity, revision authorization, and the simulated payment transaction |
| `acme/workflow.py` | Explicit application-controlled routing, handoffs, approval and critique loop, fail-closed gate, traces |
| `acme/review.py` | Fact-based offline approval substitute, critique comparison, and the application check that a recommendation is supported |
| `acme/interface.py` | Upload staging, batch metrics, evidence and inventory views, and JSON/CSV export for the local screen |
| `streamlit_app.py` | ACME Invoice Intelligence. It calls the workflow and does not own payment or policy |
| `tests/` | Regression tests; synthetic fixtures only, including a mocked HTTP transport |
| `demo.py` | Isolated, human-readable end-to-end demo |
| `docs/` | Requirements traceability, decisions, evaluation and actual synthetic trace |

The app is a fixed domain workflow rather than autonomous general-purpose delegation. The four live reasoning roles use separate calls: extraction, inventory tool selection/continuation, approval, verifier. The deterministic orchestrator owns routes and the final gate. Native Grok multi-agent mode is not used: the official multi-agent guide (updated Nov 30, 2026) explicitly excludes custom client-side tools and readable intermediate sub-agent state. A custom orchestration solution is permitted by the case. The selected single-model API supports function calls and structured outputs. Milestone E recorded live provider responses for two synthetic invoices. The separate connectivity probe remains limited to the synthetic checkpoint. Original assessment invoices have not been sent. Approval and critique receive verified facts, inventory rows, policy rules, and evidence identifiers. They do not receive the application's expected verdict. Each invoice line is judged before positive quantities are summed, and a correction retry receives application text rather than raw model feedback. Details are in `docs/milestone_c_orchestration.md`. Financial identity is vendor-scoped, and a simulated payment is committed only inside the ledger transaction described in `docs/milestone_d_financial_integrity.md`. The sample config still uses `runtime_dir` of `runtime`, which stays the default and is not relocated. A persistent directory outside OneDrive is `%LOCALAPPDATA%\acme-invoice-agent\runtime`; set that path explicitly in a local config. `config.local.json` is gitignored. Payment rechecks source scope, effective date, and the active version's revision authorization inside the ledger transaction. An equivalent file does not bypass a revoked prior source. Migration is an explicit maintenance command: it takes a SQLite backup, upgrades in one transaction, and leaves the original schema in place if the upgrade fails. Historical invoice ids are matched with the current normalization, and distinct historical payments are kept. CLI results replace arbitrary review text with application categories. This is not comprehensive data-loss prevention.

### Data, RAG, and source lifecycle

Each original document is hashed and preserved separately. Parsed passages include exact anchors: TXT line, PDF page/line, CSV row/column, JSON path and XML path. A document that fits the retrieval budget is eligible to be sent whole, with its labels and locators, because that preserves row and line relationships better than a vector index. The serialized model-input budget is separate and includes field context and JSON overhead. If either budget cannot keep the required evidence, the invoice holds and nothing is truncated. Inventory remains an exact SQLite lookup and is not evidence of the quantity ordered. Approval policy remains an application snapshot. The deterministic parser still corroborates familiar layouts. An unfamiliar layout can be accepted only when `acme/verification.py` re-reads the authorized passage and establishes the source, locator, value, and semantic role. A subtotal, invoice date, customer, unit price, line amount, or another line's quantity does not satisfy the payable total, due date, vendor, or ordered quantity. A customer identifier is not the invoice id. The same source line cannot be consumed twice. An unrecognized item-like record, an unresolved balance, or a non-USD currency holds. A note does not. Conflicts, missing fields, and incomplete retrieval hold. This is a bounded lexicon and relationship check, not universal understanding of unseen invoices. OCR is not bundled; a PDF page with no extractable text holds. Details are in `docs/milestone_b_extraction.md`.

Source ingestion is explicit local operator action within `invoice_root`. `sources` records hash/version, name, scope, active/revoked/superseded status, refresh time and optional effective date. An explicit local command can revoke or supersede a source:

```powershell
python main.py --revoke_source <source_sha256>
python main.py --refresh_source <old_sha256> --replacement data/invoices/revised.json --effective_date 2026-12-02
python main.py --inspect_revision --prior-source <active-source-hash> --proposed-source <proposed-source-hash>
python main.py --authorize_revision --prior-source <active-source-hash> --proposed-source <proposed-source-hash> --reason "why this unpaid version may be reprocessed"
python main.py --migrate-schema --confirm-backup
```

Refresh verifies a new source can be parsed/indexed and independently checks same invoice identity before switching status. It does not authorize a financial revision. Revoked/superseded data cannot be retrieved or re-ingested by the workflow. Future-effective replacements are refused; missing dates are not fabricated. There is no automatic polling or historical as-of search. Financial identity/ledger is independent of source activation; changing a source does not undo a payment. Inspect shows the obligation, both hashes, the differences, and the payment state. Authorize records one exact unpaid pair and does not itself create a payment. Migration is a maintenance step: stop other writers, then run it. The command writes a SQLite backup, including WAL pages, and does not upgrade automatically. A failed upgrade leaves the original ledger schema and its payment rows in place. There is no cache of retrieved evidence across runs. The operator is the local operating-system user, not an independently authenticated identity. Only that local operator should edit config/database; production requires authenticated identities, row-level isolation, encryption, retention and stronger transactional snapshot controls.

### Business policy and limits

Inventory seed: WidgetA 15; WidgetB 10; GadgetX 5; FakeItem 0. Inventory is a read-only snapshot (no decrement). Reject unknown, zero-stock, insufficient inventory and nonpositive quantities; aggregate repeated item quantities. Amount must be finite positive USD with up to two decimal places; use Decimal. US numeric due date format is assumed. Over $10,000 holds for extra scrutiny (not unconditional rejection); exactly $10,000 follows ordinary policy. Vendor master, PO/receipt match, unit-price/tax reconciliation and genuine fraud determination are not available from supplied requirements. V1 treated the invoice id as globally unique. Milestone D replaces that with a vendor-label key plus the invoice key. The same verified facts in another format return the earlier receipt. Changed content for the same vendor and invoice id holds until an exact unpaid revision is authorized, and a paid obligation is not paid again. A different vendor label on the same invoice id is a collision hold, not a second payment and not a fraud finding. There is no vendor alias registry. A unique one- or two-character item spelling difference may be reported as a nonbinding suggestion. The original item name is what inventory sees, and an unknown item is still rejected. No live bank endpoint exists.

One correction for extraction, one approval/critique revision, one retry for a transient SQLite locked read, default maximum eight model requests, 3,500 output tokens/request, 24,000 evidence characters, a separate 24,000-character retrieval budget, 2 MB input, 30 s request socket timeout and 180 s workflow time budget checked at steps. These are bounded workload settings, not a guaranteed wall-clock or dollar cap. If retrieval must omit passages, or the serialized model input message list exceeds `model_input_budget_chars`, the invoice holds and transport is not called. That character budget includes instructions and JSON overhead. It is separate from the inner evidence JSON and from the complete request body, and it is not a token or dollar limit. An offline run records evidence supplied to the offline reader. It does not record a provider transmission. Model token usage and cost ticks are recorded when supplied. The connectivity probe measured one live synthetic run; that cost is not an invoice-workflow measurement and is not a verified spending cap. No automatic retry of payments. Logs avoid raw prompts, API keys and opaque reasoning; CLI results and original evidence contain invoice data and should remain local. Regex secret/injection detection is only a defense-in-depth heuristic; not comprehensive DLP or prompt-injection protection. The strongest payment controls are the application policy and independent evidence checks.

### Extend without rewriting the workflow

Register another parser in `PARSERS` in `evidence.py` returning `(anchor,text)` pairs; add an extraction/locator mapping and known-answer tests, then run regression. Add a tool by defining its input/output Pydantic schemas, implementing a local handler, registering the role and explicit scope in `Registry` (extend the existing inventory-specific scope contract for new tools), adding only that tool schema to the appropriate role, and adding negative permission and result tests. Never expose payment as a general model tool. A replacement model adapter implements `extract`, `lookup_request`, `lookup_complete`, `opinion`, and `critique`; the workflow remains unchanged. A different database adapter is a future extension: current registry and workflow use SQLite directly. Use `config.example.json` for runtime settings; no credentials in config. To use Grok Build, open only a sanitized workspace, review its current privacy settings, ask it to review/test one module at a time, and inspect every diff. It is a development tool, not the runtime.

### Business impact and delivery

The official case baseline, confirmed from the public case README on 7 December 2026, is $2M/year manual-processing losses, a 30% error rate, and five-day delays. The requirements record is `docs/milestone_g_traceability.md`. The original-invoice procedure is `docs/milestone_h_plan.md` and has not been run. The prototype demonstrates plausible controls for reducing manual extraction, preventing incorrect/duplicate payments, and routing exceptions. It does **not** establish real savings, error rate reduction, or production throughput. In a pilot measure extraction accuracy, false approval/rejection, exception rate, duplicate preventions, touch time and end-to-end cycle time; compare like-for-like invoice cohorts, operating costs and implementation expenses. See `docs/evaluation.md` for measured synthetic outcomes and limitations.

Before publishing: run tests on your machine, run the actual 20 fixtures in a fresh ledger, inspect unexpected holds and false approvals, rerun regression, review the repository for secrets and real data, and follow any assessment AI-assistance restrictions. The synthetic live workflow run is recorded and does not evaluate those 20 invoices. Submit only your own public GitHub repository URL after explicit publication approval. This checkout is the Git repository `galatiq-invoice-agent` on branch `development`. Branch `main` and tag `v1.0-offline-baseline` remain at `af954ca`. Publication as an assessment submission has not been approved.

## Official technical references (reviewed December 2, 2026)

- Assessment: https://github.com/galatiq-ai/galatiq-case-invoices (README and the invoice filename listing retrieved 7 December 2026; invoice bodies were not downloaded)
- Model: https://docs.x.ai/developers/models/grok-4.7
- Native multi-agent limitations: https://docs.grok.com/developers/model-capabilities/text/multi-agent
- Function calling: https://docs.grok.com/developers/tools/function-calling
- Structured output: https://docs.grok.com/developers/model-capabilities/text/structured-outputs
- Stateless tool continuation: https://docs.grok.com/developers/advanced-api-usage/troubleshooting-reasoning
- API data handling: https://docs.grok.com/developers/faq/security
- Grok Build: https://x.ai/build
