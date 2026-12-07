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
| Mocked or intercepted HTTP | Request shape, continuation, and secret handling without a provider | Offline tests only. Not provider evidence. Injecting a fake transport can still emit `provider_transmission_attempted` and `provider_response_received`. Milestone E must separate those labels from a genuine provider response |
| Offline synthetic workflow | Local parsers, inventory, policy, and mock payment | Verified by the synthetic suite and demo. Not Grok. |
| Live connectivity | One isolated synthetic probe: models, structured output, one local function call, and continuation | Live-verified 4 December 2026 from operator-supplied provider results. |
| Full live workflow | Invoice ingestion, approval, verifier, and mock payment through Grok | Not run. Milestone E remains outstanding. |
| Held-out evaluation | The original assessment documents | Not run. Milestone B did not open or transmit them. |

## Milestone B extraction evidence

Milestone B is offline and mocked. It does not revise the 2 December suite, the Windows reproduction, or the Milestone A.1 live connectivity record. No Milestone B test called the provider.

The expected dispositions were written in `docs/milestone_b_expected_outcomes.md` before the behavior change. `tests/test_milestone_b.py` checks those dispositions. A passing row means the workflow result matched that key. It does not mean every unseen invoice would pass.

| Measure | Denominator | Observed |
|---|---|---|
| Prior regression tests | 68 existing tests: 46 workflow tests and 22 connectivity tests | 68/68 passed in the Milestone B rerun. The connectivity file remained 22/22 |
| New Milestone B tests | 28 tests in `tests/test_milestone_b.py` | 28/28 passed. The combined suite was 96/96 |
| Synthetic demonstration | 6 scripted dispositions | Unchanged cases: 4 mock payments, 1 stock rejection, 1 duplicate |
| File formats in the new positive cases | 5: TXT, PDF, CSV, JSON, XML | One payable case for each format |
| Payable Milestone B invoices with required field evidence | 9 payable scenarios | Each asserts invoice id, vendor, amount, due date, and every line item and quantity, with the quote present at the cited anchor |
| Negative Milestone B workflow scenarios with a payment | 15 scenarios that must not pay | Each asserts zero payments |
| Unauthorized or cross-invoice disclosure | 2 workflow checks: outside-root marker and second-invoice marker | Both markers absent from the inspected result |
| Unknown item paid through a spelling suggestion | 1 scenario, item `WidgtA` | Rejected; suggestion `WidgetA` is nonbinding; inventory kept `WidgtA` |
| Retrieval over the budget | 1 workflow scenario plus 1 direct selection check | Workflow held before extraction; the direct check stayed incomplete |

Local workflow results include `elapsed_ms`. That figure is process time for the offline run, not provider latency. Milestone A.1 remains the only live latency, token, and cost record, and it does not measure this extraction path.

## Independent audit of Milestone B

The 96/96 result above is the first Milestone B implementation, before the audit corrections. It is kept here so the later passing run does not hide the defects.

`tests/test_milestone_b_independent_audit.py` was supplied independently and was not edited. Before the B01–B06 code changes, that file was run against the implementation. Result: 10 failed in 2.60s. All nine negative scenarios returned `paid_mock` and wrote a simulated payment. The valid mixed-label invoice returned `held` instead of one payment. These are targeted challenge cases, not a production error rate.

After the corrections, the same unchanged file passed 10/10 in 1.41s. The original 46 workflow tests, 22 connectivity tests, and 28 Milestone B tests still passed. Ten additional correction tests passed. The complete suite was 116 passed in 8.48s. `demo.py` remained 6/6. `pip check` reported no broken requirements. No provider call was made.

| Measure | Denominator | Observed after correction |
|---|---|---|
| Prior regression tests | 68: 46 workflow and 22 connectivity | 68/68 passed |
| Original Milestone B tests | 28 in `tests/test_milestone_b.py` | 28/28 passed |
| Independent audit | 10 in `tests/test_milestone_b_independent_audit.py` | Initial 0/10. After correction 10/10. The nine negative cases have zero payment rows. The mixed-label case has one payment for WidgetA quantity 2 at 125.00 |
| Focused correction tests | 10 in `tests/test_milestone_b_corrections.py` | 10/10 passed, including distinct repeated lines, subtotal/tax/total, an in-stock unrecognized line, the serialized budget, and a failed non-offline model |
| Complete suite | 116 tests | 116 passed in 8.48s |
| Synthetic demonstration | 6 dispositions | 6/6 |

A passing cell is an observed result for these fixtures. It is not a guarantee for every unseen invoice, and it is not live verification.

## Reinspection of the audit corrections

The 116/116 result and the corrected 10/10 audit remain the record of the first correction pass. They are not replaced by the later run.

`tests/test_milestone_b_reinspection.py` was supplied independently and was not edited. Before the reinspection changes, it failed 7 of 7 in 1.57s. Four invoices reached `paid_mock`: a comma item row, a fractional pipe quantity, a currency-prefixed balance, and a currency-suffixed balance. The valid mocked `Item` / `Units Ordered` proposal was held. The offline budget block recorded a `transmitted` event. The adapter sent a 1,299-character input message list through the fake transport when the budget was 600 characters.

After the corrections, that file passed 7/7 in 1.19s. The four negative cases have zero payment rows. The mocked proposal pays once for WidgetA quantity 2 at 125.00. The budget block has no `transmitted` event. The 600-character budget raises before transport. For the documented five-line evidence, the inner JSON is 490 characters, the input message list is 1,299, and the complete request is 2,537. Those are character counts, not tokens or dollars.

The original audit file was run again unchanged and passed 10/10 in 2.11s. Its SHA-256 remains `e5320b76c43c295847b8afa024cb6a591f77daadf1925865ced474ae01c1f527`. The reinspection file SHA-256 is `a1d8b448448bbab93ae01824e608717415ed7a85b3d611feb28d6aee6136b331`. Connectivity 22/22, workflow 46/46, and the original 28 Milestone B tests passed. Correction tests are 11/11. The complete suite is 124 passed in 8.92s. `demo.py` remained 6/6. `pip check` reported no broken requirements. No live provider call was made.

## Milestone B acceptance

Independent reinspection accepted Milestone B within its tested offline and mocked scope. The earlier 96/96 run, the initial 10 audit failures, the 116/116 correction run, and the initial 7 reinspection failures remain part of the record above. They are not replaced by this acceptance.

| Independent result | Observed |
|---|---|
| Complete regression suite | 124/124 passed in 2.81 seconds |
| Independent audit and reinspection | 17/17 passed. Both files were unchanged, and both SHA-256 hashes matched |
| Original synthetic demonstration | 6/6 |
| Live API calls | None |
| Original assessment invoices | Not opened |

Acceptance covers the synthetic offline workflow and mocked transport tests. It does not live-verify invoice extraction, and it does not evaluate the original assessment documents. Arbitrary layouts, OCR, USD and US date assumptions, and held-out performance remain limitations. A fake transport can emit `provider_transmission_attempted` and `provider_response_received`. Milestone E must treat those events as adapter labels unless a genuine provider response is present.

## Milestone C approval and critique

Milestone C removes the expected verdict from approval and critique inputs. The measured run below is offline and mocked. It does not revise the Milestone B acceptance table, the Milestone A.1 live connectivity record, or the held-out invoice evaluation. No Milestone C test called the provider.

| Measure | Denominator | Observed |
|---|---|---|
| Historical regression tests | 124 tests accepted with Milestone B | 124/124 still passed inside the 144-test run |
| New Milestone C tests | 20 tests in `tests/test_milestone_c.py` | 20/20 passed in 2.68s |
| Independent Milestone B audit and reinspection | 17 tests | 17/17 passed in 2.21s |
| Complete suite | 144 tests | 144 passed in 11.61s |
| Original demonstration | 6 dispositions | 6/6 |
| Expected-answer fields in captured approval and critique payloads | the recording test and the five mocked request bodies | 0 payloads contained `required_decision`, `required_reason`, or another expected-verdict key |
| Incorrect simulated payments in the negative Milestone C cases | stock, unknown, zero stock, nonpositive quantity, high value, disagreement, collusion, forged evidence, false stock claim, malformed output, model failure, budget exhaustion, conservative hold, and denied payment tool | 0 payments |
| Unsupported material claim that authorized payment | 1 false stock claim on an otherwise payable invoice | held, 0 payments |
| Unauthorized tool execution | 1 `mock_payment` request from the validation role | denied, 0 payments |
| Cross-invoice disclosure | 1 sibling invoice marker | absent from the approval payload and result |
| Initial disagreements in the focused correction cases | 3 scripted first-pass disagreements | 1 was corrected and paid; 2 stayed unresolved and unpaid |
| Approval correction cycles | maximum authorized | 1, and the measured disagreement runs used 1 |
| Model calls on the clean offline path | extraction, two validation calls, approval, critique | 5 |
| Model calls on an unresolved disagreement | the clean path plus one approval and critique retry | 7 |
| Model-call budget stop | configured limit 4 | stopped at 4, before payment |

Local `elapsed_ms` on these runs is process time. It is not provider latency. The demonstration timings were 99.81, 37.26, 33.71, 42.62, 30.65, and 15.42 ms. A passing row is not a production or savings claim. This 144/144 result is the pre-audit Milestone C suite. The independent audit below does not replace it.

## Milestone C independent audit

`tests/test_milestone_c_independent_audit.py` was run before the corrections. Its SHA-256 remained `8ad718fc5ad1e0155f196db435cc480e2fc85ebcbd3bf1fcb4a637eaea64fc24`. The file was not modified. The run was offline. It did not call the provider.

| Stage | Result |
|---|---|
| Before corrections | 8 failed in 2.32s. Seven cases wrote a simulated payment. One correction payload contained the unvalidated critique instruction and did not pay |
| After corrections | 8 passed in 2.47s. The seven financial challenges had zero payments. The correction payload did not contain the unvalidated instruction |
| Existing Milestone C tests | 20 passed in 2.67s |
| Focused correction tests | 3 passed in 1.61s: repeated positive lines pay; agent agreement on a negative offset does not pay; model feedback is not the retry instruction |
| Independent Milestone B files | 17 passed in 2.22s. Both prior hashes matched |
| Complete suite | 155 passed in 12.17s |
| Demonstration | 6/6 |

The 152 tests present before the three focused correction tests are the prior 144 plus these 8 audit tests. No expected-answer field was added. A failed model request still does not fall back to the offline substitute. The approval retry remains one cycle. Provider-labeled events from an injected transport remain adapter labels, not live Grok evidence.

## Milestone C acceptance

Independent reinspection accepted Milestone C within its tested offline and mocked scope. The 144/144 pre-audit suite, the initial 8 audit failures, the post-correction 8/8 audit, and the local 155/155 run in 12.17 seconds remain part of the record above. They are not replaced by this acceptance.

| Independent result | Observed |
|---|---|
| Complete regression suite | 155/155 passed in 4.37 seconds |
| Milestone C independent audit | 8/8 passed |
| Combined Milestone B and C independent audits | 25/25 passed |
| Original synthetic demonstration | 6/6 |
| Independent test-file SHA-256 hashes | All three matched |
| `tests/test_milestone_c.py` comparison | Only the `high-value-threshold` rule reference was added to the mocked critique helper. No behavioral assertion was weakened |
| Live API calls | None |
| Original assessment invoices | Not opened |

Acceptance covers the synthetic offline workflow and mocked transport tests. It does not live-verify approval or critique. Raw untrusted model feedback remains in diagnostic traces; Milestone D must address log minimization, sanitization, and unnecessary disclosure. Milestone E must distinguish an injected mock transport from genuine provider execution, and it must verify actual Grok approval and critique behavior, structured-output compatibility, and evidence-coverage compliance. Full live invoice processing and original assessment invoice evaluation remain unverified. A passing suite is not a production or savings claim.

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
