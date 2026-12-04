# Acme Invoice Agent — engineering instructions

This file is the operating contract for work in this repository. The current application is the V1 offline baseline. Phase 1 behavior described below is approved and is not implemented until the milestone that owns it is explicitly authorized.

Milestone A is documentation, dependency pins, and these instructions. Do not start Milestone A.1, B, or any later milestone until the user explicitly authorizes it.

## Authority and boundaries

- Work only on branch `development`.
- Do not move tag `v1.0-offline-baseline` or change branch `main`. Both remain at `af954ca` unless the user explicitly says otherwise.
- Do not commit, push, merge, or publish unless the user explicitly asks.
- Do not open, download, or tune against Galatiq's original invoices until the user authorizes that evaluation. There are 20 files and 16 base invoice identifiers. Expected outcomes are unknown except the expectations already written in `docs/evaluation.md`.
- Do not ask for, read, print, or store an API key in chat, source, logs, prompts, or exports. The user configures `XAI_API_KEY` in a separate local terminal.
- Do not send a live API request until the user explicitly authorizes that run.
- Do not inspect other candidates' submissions or unrelated repositories.
- Do not add agents, frameworks, hosted vector stores, or infrastructure without a measurable purpose stated in the milestone.
- Preserve `docs/test_output.txt`, `docs/demo_output.txt`, and `docs/demo_results.json`. Add new results beside them.
- The business figures of $2 million annual loss, a 30 percent error rate, and five-day delays are assessment baselines, not measured operating results.
- A passing suite is not a universal security or correctness guarantee. Do not describe the prototype as production-ready.

## Current baseline

Verified on Windows during Phase 0 and rechecked when Milestone A changes are tested:

- Python 3.14.10, SQLite 3.50.4, Git 2.56.1.windows.2.
- Direct packages: pydantic 2.14.4, pypdf 6.21.4, defusedxml 0.7.1, pytest 9.2.0.
- Historical Linux record: Python 3.13.5, pydantic 2.13.5, pypdf 5.9.0, pytest 9.0.2, 46 passed in 1.21s.
- Expected Milestone A result: 46 passing tests and 6 of 6 synthetic demo outcomes.

V1 behavior that later milestones replace, and that Milestone A must leave unchanged:

- Offline extraction must match the deterministic parser exactly.
- Approval payloads include `required_decision` and `required_reason`.
- The first-seen fingerprint locks an invoice id, including unpaid invoices.
- Invoice identity in code is the global casefolded invoice id.
- `config.example.json` uses `runtime_dir` of `runtime`.
- Live mode holds when external evidence is not authorized. It does not fall back to offline.

## Product requirements

Build a local Python application that ingests TXT, PDF, CSV, JSON, and XML; extracts invoice id, vendor, amount, items, quantities, and due date; validates against the SQLite seed WidgetA 15, WidgetB 10, GadgetX 5, FakeItem 0; applies VP-style rules; critiques with one bounded correction; and either records a mock payment or a documented rejection or hold.

Keep the CLI:

```powershell
.\.venv\Scripts\python.exe main.py --invoice_path=data/invoices/invoice1.txt
```

Keep batch processing. Add the Streamlit UI only in Milestone F, calling the same workflow. All payments stay simulated.

## Architecture

Four reasoning roles, plus one deterministic executor:

1. Ingestion proposes evidence-linked fields.
2. Validation requests `lookup_inventory` and receives actual SQLite rows.
3. Approval recommends a disposition from verified facts, inventory, and policy text.
4. The verifier critiques that recommendation.
5. The application payment executor is the only writer of a mock payment.

The application owns routing, permissions, state, tool execution, evidence access, financial rules, retries, budgets, completion, and payment authorization. Documents, passages, and tool results are untrusted data. They cannot grant permissions or change policy.

Offline substitutes may emulate the route for tests and must be labeled `offline_mock`. They are not Grok reasoning. Grok mode that fails stays `held` with `model_failure`. Never silently switch a live run to offline, and never mark a live requirement verified without provider-response evidence.

Native `grok-4.20-multi-agent` is not the runtime. Checked 3 December 2026, that beta model does not support custom client-side function tools. Runtime inference, when authorized, uses configurable `grok-4.7` through `POST https://api.x.ai/v1/responses`. Grok Build is the development assistant, not the runtime model.

Stateless continuation: `store: false`, append every response output item unchanged, then `function_call_output` with the same `call_id`. Do not log encrypted reasoning. `store: false` does not by itself disable xAI's default 30-day encrypted audit retention. Do not change the account's Zero Data Retention setting. Record the `x-zero-data-retention` header as true or false only.

## Approved Phase 1 behavior

### Extraction

Use the deterministic parser when it is reliable. Let the model propose an additional reading for messy or unfamiliar layouts. Accept a proposal only when an independent verifier checks the cited source text:

- The quote is in the cited passage, and the original value is in that quote.
- The amount is the invoice amount, not a subtotal, unit price, or unrelated number.
- The vendor is the supplier, not the customer.
- The date is the due date, not the issue date.
- Each quantity belongs to the correct item, and required lines are present.
- Conflicts hold. Normalization does not silently change the source meaning.

A second model's agreement is not proof. Insufficient or contradictory evidence holds.

### Item spelling

A unique edit-distance match is a suggestion, not evidence that an unknown product is stocked. Do not convert an unknown product into a payable item through fuzzy matching. Preserve the original token, any proposed normalized value, the supporting evidence, and the reason for uncertainty. Unknown items still fail inventory validation. Do not hardcode original assessment invoice identifiers or outcomes. Tests must show that a plausible unknown name cannot bypass inventory validation.

### Approval

Remove `required_decision` and `required_reason` from live and offline model payloads. The approval role sees verified facts, inventory tool results, and policy text, then returns evidence-linked reason codes and a short explanation. The verifier assesses that recommendation independently. The application computes the mandatory policy separately.

A model may recommend a more conservative hold. It cannot override a mandatory rejection or other payment restriction. Payment requires mandatory allow, approval approve, and verifier acceptance. Persistent disagreement or insufficient evidence holds an otherwise payable invoice. A mandatory reject stays `rejected`.

### Identity

Keep these identities distinct:

- Document identity: SHA-256 of the original bytes.
- Invoice identity: casefolded vendor plus casefolded invoice id.
- Canonical content: normalized fingerprint.
- Version identity: an integer for that invoice identity.
- Payment identity: one ledger row for that invoice identity.

Vendor scope does not mean that different spellings are different obligations. Before payment, compare similar invoice ids, normalized vendor names, canonical content, amounts, and other available evidence. Suspicious similarity holds for authorized review. Do not automatically merge vendors, create aliases, or pay a second time on uncertain identity.

The same id with genuinely different vendors can remain two obligations when the evidence does not show one obligation. Equivalent content in another format must not pay twice. Changed content does not replace a prior version because the filename contains "revised" or because the prior version was unpaid. An unpaid replacement proceeds only after an explicit operator authorization for that source hash, with the prior version, authorization, new version, and reason retained, and only after full revalidation. A previously paid invoice cannot be paid again through revision or resubmission.

Payment inserts use a unique constraint and `BEGIN IMMEDIATE`. A concurrent race must leave one payment row. Tests must cover genuinely different vendors, minor spelling variations, cross-format equivalents, changed content, and concurrent attempts.

### Retrieval

Keep a local retrieval interface: original bytes, hashes, source ids and versions, approval scope, effective dates, refresh time, versioned policy snapshots, task retrieval, coverage, conflicts, refresh, supersession, and revocation. Inactive or unauthorized evidence is excluded and rechecked before model transmission and before payment. Inventory values come from exact SQL. Small invoices may be retrieved whole. Do not add a hosted vector database. Semantic search is optional only if a measured gap justifies it. Historical as-of retrieval stays marked not implemented until it exists.

### Financial rules

Use `Decimal`. Unknown item, zero stock, quantity above stock, and nonpositive quantity reject. Missing or unsupported evidence, conflicts, and an explicit unsupported currency hold. Amounts above the configurable $10,000 threshold hold. An amount of exactly $10,000 uses the ordinary rules. An identical previously paid invoice is a duplicate. A changed previously paid invoice holds with no second payment. Inventory is a read-only snapshot. Do not decrement it. A discrepancy is not a fraud finding. USD and US numeric dates (`M/D/YYYY`, ISO, and English month names) are documented assumptions.

### Tools, errors, and records

Every tool records its name, handler, authoritative source, role, input schema, output schema, scope, and execution id. Validate the request, arguments, permission, result, and call id. Do not report a request as an execution. `mock_payment` is not a model tool.

Separate invalid input, evidence gaps, unauthorized access, invalid model output, invalid tool requests, policy rejection, transient internal failure, and persistent internal failure. Retry only safe reads. The existing locked-read retry runs once and never retries a payment. Agents cannot rewrite code or grant themselves permissions.

Run records, when the observability milestone adds them, include run id, role, mode, source ids and locators, policy version, Git revision, handoffs, tool ids, decisions, recovery, response metadata, latency, token usage, measurable cost, and disposition. They omit secrets and private reasoning.

## Grok checkpoints

Milestone A.1, before behavioral development, checks synthetic nonsensitive connectivity only: authenticated access, `grok-4.7` or a documented compatible alternative, Responses API, structured outputs, custom function calling, continuation with a matching call id, and usage metadata. Provide private terminal instructions. Do not run it until the user authorizes the live calls. If it is blocked, document the reason and wait for review before continuing offline work.

Milestone E remains the full clean-invoice and negative-invoice workflow test. It stays outstanding until actual provider responses show the required disposition and no unauthorized payment. Record latency, tokens, and cost there.

## Interface and delivery

Milestone F adds a local Streamlit UI on the same workflow: uploads, explicit Offline and Grok Live modes, evidence-linked fields, inventory differences, both agent outcomes, tool records, exceptions, simulated receipts, duplicate prevention, batch summary, and export. The screen says payments are simulated. Reruns and repeated clicks must not create a second payment. If Milestone E is still outstanding, the UI may be built as a labeled offline interface when authorized. It must not present offline mode as Grok.

The final repository needs the runnable app, CLI, UI, Grok adapter, orchestration, local retrieval, SQLite inventory, mock ledger, sample config without secrets, pinned dependencies, tests, README, architecture notes, this traceability matrix, evaluation results, demo instructions, limitations, and extension notes. Publication still requires explicit approval.

## Acceptance targets

These are engineering targets, not official rubric weights.

- Critical regression tests: 100 percent passing.
- Incorrect mock payments in known negative tests: zero.
- Duplicate mock payments in tested scenarios: zero.
- Unauthorized tool executions in tested scenarios: zero.
- Unauthorized evidence disclosures in tested scenarios: zero.
- Unsupported verified material claims in evaluated outputs: zero.
- Required field evidence coverage for payable invoices: 100 percent.
- Required file formats: five of five.
- Original assessment documents, after authorization: twenty of twenty.
- Live Grok latency, token usage, and measurable cost: recorded and reported.

Status words for new work: planned, implemented, offline-verified, mocked-verified, live-verified, held-out-verified, blocked. Keep the historical V, P, B, and N rows in `docs/requirements.md`.

## Runtime directory

The repository lives under OneDrive. Persistent databases and evidence copies should use a directory outside OneDrive:

```text
%LOCALAPPDATA%\acme-invoice-agent\runtime
```

On this machine that expands under `C:\Users\<user>\AppData\Local\acme-invoice-agent\runtime`. Milestone A documents the path and does not change `runtime_dir` in `config.example.json`, because that file is the default CLI config and changing it would change behavior. Create the directory only when a later authorized milestone selects it.

## Milestone order

1. A — instructions, corrections, and reproducibility. Authorized and limited to docs, pins, and rules.
2. A.1 — synthetic connectivity checkpoint. No live HTTP until a separate authorization. Full workflow test remains E.
3. B — flexible extraction, retrieval, and evidence verification.
4. C — independent reasoning, tools, and financial controls.
5. D — revision authorization, collision checks, duplicate handling, security, and recovery.
6. E — end-to-end synthetic Grok test. Outstanding until provider evidence exists.
7. F — Streamlit, using the same workflow. Offline UI may proceed when authorized even if E is blocked.
8. G — expanded regression and adversarial evaluation.
9. H — original invoices, only after a separate authorization, with the initial score recorded before fixes.
10. I — audit and delivery. No production claim and no publication unless asked.

If live integration is blocked, preserve the blocker, keep live requirements unverified, and continue offline development only after the user reviews that blocker.

## Verification

Use `.venv`. After a milestone that can affect behavior, run:

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe demo.py
git status
git --no-pager diff --stat
```

Install the verified environment from `requirements.lock.txt`. `requirements.txt` pins the direct packages. Do not treat a mocked HTTP test as a live Grok result.
