# Architecture

This document describes the implementation at `fcaece49482c82ea2fd425f82a24aa7cc1f4719f`. It separates model roles from deterministic controls. Extraction, approval, and critique are the reasoning roles. Field verification, inventory SQL, financial policy, and payment are application code.

## Components

| Component | Responsibility |
|---|---|
| `main.py` | CLI for one file, a filename-sorted batch, source revocation, and revision commands |
| `streamlit_app.py` | Upload, mode selection, configuration display, and result panels |
| `acme/interface.py` | Copies uploads, sorts them, builds the configuration view, and exports results |
| `acme/workflow.py` | Routes one document, enforces budgets, and decides when a payment may be attempted |
| `acme/evidence.py` | Parses TXT, PDF, CSV, JSON, and XML into anchored passages and stores original bytes |
| `acme/retrieval.py` | Selects passages for a role, including the whole small document |
| `acme/extraction.py` | Deterministic reading used for offline mode and as an independent check |
| `acme/verification.py` | Confirms quotes, roles, amounts, dates, and line pairings |
| `acme/model.py` | `offline_mock` substitute and the Grok Responses API adapter |
| `acme/tools.py` | Tool registry and the exact SQLite inventory query |
| `acme/review.py` | Mandatory financial outcome and the offline approval substitute |
| `acme/ledger.py` | Obligation identity, duplicate detection, revision authorization, and the payment insert |
| `acme/pace.py` | Shared request interval, window, and backoff for one workflow |
| `acme/contracts.py` | Pydantic schemas for configuration and model outputs |

## Agent inputs, outputs, and tools

In Grok Live, three model calls carry the reasoning. Each receives only the evidence the application attaches.

| Role | Input | Output | Tool |
|---|---|---|---|
| Extraction | Retrieved passages and, on the single repeat, a verification failure | Structured fields with anchors and quotes | None |
| Approval | Verified invoice, inventory rows, evidence ids, and policy text | Decision, reason code, evidence ids, stock claims, and amount claim | None at this step |
| Critique | The same verified package plus the approval recommendation | Accepted or not, disposition, and discrepancies | None |

The validation step is where `lookup_inventory` is called. In live mode the model requests the items and the application runs the SQL. The returned rows are the inventory evidence. The payment function is invoked by `acme/ledger.py` after the gate passes. It is not offered to the model.

Offline mode fills the same schemas with the deterministic reader and policy substitute. Results are labeled `offline_mock`.

## Orchestration

`Workflow.run` performs the steps in order: ingest, retrieve, extract, verify, look up inventory, approve, critique, apply policy, and then either write a simulated payment or return. A batch, whether from `main.py --batch` or one Streamlit click, keeps one workflow, one scheduler, and one database. Filename order is the processing order. It does not decide which files are the same obligation.

## Retrieval and source evidence

The original file is hashed and copied into the runtime. Passages keep the locator and the exact text. Verification accepts a field only when the quote is present in the cited passage and the value is present in the quote. Amount, vendor, due date, and line quantity each have a semantic check so a subtotal, customer, issue date, or neighboring quantity cannot satisfy the required field. If the retrieval budget or the model-input budget would drop required text, the invoice holds and the provider is not called.

This design prefers a complete small document over a vector index. The case invoices fit that budget. A hosted vector database would add an unmeasured system and would still need the same quote check.

## Structured contracts

`Config`, the invoice facts, the approval opinion, and the critique are strict Pydantic models. Extra fields are rejected. A schema failure becomes `model_failure` and the document stays held. The live adapter posts to `https://api.x.ai/v1/responses` with `store: false`. That flag stops stateful response storage for later retrieval. It does not by itself change the account's retention setting. The connectivity probe recorded `x-zero-data-retention: false`.

## Who decides

The model may propose fields and recommend approve, reject, or hold. The application decides whether the evidence is sufficient and whether payment is allowed.

| Decision | Owner |
|---|---|
| Quote and role checks | `acme/verification.py` |
| Stock row | SQLite through `lookup_inventory` |
| Unknown item, zero stock, excess quantity, nonpositive quantity | `mandatory_outcome` when validation is complete |
| Amount above $10,000 | Application policy |
| Unsupported currency and unresolved required fields | Application hold |
| Duplicate and revision | Ledger, using vendor-scoped identity |
| Payment insert | `commit_simulated_payment` |

An LLM does not independently authorize or execute a payment because a fluent recommendation is not evidence, a tool result is untrusted data, and a model can be more permissive than the stock and identity rules. The payment function checks the application allow decision, the approval decision, and critique acceptance again inside the database transaction.

## Inventory data flow

The seed is WidgetA 15, WidgetB 10, GadgetX 5, and FakeItem 0. Demand is the sum of positive quantities for an item. A nonpositive line does not reduce that demand. The lookup is `SELECT stock FROM inventory WHERE item = ?`. A missing row is an unknown item. Stock of zero is zero stock. Requested quantity above stock is a mismatch. The table is not updated.

## Payment authorization

All of the following are required:

- Verification completed and the mandatory outcome is allow.
- Approval decision is approve and its claims match the verified records.
- Critique accepts that approval.
- The inventory rows have not changed since review.
- The document deadline has not expired.
- The ledger insert succeeds for that obligation.

Any missing condition returns a rejection or a hold and writes no new payment.

## Persistent obligation state

An obligation is the casefolded vendor combined with the casefolded invoice id. The canonical fingerprint covers the normalized content. A version number records each authorized content generation. The payment row is unique on the obligation. The database transaction uses `BEGIN IMMEDIATE`, so two concurrent attempts leave one payment.

## Duplicate detection

The same fingerprint for the same obligation returns the existing receipt with status `duplicate`. The same content in another format has the same fingerprint, so the second file does not pay again. The final website session showed this for the text copies of INV-1011 and INV-1012.

## Material revision handling

A different fingerprint for an obligation that already has a version is a revision. If a payment exists, another payment is refused. If no payment exists, the new version still holds until the operator authorizes that prior source hash and the proposed source hash. The filename, including the word "revised", does not grant that authorization. The revised INV-1004 file stayed held.

Similar invoice ids or vendor spellings are held for review. The application does not create a vendor alias or merge them automatically.

## Partial validation

Complete extraction can fail while a line still states an item and a quantity. `partial_line_facts` keeps a line only when the item and quantity appear in the cited text. Ambiguous groups are omitted. The application then runs the same SQL lookup. Findings can be `nonpositive_quantity`, `unknown_item`, `zero_stock`, or `stock_mismatch`. The result is stored as `validation: partial` and `complete: false`. Those findings are not copied into the payment reason codes, so they do not become a completed rejection or a payment.

INV-1003 keeps FakeItem quantity 100 and stock 0, and leaves the relative due date unresolved. INV-1009 keeps WidgetA quantity -5 and stock 15, and leaves vendor, amount, and due date unresolved. Both financial dispositions are held.

## Error recovery

| Condition | Behavior |
|---|---|
| Invalid input or missing evidence | Hold, then partial stock findings when lines are supported |
| Invalid model output | Hold with `model_failure` |
| HTTP 401, 403, or 402 | Hold, no retry |
| HTTP 429 | Honor `Retry-After` or the configured backoff, then one paced continuation |
| Transient socket failure | One additional attempt |
| SQLite locked on a read | One 50 ms retry of that read |
| Payment failure | No retry |
| Deadline or model-call budget exceeded | Hold, no further send |

Agents cannot edit code or grant themselves tools.

## Shared provider pacing

`RequestScheduler` records the last request start, the request window, and the token window. A zero cap disables that window. The accepted website configuration disabled the token cap and allowed 10 requests per 60 seconds with at least 6 seconds between requests. Waiting that happens before a document starts is reported as scheduler waiting and is outside that document's processing time. Waiting inside a document is part of that document's elapsed time. A `Retry-After` longer than the 600-second supported wait does not fall back to a shorter sleep. The document holds.

## Deadlines and retry budgets

The accepted configuration uses a 30-second provider timeout, a 180-second document deadline, and at most 8 model calls. The timeout bounds one request. The deadline bounds the document. The call budget bounds role starts. These are local limits. They are not an xAI account quota.

## Observability and evaluation

Each run records the run id, mode, source id, policy version, tool calls, disposition, elapsed time, and, for live responses, token counts and provider-reported cost ticks. One USD is 10,000,000,000 ticks. Secrets and encrypted reasoning are omitted. `scripts/heldout_eval.py score-website` compares a finished website batch with the operator-approved reference, checks document hashes and order, and opens the ledger read-only. It does not call the provider.

The website labels a batch measurement `partial` when some documents have provider usage and some do not. The score file's `provider_metrics` field stays `unavailable` because that command does not rebuild the provider aggregate. The response events themselves remain in the website result file and can be summed separately.

## Why the major choices were made

- A custom orchestrator is used because the case permits it and the checked multi-agent beta did not support the client-side inventory tool.
- Local passage retrieval is used because the invoices are small and a quote can be checked exactly. A vector database was not required to close a measured gap.
- SQLite is authoritative because the case requires that inventory, and exact SQL is auditable.
- The model does not pay because the financial rules are deterministic and must survive a persuasive or malformed model response.
- Partial findings exist because the case asks for zero-stock and invalid-quantity visibility even when other fields are incomplete. Turning those holds into rejections would invent a payment decision the evidence does not support.
- Shared pacing exists because an uncapped batch received HTTP 429 responses and lost dispositions. The later paced sessions completed 87 of 87 requests.

## Scalability, flexibility, and robustness

| Quality | Current capability | Production improvement |
|---|---|---|
| Scale | One local process, one SQLite file, one shared scheduler | A queue, a transactional database, and horizontal workers with the same unique payment constraint |
| Flexibility | Five formats and a configurable model name | New parsers registered beside the current ones, after tests |
| Adaptability | Evidence checks reject unfamiliar or conflicting layouts | Human review for holds, and measured additions to the field lexicon |
| Expandability | A new tool needs a schema, a handler, a scope, and negative tests | Separate services for identity, archive, and payments |
| Robustness | Budgets, one retry, pacing, and a fail-closed payment gate | Monitoring, dead-letter handling, and tested restore procedures |
| Plug-and-play | `config.example.json`, the CLI, and Streamlit use the same workflow | Authenticated users, secret storage, and an approved deployment |

The current design is robust for a single-operator prototype. It is not a multi-tenant production service.
