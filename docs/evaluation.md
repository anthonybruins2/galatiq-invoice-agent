# Evaluation report — synthetic development suite

Executed December 2, 2026 in the provided Linux container, Python 3.13.5, pydantic 2.13.5, pypdf 5.9.0, defusedxml 0.7.1, pytest 9.0.2. Actual output: `test_output.txt`, `demo_output.txt`, `demo_results.json`. The final run collected 46 passing tests. All inputs are synthetic; Galatiq's 20 original files were withheld. The `test_live_transport_contract` test intercepts HTTP and verifies request shape, unchanged reasoning items and matching function-call ID; it makes no network request. No genuine Grok calls or production financial outcomes are measured. The test suite uses isolated temporary SQLite ledgers.

## Proposed acceptance criteria and results

| Measure | Target | Observed |
|---|---|---|
| Local development regression | 100% passing | 46/46 passing |
| File-format synthetic smoke coverage | 5/5 | 5/5 |
| Demo expected outcomes | 6/6 | 6/6 (4 mock payments, 1 stock rejection, 1 duplicate) |
| Incorrect payments on negative test fixtures | 0 | 0 in assertions executed (not a universal guarantee) |
| Field grounding | Expected value and locator, false value/locator refused | Positive fixture assertions plus both adversarial tests passed |
| Scoped inventory tool | All requested names, no extra name, typed args, call ID | Tested positive, malformed, scope and permission cases passed |
| Unauthorized input/secret fixture exposure | No prohibited string in tested result | Path/injection/secret fixture assertions passed; not comprehensive DLP |
| Version control | Revoked and superseded source unavailable | Tests passed; age-based staleness and historical as-of not implemented |
| Recovery | One transient read replay succeeds, persistent error holds | Both tests passed |
| Live Grok, 2 December suite | Real schema-conforming requests and tool results in that suite | Not run in this 2 December evaluation |
| Original invoice suite | All 20 files; no inappropriate payment; known validation expectations met | Not run; raw documents withheld |
| User experience | Operator can follow reasons and evidence; independent usability evaluation | CLI/demo available; no user study or graphical UI |

No dollar savings or actual error-rate improvement have been measured. Demo times are local synthetic processing only; they exclude real model latency. See `demo_results.json` for individual timings. No monetary API cost was incurred by the 2 December suite because that suite called no model API. Later evidence is labeled separately below and does not revise this suite.

## Held-out test procedure

1. Preserve the original 20 files. Do not modify or train the application on the held-out files before the first evaluation. Create a fresh runtime directory for the run.
2. Inspect original invoice contents independently to create expected field values, source anchors and expected validation/disposition. The README already establishes these validation expectations: INV-1001/1004/1006 pass; 1002 stock mismatch; 1003 zero stock/suspicious; 1008 unknown items; 1009 negative quantity; 1016 unknown item. Other outcomes are not known from filenames. Revision/alternate representations must be compared on actual content, not names alone.
3. Run `python main.py --batch data/invoices` and retain JSON outputs locally. Check every file, including the XML. Review each mismatch or hold manually; do not bypass controls to increase automation rates.
4. If authorized, run the real Grok smoke path on clean and mismatch synthetic data, then held-out data. Record model identifier, response IDs, actual usage, call IDs, timing, schema errors and dispositions. Do not conflate mocked or intercepted tests with live results.
5. Separate initial held-out performance from subsequent fixes. Add regression fixtures reproducing any discovered layout issue, without hardcoding invoice IDs or expected verdicts. Rerun and record post-fix results.

## Known limitations and deferred work

- Strict deterministic corroboration can hold valid invoices with unfamiliar layouts, reordered or ambiguously labelled fields, typos and complex tables; this is not a generalized OCR/layout model. Scans need authorized searchable copies or OCR output. Test encrypted PDFs, scanned PDFs and complex financial formats when available.
- Evidence retrieval is exact, source-scoped, and bounded; no semantic embedding index, generic query expansion, historical as-of search or automatic age-based expiry. Version refresh is explicit local operator action. Access control is single-user/local OS, not enterprise IAM. Local DB/raw documents are not encrypted by the application.
- No vendor master, PO/receipt or price/tax validation source is supplied. Fraud is a risk flag, not a finding of criminal conduct. A read-only inventory snapshot is a case assumption; no reservations/decrement. Policy holds above $10K are not human approvals. No real bank calls or payment release process exists.
- Unique global invoice ID is an assumed case key; production requires trusted vendor identity and concurrency/transactional audit controls. Revised invoices remain held even after source refresh. Restart reprocesses from ingestion; there is no persisted step checkpoint for human repair.
- Model budgets cap calls/output and use socket timeout plus step checks; no hard spend limit, throughput/load proof, or guaranteed deadline. Sequential batch avoids unnecessary concurrency and SQLite race exposure. Unknown errors fail closed where handled; disk-full/log-write failure and database corruption require further testing.
- Regex-based injection/secret detection is heuristic. Test results cannot guarantee no leaks or unsupported claims on unseen documents. Local audit/CLI exports require access controls and operator review before sharing.
- The 2 December 2026 write-up predates publication. This checkout now has remote `origin` for `galatiq-invoice-agent`; `development`, `main`, and `v1.0-offline-baseline` were at `af954ca` when Milestone A started. Assessment submission still requires explicit approval. Employer-specific data and AI-assistance permissions have not been independently established.

## Windows reproduction

Do not replace the Linux section above or edit `test_output.txt`, `demo_output.txt`, or `demo_results.json`.

Phase 0, 3 December 2026, Windows, Python 3.14.10, SQLite 3.50.4, pydantic 2.14.4, pypdf 6.21.4, defusedxml 0.7.1, pytest 9.2.0:

- `pytest -q`: 46 passed in 7.13s, exit 0.
- `demo.py`: 6/6, exit 0. Dispositions were `paid_mock` for clean.txt, clean.csv, clean.xml, and clean.pdf; `rejected` with `stock_mismatch` for mismatch.json; `duplicate` for the second clean.txt.

The Milestone A rerun is recorded in `docs/environment.md` after the documentation edits. Package versions are pinned for new installs. See `docs/environment.md`.

## Evidence labels

Keep these records distinct:

| Evidence | What it shows | Status |
|---|---|---|
| Mocked or intercepted HTTP | Request shape, continuation, and secret handling without a provider | Offline tests only. Not provider evidence. |
| Offline synthetic workflow | Local parsers, inventory, policy, and mock payment | Verified by the synthetic suite and demo. Not Grok. |
| Live connectivity | One isolated synthetic probe: models, structured output, one local function call, and continuation | Live-verified 4 December 2026 from operator-supplied provider results. |
| Full live workflow | Invoice ingestion, approval, verifier, and mock payment through Grok | Not run. Milestone E remains outstanding. |
| Held-out evaluation | The original assessment documents | Not run. No original document was transmitted by the connectivity probe. |

## Milestone A.1 live connectivity metrics

Execution date: 4 December 2026. Provenance: operator-supplied live output summarized in `docs/evidence/milestone_a1_live_summary.json`. This is not a raw API response. The run passed with exit code 0, evidence `provider_response`, requested and provider-returned model `grok-4.7`, 4 HTTP requests, and 3 completed inference responses. Structured output, the local WidgetA lookup of 15 units, matching continuation identifiers, and final corroboration passed. Usage accounting was complete. The `x-zero-data-retention` header was false, so this run does not support a zero-data-retention claim.

| Metric | Measured value |
|---|---|
| Model-availability HTTP latency | 245.16 ms |
| Structured-output HTTP latency | 1271.02 ms |
| Function-request HTTP latency | 935.80 ms |
| Function-continuation HTTP latency | 1094.87 ms |
| Combined HTTP latency | 3546.85 ms |
| Input tokens | 4246 |
| Output tokens | 154 |
| Total tokens | 4400 |
| Token-based estimate | $0.009416, labeled `complete_estimate` |
| Provider-reported cost | 42320000 ticks, converted to $0.004232 |

Combined HTTP latency excludes pacing and other local processing. It is not end-to-end execution time. The conversion is one USD per 10,000,000,000 ticks, from https://docs.grok.com/developers/cost-tracking. The provider-reported cost is approximately 55.06 percent below the token-based estimate. Prefer the provider-reported cost when present, and keep the estimate as its own labeled metric. Neither figure is a verified spending cap. A transport failure can still leave usage unknown for an attempted request; that gap is left for later runtime integration.

## Engineering acceptance targets

These are proposed project targets, not official rubric weights. Zero failures in a finite suite are not a universal guarantee.

| Target | Criterion | Milestone A observation |
|---|---|---|
| Critical regression | 100 percent passing | Phase 0 met 46/46. Rerun recorded with Milestone A. |
| Incorrect mock payments on known negative tests | zero | Met by the current assertions. |
| Duplicate mock payments in tested scenarios | zero | Met for the current sequential tests. Concurrent coverage is not implemented yet. |
| Unauthorized tool executions in tested scenarios | zero | Met by the current permission tests. |
| Unauthorized evidence disclosures in tested scenarios | zero | Met for the current path and secret-string fixtures. Not comprehensive DLP. |
| Unsupported verified material claims | zero in evaluated outputs | Met for the current false-extraction and locator tests. |
| Payable-invoice field evidence | 100 percent of required fields | Met for the current payable synthetic fixtures. |
| File formats | five of five | Met on synthetic TXT, PDF, CSV, JSON, and XML. |
| Original documents | twenty of twenty after authorization | Not run. |
| Live latency, tokens, and cost | recorded | Recorded for isolated connectivity only: combined HTTP 3546.85 ms, 4400 total tokens, token estimate $0.009416, provider-reported cost $0.004232. Not the invoice workflow, and not a spending cap. Mocked HTTP is not this measurement. |
