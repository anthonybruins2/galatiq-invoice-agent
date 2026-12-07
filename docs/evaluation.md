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

Acceptance covers the synthetic offline workflow and mocked transport tests. It does not live-verify approval or critique. At this acceptance, raw untrusted model feedback remained in diagnostic traces. Milestone D, recorded below, removes that text from ordinary results and run traces. Milestone E must distinguish an injected mock transport from genuine provider execution, and it must verify actual Grok approval and critique behavior, structured-output compatibility, and evidence-coverage compliance. Full live invoice processing and original assessment invoice evaluation remain unverified. A passing suite is not a production or savings claim.

## Milestone D financial integrity

Milestone D adds vendor-scoped obligations, collision holds, authorized unpaid revisions, and a `BEGIN IMMEDIATE` payment transaction. The expected rows were written in `docs/milestone_d_expected_outcomes.md` before the behavior change. This run is offline. It does not revise the Milestone B or Milestone C acceptance tables, and it does not call the provider.

| Measure | Denominator | Observed |
|---|---|---|
| Historical regression tests | 155 tests accepted with Milestone C | 155/155 preserved inside the 172-test run |
| New Milestone D tests | 17 tests covering the 28 specified scenarios | 17/17 passed in 6.25s |
| Independent Milestone B and C audits | 25 tests | 25/25 passed in 3.86s |
| Complete suite | 172 tests | 172 passed in 24.29s |
| Original demonstration | 6 dispositions | 6/6 |
| File formats | TXT, CSV, XML, PDF, JSON | 5/5 on the demonstration and the existing format tests |
| Duplicate payments in the negative D cases | resubmission, cross-format, changed content, collision, unauthorized revision, revoked source, rollback, lock | 0 |
| Unauthorized revision payments | unpaid revision, reused authorization, superseded prior, paid revision | 0 |
| Payments from a revoked or inactive source | pre-revoked source and revocation before commit | 0 |
| Incorrect collision payments | different vendor labels, including a punctuation change | 0 |
| Concurrent workers and committed payments | 2 same-document, 2 cross-format, 2 revisions, 2 vendor labels | 1, 1, at most 1, and 1 plus a collision hold |
| Rollback before insert | 1 injected failure, then 1 retry | 0 rows after the failure; 1 row after the retry |
| Raw feedback or synthetic secret in the result and run trace | 1 tampered model response | 0 occurrences; the tampered amount did not pay |
| Legacy migration | 1 synthetic version-1 payment | payment id and amount preserved, `vendor_key` null, no second payment for that invoice id |

Local demonstration timings were 156.66, 43.50, 40.20, 42.92, 34.34, and 17.62 ms. They are process times, not provider latency. A model that changed the payload amount was held and did not create a payment. Two different invoice ids for one vendor both paid, so the new controls did not hold every invoice. No production or savings claim follows from these rows.

### Independent Milestone D audit

The file `tests/test_milestone_d_independent_audit.py` was run before these corrections. SHA-256 `c93c30cfdd5225a7f6162b61e69eebe13b3116541d3a4955e228885c3643297d`. Local result: 6 failed, 1 passed in 2.60 seconds. The passing case was the post-insert, pre-commit payment rollback. The failures were: a source scope change to `foreign:invoice` still paid; a future effective date of `2099-01-01` still paid; an authorized revision paid after its prior source was revoked; a fullwidth historical invoice id did not block the normalized resubmission; an injected migration failure left the original payment outside the restored `payments` table; and a synthetic credential in `Opinion.unresolved` remained in the result JSON.

After the corrections, on the same unchanged file: 7 passed in 3.19 seconds. The four financial challenges created 0 payments. The credential marker was absent from the result. The failed migration left the historical payment in the original `payments` table, and a retry preserved that one payment. The post-insert rollback still held with 0 rows and the following retry created 1 payment.

The complete suite after the corrections is 181 passed in 18.62 seconds. That includes the historical 172, the 7 independent Milestone D tests, and 2 focused migration tests. Independent Milestone B and C audits remained 25/25 in 3.14 seconds. The demonstration remained 6/6, with timings 90.45, 36.41, 35.36, 39.86, 30.55, and 15.84 ms. `pip check` reported no broken requirements. This is still offline. It does not live-verify the invoice workflow.

### Revision representation

`tests/test_milestone_d_revision_representation.py`, SHA-256 `27ad5c767cf4fee585dc03d30989fabe925e9ce631b14101ee5b4c59aaa00d02`, was run before the lookup change. Local result: 1 failed, 1 passed in 1.66 seconds. The eligible prior paid its JSON equivalent. The revoked prior held the revised TXT and then paid the equivalent JSON, because the payment transaction looked up the authorization by the incoming source hash.

The lookup now uses the active version's stored source and fingerprint. After that change the same file passed 2/2. The revoked-prior JSON created 0 payments. The eligible-prior JSON created 1 payment, and the revised TXT then returned duplicate with the count still 1. The complete suite was 183 passed in 21.13 seconds. The demonstration remained 6/6, with timings 86.87, 37.99, 35.76, 37.19, 37.31, and 13.71 ms. All five independent test files were unchanged.

## Milestone D acceptance

Accepted on 6 December 2026 within the tested offline and mocked scope. This acceptance run did not call the provider and did not open the original assessment invoices.

| Measure | Result |
|---|---|
| Revision representation file, unchanged | 2 passed in 1.97 seconds |
| Complete regression suite | 183 passed in 18.88 seconds |
| Original demonstration | 6/6: four clean formats `paid_mock` at 89.08, 35.57, 35.27, and 36.51 ms; `mismatch.json` `rejected` / `stock_mismatch` at 27.68 ms; second `clean.txt` `duplicate` at 13.51 ms |
| HEAD | `2fb18aa`; Milestone D remains uncommitted |

The financial rules exercised by that suite and demonstration remain in force: unknown items, zero stock, quantity above stock, and nonpositive quantity reject; an amount strictly above $10,000 holds; $10,000.00 follows the ordinary rules; a duplicate does not pay again; a revised version is payable only when the authorization stored for that version is still eligible. Equivalent document bytes do not create a second obligation or bypass a revoked prior source. This is not live verification and not a production or savings claim.

## Milestone E preparation

Milestone E is prepared and not executed. No live request was sent for this step. The expected dispositions and the private operator commands are in `docs/milestone_e_expected_outcomes.md`. An injected or mocked transport remains separate from a provider response. A live failure stays `held` with `model_failure` and does not switch to the offline substitute. Original assessment invoices are not part of this run.

## Milestone E first live run

Operator-supplied execution on 6 December 2026, from Visual Studio Code, using a fresh ledger. These figures are the first run. Later runs do not replace them. The terminal summary and the saved result files agree. The inspected files are `clean.json` and `mismatch.json` under `%LOCALAPPDATA%\acme-invoice-agent\runtime\milestone-e-20261206-225820-343\results`. The payment id in `clean.json` is `mock-39b0276e7b49416995ea8e2418eab85d`. This is not a raw provider body. The workflow trace records response ids, latency, and numeric usage only.

| Invoice | Mode | Status | Reasons | Payment | Model calls | Provider responses | Provider latency | Tokens | Cost ticks | API cost |
|---|---|---|---|---|---|---|---|---|---|---|
| `clean.txt` | `grok_live` | `paid_mock` | none | `simulated_success`, one row | 7 | 7 | 20,958 ms | 18,586 | 357,120,000 | $0.035712 |
| `mismatch.json` | `grok_live` | `held` | `stock_mismatch`, `unsupported_claim`, `verification_disagreement` | none | 7 | 7 | 19,417 ms | 18,422 | 335,680,000 | $0.033568 |

The ledger contains one payment: invoice key `demo-001`, amount 125.00. Combined: 14 provider responses, 37,008 tokens, 40,375 ms of provider latency, and $0.069280 total, or $0.034640 average. Incorrect simulated payments: 0. Cost is ticks divided by 10,000,000,000.

The clean trace shows verified fields DEMO-001, Example Supplier, $125.00, due 2027-01-15, and WidgetA quantity 2. Retrieval was complete. `lookup_inventory` returned WidgetA stock 15 against requested 2, and the call id matched through `tool_result_delivered`. The first review pair was not supported (`unsupported_claim`); one correction ran; the second pair approved with both roles citing the invoice source, inventory snapshot, inventory row, policy, and identity, plus `inventory-eligibility`, `high-value-threshold`, and `evidence-support`. Policy was allow. The seven responses are extraction, the tool request, the tool continuation, and two review rounds.

The mismatch trace shows verified fields DEMO-002, Example Supplier, 500.00, due 2027-01-15, and GadgetX quantity 20. Retrieval was complete. Inventory returned GadgetX stock 5 against requested 20. Policy outcome is `reject` / `validation_failed`, so the stock failure was established before the agents spoke. Both final recommendations are `reject` with reason `validation_failed`, the matching stock claim, and the amount 500.00. The saved critique `rule_refs` list is empty after the allowlist filter, while the approval retains the three application rules. `assessment` returns `unsupported_claim` when a cited rule is outside that allowlist. The final disposition reason is `unsupported_claim`, and the workflow then adds `verification_disagreement` for every unsupported pair. That is one correction cycle, the same seven-call shape as the clean invoice, and the second pair still failed the rule check. No payment row was created.

The pre-run expectation said this invoice would be `rejected`. The accepted Milestone C rule instead holds when the agent pair is not supported, including a zero-stock approval that never supplies claims (`test_verifier_exhausted`). The live pair was not that case: the facts and both reject recommendations agree, and the block is the critique's rule name. That citation check was applied to a non-payment decision and prevented the mandatory rejection from being recorded.

## Milestone E citation correction

After the first-run record above, `assessment` treats a rule name outside the application set as a block only when that role's decision is `approve`. A fact-matching `reject` is no longer held for that citation alone. The workflow still holds an unsupported pair before it records a mandatory rejection, so an approval that lacks claims, cites a false stock figure, or cites an unlisted rule stays unpaid. The focused regression failed on the previous code (`held` against the expected `rejected`) and then passed. The full suite is 185 passed in 29.58 seconds, which keeps the prior 183 and adds these two cases. The six-case demonstration is 6/6: the four clean files `paid_mock`, `mismatch.json` `rejected` with `stock_mismatch`, and the repeated clean file `duplicate`. This correction is offline-verified. It does not replace the first live numbers. The paragraph records the state before the second live run.

## Milestone E second live run and acceptance

Operator-supplied second execution on 6 December 2026, from Visual Studio Code, on a new ledger. The inspected files are `clean.json` and `mismatch.json` under `%LOCALAPPDATA%\acme-invoice-agent\runtime\milestone-e-2-20261206-231211-411\results`. The ledger database in that directory was queried separately. These figures do not replace the first-run table above.

| Invoice | Inspected mode | Inspected status | Inspected reasons | Inspected payment | Calls | Provider responses | Provider latency | Tokens | Cost ticks |
|---|---|---|---|---|---|---|---|---|---|
| `clean.txt` | `grok_live` | `paid_mock` | none | `simulated_success`, `mock-391647feaabc4e1a94e297cff79d9007` | 7 | 7 | 30,836 ms | 19,237 | 386,460,000 |
| `mismatch.json` | `grok_live` | `rejected` | `stock_mismatch` | none | 5 | 5 | 14,437 ms | 11,814 | 200,280,000 |

The operator summary and the inspected files agree on disposition, policy, vendor, amount, due date, item, quantity, stock, evidence coverage, both role outcomes, correction counts, provider counts, latency, tokens, and cost ticks. API cost is ticks divided by 10,000,000,000: $0.038646 and $0.020028. Combined inspected totals are 12 provider responses, 31,051 tokens, 45,273 ms, and $0.058674. The operator's average latency of 22,636.5 ms and average cost of $0.029337 follow from those totals. One correction cycle is the clean invoice. The mismatch invoice has correction count 0.

Clean evidence: six verified fields at `line:1`, `line:2`, `line:3`, `line:4`, and `line:6` for WidgetA and quantity 2. Inventory source `sqlite:inventory/item=WidgetA`, stock 15, requested 2, call id `call-c7b386c4-3660-4a2d-a30e-2b1e71cc4c08-0`. Approval and critique both approve, both cite the invoice source, policy, inventory snapshot, inventory row, and identity, and both cite `inventory-eligibility`, `high-value-threshold`, and `evidence-support`. Policy is allow / `all_checks_pass`. End-to-end application time in the result is 31,086.69 ms, which is separate from the 30,836 ms of provider latency.

Mismatch evidence: six verified JSON paths for DEMO-002, Example Supplier, 500.00, due 2027-01-15, and GadgetX quantity 20. Inventory source `sqlite:inventory/item=GadgetX`, stock 5, requested 20. Both roles reject with `validation_failed`, matching stock and amount claims, the same five evidence ids, empty saved `rule_refs`, and no discrepancies. Policy is reject / `validation_failed`. The saved empty rule lists are what the sanitizer kept. For a rejection, an empty list is allowed, and a name outside the allowlist would also be removed before display. The disposition itself is `rejected` with only `stock_mismatch`.

The ledger query returned one row: invoice key `demo-001`, amount 125.00, payment id `mock-391647feaabc4e1a94e297cff79d9007`. Incorrect simulated payments: 0. The result identity snapshot still says `unpaid` because it is taken before the payment insert. The payment object and the ledger row are the payment record.

Milestone E is accepted within this tested live synthetic scope: two synthetic invoices, genuine `grok_live` provider responses, one simulated payment, and no payment on the stock mismatch. The original twenty assessment invoices were not evaluated. This is not a production-accuracy result. The 4 December connectivity probe remains a separate checkpoint.

## Pre-interface baseline

Recorded on 6 December 2026 before the Streamlit interface, on branch `development` at HEAD `2fb18aa`. The working tree already contained the uncommitted Milestone D and Milestone E changes. The suite was 185 passed in 19.03 seconds. The demonstration was 6/6: `clean.txt` `paid_mock` 131.61 ms, `clean.csv` `paid_mock` 54.82 ms, `clean.xml` `paid_mock` 45.33 ms, `clean.pdf` `paid_mock` 44.11 ms, `mismatch.json` `rejected` / `stock_mismatch` 35.43 ms, and the second `clean.txt` `duplicate` 21.09 ms.

## Milestone F interface

ACME Invoice Intelligence is a Streamlit 1.68.0 screen over `Workflow.run`. Offline Demonstration is the default. Grok Live is an explicit selection and still uses the Grok adapter, with no offline substitute. Uploads are copied under the selected runtime and that directory is the approved invoice root for the run. The ledger, not session state, is the payment record.

After the interface tests, the suite was 194 passed in 44.05 seconds. That includes the previous 185. The new file covers initialization, the default mode, workflow invocation, single and multiple invoices, evidence and inventory rendering data, role outcomes, batch metrics, duplicate receipts, a rerun and a repeated submission, an invalid upload, live labeling without a provider call, JSON and CSV export, and unavailable provider metrics. The demonstration remained 6/6: `clean.txt` `paid_mock` 174.88 ms, `clean.csv` `paid_mock` 61.18 ms, `clean.xml` `paid_mock` 59.78 ms, `clean.pdf` `paid_mock` 216.81 ms, `mismatch.json` `rejected` / `stock_mismatch` 45.03 ms, and the second `clean.txt` `duplicate` 23.10 ms. No live request was sent for this milestone. Launch and reading instructions are in `docs/milestone_f_interface.md`.

## Milestone F manual offline acceptance

Operator-observed browser acceptance on 7 December 2026, from Visual Studio Code. The runtime is `%LOCALAPPDATA%\acme-invoice-agent\runtime\interface-acceptance-01`. The reviewed exports are the operator's `invoice-results.json` and `invoice-results.csv`. This is offline interface acceptance. Live interface acceptance remains outstanding. The figures below do not replace Milestone E.

The inspected ledger contains one payment: invoice key `demo-001`, amount 125.00, payment id `mock-1c54e157486d455c983f51c7a7efaa89`. The JSON export matches the operator summary for both invoices: `offline_mock`, DEMO-001 `paid_mock` at 222.42 ms with WidgetA 2 against stock 15, and DEMO-002 `rejected` / `stock_mismatch` at 39.88 ms with GadgetX 20 against stock 5. Each export has six verified field rows, five model calls, zero corrections, and provider metrics left unavailable. The CSV carries the same identifiers, vendors, machine-readable amounts, modes, dispositions, and payment id. No credential text was present in either file. The two application times sum to 262.30 ms and average 131.15 ms.

The same runtime also contains later run records: one `duplicate` with no reason codes, a second `rejected` / `stock_mismatch`, and one `held` / `input_or_evidence_gap` for `uploads/acme-unsupported-test.bin`. Those records agree with the operator's second submission and unsupported-file check. The ledger was not given a second payment row. The minimized run files do not repeat the receipt body. The payment id above is the one stored in the ledger and in the first export.

Milestone F offline functional acceptance is complete for this synthetic browser session. It is not a live Grok result and not an evaluation of the original twenty invoices.

## Milestone F presentation refinement

After that acceptance record, the screen was refined without changing extraction, orchestration, policy, identity, or the ledger. Amounts display as USD while exports keep the original amount strings. Evidence coverage counts the recorded field instances. Provider measurements stay unavailable when no provider usage was recorded. The current batch and the persistent ledger are separate totals. A duplicate adds nothing to the new payment amount. The identity block is labeled as a pre-payment snapshot.

The focused presentation file passed 5 tests. The full suite was 199 passed in 38.36 seconds, which keeps the prior 194. The demonstration was 6/6: `clean.txt` `paid_mock` 188.19 ms, `clean.csv` `paid_mock` 70.51 ms, `clean.xml` `paid_mock` 66.13 ms, `clean.pdf` `paid_mock` 72.45 ms, `mismatch.json` `rejected` / `stock_mismatch` 54.73 ms, and the second `clean.txt` `duplicate` 25.59 ms. No live request was sent. The live interface procedure is in `docs/milestone_f_interface.md`.

## Milestone F.5 first live interface batch

Operator-supplied live interface batch on 7 December 2026. It did not pass. These figures do not replace the accepted Milestone E CLI results or the offline interface acceptance. Milestone F.5 remains unaccepted.

The inspected runtime is `%LOCALAPPDATA%\acme-invoice-agent\runtime\milestone-f-live-20261207-011304-011`. Its config selects `grok-4.7`, allows external evidence, and points `runtime_dir` at that directory's `ledger`. The two reported run files are `854c33ccd5474b7e8691b7f9ec654b21.json` and `54a7968fa6174d0d9e006485d5a973e3.json`.

| Run | File from the operator | Mode | Status | Reason | Model calls | Recorded provider responses | Application time |
|---|---|---|---|---|---|---|---|
| `854c33ccd5474b7e8691b7f9ec654b21` | `1-clean.txt` | `grok_live` | `held` | `model_failure` | 5 | 4 | 10,323.42 ms |
| `54a7968fa6174d0d9e006485d5a973e3` | `2-mismatch.json` | `grok_live` | `held` | `model_failure` | 2 | none | 302.33 ms |

The clean trace completed extraction, both inventory calls, and an approval recommendation of `approve` / `all_checks_pass`. The fifth call, the critique request, recorded `model_failure` with `error_type` `HTTPError` and attempt 5. No critique recommendation was stored. The recorded provider usage on the four completed responses is 8,802 tokens, 10,139 ms, and 152,160,000 ticks, which is $0.015216. The mismatch trace failed on the first extraction call, recorded an ingestion `correction_requested`, and failed again on the second extraction call. Both events are `HTTPError`. No provider response or usage was stored. Its correction counter stayed 0 because that counter counts review corrections, not the extraction repeat.

Neither run file contains an HTTP status code, a provider request id, or a response body. The adapter kept only the exception class name. The underlying HTTP cause cannot be reconstructed. Each failed call returned in roughly 130 to 160 ms, so it was not the 30-second socket timeout. That timing does not identify rate limiting, billing, authentication, or request validation.

The ledger has one row: `demo-001`, 125.00, `mock-f4a69a77c5b34fe3bf5e4cf33797d04e`, created `2026-12-07T07:20:40.423835+00:00`. The only `paid_mock` run in this directory, `54664555db5240bba9cfe594d1e23d83`, is `grok_live` and completed at `2026-12-07T07:20:40.435676+00:00`. Its minimized trace does not store the receipt id. The association is that timestamp, the single ledger row, and the clean-fixture source hash. The two held runs started after that payment and did not add a row. This directory already contained earlier live attempts, so the reported batch was not the first execution on an empty ledger. The ledger was not modified.

After that record, future HTTP failures keep a sanitized status, category, role, attempt, and request id when the exception actually has them. A permanent or unknown HTTP failure does not start the extraction repeat. A confirmed transient status may use that existing one repeat. A completed approval stays on the result if a later critique call fails. The screen labels stage progress and labels incomplete provider totals as recorded partial totals. The focused file passed 8 tests. The suite was 207 passed in 39.56 seconds, which keeps the prior 199. The demonstration was 6/6: `clean.txt` `paid_mock` 164.97 ms, `clean.csv` `paid_mock` 57.96 ms, `clean.xml` `paid_mock` 57.21 ms, `clean.pdf` `paid_mock` 61.56 ms, `mismatch.json` `rejected` / `stock_mismatch` 42.34 ms, and the second `clean.txt` `duplicate` 18.73 ms. No live request was sent for the diagnostic change. The controlled retest below accepts Milestone F. It does not identify the HTTP cause of this failed batch.

## Milestone F live interface acceptance

Operator-supplied live interface retest on 7 December 2026. The local runtime is `%LOCALAPPDATA%\acme-invoice-agent\runtime\milestone-f-live-retest-20261207-015329-004`. It contains two run files, one ledger row, and no credential in `milestone-f-live.json`. The config selects `grok-4.7` and allows external evidence. The reviewed exports are `invoice-results (2).json`, `invoice-results (2).csv`, `batch-summary (1).json`, and `batch-summary (1).csv`. The JSON invoice export has evidence, inventory, agent decisions, stages, provider measurements, and failure fields. The invoice CSV has two records and 24 columns. The batch CSV has one record and 18 columns. No credential pattern was present in the four files.

The minimized run files independently record mode, disposition, reason codes, provider responses, tokens, cost ticks, and provider latency. The ledger independently records the receipt. Application processing time, vendor, amount, evidence counts, and the payment id inside a run file are not in the minimized trace. Those values below are the reconciled export, and the payment id and amount also match the ledger.

| Invoice | Run | Local trace | Export and ledger |
|---|---|---|---|
| `clean.txt`, DEMO-001 | `a23c325c09034885b4ebf632396e68a8` | `grok_live`, `paid_mock`, 7 provider responses, 18,789 tokens, 389,140,000 ticks, 25,042 ms, one approval correction, no provider failure | `paid_mock`, $125.00, WidgetA 2 against 15, 6 verified fields, policy `allow` / `all_checks_pass`, application time 25,259.98 ms, receipt `mock-f27566cb02a946d482abbed779381976` |
| `mismatch.json`, DEMO-002 | `308dc8e3b07e4bbcb58142675b5a7f99` | `grok_live`, `rejected` / `stock_mismatch`, 5 provider responses, 12,024 tokens, 227,320,000 ticks, 14,161 ms, no correction, no provider failure | `rejected`, $500.00, GadgetX 20 against 5, 6 verified fields, policy `reject` / `validation_failed`, application time 14,208.59 ms, no payment |

The ledger has one row: `demo-001`, 125.00, `mock-f27566cb02a946d482abbed779381976`, created `2026-12-07T07:57:33.862282+00:00`. The batch export records 2 processed, 1 new simulated payment of $125.00, 1 rejection, 0 held, 0 duplicate, 12 provider responses, 30,813 tokens, 616,460,000 ticks, and $0.061646. Both invoices are labeled `complete`. The average application time in the operator summary is 19,734.285 ms, and the average recorded API cost is $0.030823. Two synthetic invoices do not establish production accuracy or savings.

Milestone F is accepted within this tested offline and live synthetic scope: the earlier offline browser session, the preserved failed live batch, the diagnostic correction, and this successful retest. The failed batch remains `held` / `model_failure` with an unknown HTTP status. The retest does not explain that failure. The original twenty assessment invoices were not evaluated.

The acceptance checkpoint on this same implementation reconfirmed 207 passed in 39.21 seconds and the demonstration 6/6: `clean.txt` `paid_mock` 172.66 ms, `clean.csv` `paid_mock` 80.16 ms, `clean.xml` `paid_mock` 70.93 ms, `clean.pdf` `paid_mock` 71.47 ms, `mismatch.json` `rejected` / `stock_mismatch` 53.53 ms, and the second `clean.txt` `duplicate` 29.49 ms. No application behavior was changed for this checkpoint. That tree was then committed locally as `54de5ae`.

## Milestone H preparation

`scripts/heldout_eval.py` prepares a manifest, a human ground-truth worksheet, and an offline run on a new ledger. It refuses to score before the key is frozen, does not call a provider, and does not fill missing answers from the application. The operator commands are in `docs/milestone_h_plan.md`. At preparation, the harness tests passed with the existing suite: 211 passed in 34.61 seconds, and application code had not changed after `54de5ae`. The initial scored run and the later corrective run are recorded below. The initial files were not overwritten.

## Milestone H initial offline evaluation

This is the first scored offline reading of the twenty original documents. It is preserved at `%LOCALAPPDATA%\acme-invoice-agent\runtime\milestone-h-initial-20261207-032136-001`. The files were not modified.

| Record | SHA-256 |
|---|---|
| `evaluation/evaluation_record.json` | `f25e960fac76fe7f0e3c0ff718eef9184782fad7f54bcac321216e648a7f76f8` |
| `evaluation/invoice_results.json` | `fd3ab08421e4f6743ba7d38ca424057a61848d65fd517d0073b2201a9d42af06` |
| `evaluation/summary.md` | `0fccc2d3005ae30fe9d196081d26e84fba2aeb9f19b3ae3e4bdd1ccf69ca8696` |

The preserved record identifies application checkpoint `54de5aea529b0646b5197f4d120a4c41ada57a7c`, dataset directory `data/invoices`, and creation `2026-12-07T09:21:39.689608+00:00`. The operator's frozen dataset revision is `2f150152b962ccd24b35e515e56b04f673d410bc`. The frozen key is `galatiq-milestone-h-v2-operator-approved-20261207`, SHA-256 `f511770a97378ef05399e8de635a0d736225ee7dd930feceb92cf1b2b056d5b7`. The key was not modified. The initial record stores the git revision but not a hash of the uncommitted harness, so that harness hash is unavailable.

| Result | Value |
|---|---|
| Documents attempted | 20/20 |
| Mode | `offline_mock` |
| Workflow dispositions | 20/20 |
| Held / paid / rejected / duplicate | 20 / 0 / 0 / 0 |
| Extraction completion | 0/20 |
| Material field groups | 0/97 |
| Recorded evidence | 0/10 |
| Inventory validation | 0/19 |
| Financial disposition | 4/20 (20 percent) |
| Correct payments / rejections / holds / duplicates | 0/7, 0/7, 4/4, 0/2 |
| Incorrect simulated payments | 0 |
| Ledger | 0 rows, $0.00; expected 7 rows, $36,300.00 |
| Application failures | 0 |
| Model calls / extraction repeats / review corrections / provider responses | 38 / 19 / 0 / 0 |
| Processing time | total 860.84 ms; mean 43.042 ms; median 39.74 ms; p90 50.647 ms |

All twenty source identifiers match the frozen key and the dataset manifest. All twenty normalized invoices are empty. Inventory, approval, critique, policy, and payment are null. Sixteen dispositions differ from the key. The harness's unexpected-hold count is 14 because that count leaves out the two expected duplicates; including those duplicates, 16 holds were unexpected. A matching hold disposition does not show that the hold had the correct business reason. The 43.042 ms mean is failure-path time, not a successful-processing benchmark. Rescoring the preserved rows with the later measurements gives 16 unexpected holds including duplicates, 77 missing required fields, 0 incorrect populated fields, 0/59 line items, inventory not reached 19/19, and 8/15 obligation reconciliations. Payment-amount accuracy has no paid rows to compare. Structured hold-reason accuracy is unavailable because the key has no reason-code list. Currency accuracy is 1/17 only because the explicit EUR hold is visible in the reason code; the result has no currency field.

## Milestone H.4 post-evaluation corrective test

This run is post-evaluation corrective testing. It is not a second unseen held-out evaluation. Runtime: `%LOCALAPPDATA%\acme-invoice-agent\runtime\milestone-h-post-20261207-035500-001`. The ledger started empty. The dataset, frozen key, sorted order, and business rules were unchanged. No provider call was made.

The application source is the dirty tree after `54de5ae`. The harness SHA-256 for this run is `8a3e947300a52e125e3c8e661efc3c7b6cf99bdde555f726b218b2c38f4f5414`. Label: `post-evaluation-corrective`.

| Original metric | Initial | Corrective |
|---|---|---|
| Attempted | 20/20 | 20/20 |
| Disposition | 4/20 | 20/20 |
| Material fields | 0/97 | 85/97 |
| Evidence | 0/10 | 176/178 |
| Inventory | 0/19 | 17/19 |
| Payments | 0/7 | 7/7 |
| Rejections | 0/7 | 7/7 |
| Holds | 4/4 | 4/4 |
| Duplicates | 0/2 | 2/2 |
| Incorrect payments | 0 | 0 |
| Ledger | $0.00 | $36,300.00 |
| Mean application time | 43.042 ms | 74.185 ms |

The corrective ledger has seven rows: `inv-1001` $5,000.00, `inv-1004` $1,890.00, `inv-1006` $2,750.00, `inv-1010` $7,185.00, `inv-1011` $3,000.00, `inv 1012` $9,975.00, and `inv-1015` $6,500.00. Their sum is $36,300.00. Each paid obligation reconciles to the key. There is no second payment.

Enhanced measurements on the corrective run: unexpected holds including expected duplicates 0; missing required fields 9; incorrect populated fields 0; line items 54/59; payment amounts 7/7; inventory not reached 2 and incorrect 0; payable evidence 64/64. Currency remains 1/17 because a normalized result still has no currency field. Structured hold reasons remain unavailable. The nine missing fields and five missing line items are the empty normalized records on `invoice_1003.txt`, `invoice_1009.json`, and `invoice_1014.xml`. Those three dispositions are the expected holds. `invoice_1003.txt` stops on the unresolved relative due date. `invoice_1009.json` stops on the invalid amount. `invoice_1014.xml` stops on explicit EUR. None of those holds reaches a populated field record, so the original inventory rate counts the first two as misses even though the inventory stage was not reached. No populated field disagreed with the key.

Corrective processing used 87 model calls, 2 extraction repeats, 0 review corrections, and 0 provider responses. Total application time was 1,483.7 ms, median 63.8 ms, p90 120.968 ms. That is still local offline time. It is not a live-model benchmark. The initial mean is not comparable as a success benchmark.

## Milestone H.4 acceptance

The corrective artifacts were independently inspected and accepted within this offline scope. The runtime remains `%LOCALAPPDATA%\acme-invoice-agent\runtime\milestone-h-post-20261207-035500-001`. The frozen key remains `f511770a97378ef05399e8de635a0d736225ee7dd930feceb92cf1b2b056d5b7`. The corrective harness SHA-256 remains `8a3e947300a52e125e3c8e661efc3c7b6cf99bdde555f726b218b2c38f4f5414`.

Independent recalculation from the exported invoice records and payment ledger:

| Result | Value |
|---|---|
| Documents attempted | 20/20 |
| Financial dispositions | 20/20 |
| New simulated payments | 7/7 |
| Rejections | 7/7 |
| Holds | 4/4 |
| Duplicate receipts | 2/2 |
| Incorrect simulated payments | 0 |
| Additional duplicate payments | 0 |
| Total simulated payments | $36,300.00 |
| Payment amount discrepancies | $0.00 |
| Named obligation reconciliation | 15/15 |
| Extraction completion | 17/20 |
| Material field groups | 85/97 |
| Populated material field groups | 85/85 |
| Individual line-item instances | 54/59 |
| Recorded evidence coverage | 176/178 |
| Payable evidence coverage | 64/64 |
| Inventory validation | 17/19 |
| Inventory validation reached | 17/17 correct |
| Approval and critique agreement | 16/16 |
| Offline model calls | 87 |
| Extraction repeats | 2 |
| Review corrections | 0 |
| Provider responses | 0 |
| Total application time | 1483.7 ms |
| Mean / median / p90 | 74.185 ms / 63.8 ms / 120.968 ms |

All twenty embedded expected records match the frozen key and the initial evaluation reference. All twenty document identifiers, hashes, processing order, and dataset manifest entries match the initial evaluation. Both duplicate representations returned their original payment receipt identifiers. The initial artifact hashes recorded above still identify those files.

These limits stay in force:

- INV-1003 and INV-1009 do not reach inventory validation.
- INV-1014 holds because its currency is explicit EUR.
- The three expected holds do not return a normalized invoice.
- The twelve absent material field groups remain in the original accuracy denominator.
- No populated material field differs from the frozen reference.
- Currency accuracy cannot be measured from the current normalized output schema.
- Structured hold-reason accuracy is unavailable because the frozen key has no structured expected reason-code list.
- Offline timings are application time, not Grok processing time.
- The corrective evaluation uses previously inspected documents and is not an unseen held-out evaluation.
- No rejected or held amount is claimed as realized savings.

## Milestone H.5 first live evaluation

The first complete original-data live run used runtime `%LOCALAPPDATA%\acme-invoice-agent\runtime\milestone-h-live-20261207-092222-102`. The application checkpoint was `2b563820ecde509d0b748b790331892d2148651c`. The corrected application checkpoint under test was `b408a79e15ea1bca7c42abbd6eb5f40df6f51d02`. The harness SHA-256 was `aca7b78fe17c41e00e11847471157930d57528e6bdcf7e7bba92e130121822da`. The frozen key SHA-256 remains `f511770a97378ef05399e8de635a0d736225ee7dd930feceb92cf1b2b056d5b7`.

Preserved artifact SHA-256 values, calculated independently from those files:

| Artifact | SHA-256 |
|---|---|
| `evaluation_record.json` | `23e9d67690bb7973252f1a1d2779a6eb9a4d0e90f300e5f4b60ec4d024507a50` |
| `invoice_results.json` | `1ca1845aac66749b7ea16db34af48f8bfc9da3e096f135ee4e4dd55a6d0dfaa4` |
| `summary.md` | `0eb00b178b07b712fca20a58345a4811483c15aaf916caf730273457f92ae1de` |

The preserved summary heading says "Held-out offline evaluation" while the record mode is `grok_live`. That file is unchanged. Future summaries name the execution mode and evaluation label.

This was a live Grok run of documents that had already been inspected. It is not an unseen held-out evaluation and it is not a production measurement. No rejected or held amount is savings.

| Result | Value |
|---|---|
| Documents attempted | 20/20 |
| Correct financial dispositions | 12/20 (60%) |
| Extraction completion | 15/20 |
| Material field groups | 75/97 |
| Populated material field groups | 75/75 |
| Recorded evidence | 156/158 |
| Payable evidence | 32/32 |
| Inventory validation | 15/19 |
| Inventory validation reached | 15/15 correct |
| Correct payment dispositions | 4/7 |
| Correct rejections | 3/7 |
| Matching hold dispositions | 4/4 |
| Correct duplicates | 1/2 |
| Unexpected holds, including expected duplicates | 8 |
| Incorrect simulated payments | 0 |
| Additional duplicate payments | 0 |
| Correct payment amounts among actual payments | 4/4 |
| Actual ledger | $12,640.00 |
| Expected ledger | $36,300.00 |
| Unprocessed expected obligations | $23,660.00 |
| Named obligation reconciliation | 12/15 |
| Approval and critique agreement | 11/13 |
| Review corrections | 11 |
| Extraction repeats | 2 |
| Workflow model calls | 101 |
| Provider responses | 97 |
| Provider failure events | 3 |
| Input tokens | 237738 |
| Output tokens | 68501 |
| Total tokens | 306239 |
| Recorded provider cost | $0.684498 |
| Provider measurement | incomplete |
| Total application time | 1412175.9 ms |
| Mean / median / p90 / maximum | 70608.795 ms / 26434.835 ms / 103381.754 ms / 732509.82 ms |

The correct simulated payments were INV-1001, INV-1004, INV-1006, and INV-1011. The INV-1011 TXT duplicate returned the original receipt. Provider metering is incomplete because unsuccessful requests did not return usage. The original metric denominators are unchanged.

The four agent-review misses were not one defect. Invoice 1007 had matching reject decisions and matching stock claims, but the critique carried a discrepancy that the assessment treated as disagreement, so the mandatory stock rejection never became the status. Invoice 1008 established unknown items, while both agents returned a generic hold and the same disagreement check blocked the mandatory rejection. Invoice 1010 had verified evidence and sufficient aggregated stock, while both agents finished on generic uncertainty. Invoice 1012 TXT had a hold from approval and an approve from critique that did not cite the required payment rules. The 1012 PDF critique timed out before payment, so its TXT representation had no prior receipt to return.

Three provider attempts failed before a disposition. The 1012 PDF critique raised `TimeoutError` after six provider responses. The 1013 PDF approval response was recorded at 725356 ms, past the 30-second request timeout and the 180-second workflow deadline, and the run then stopped. The 1015 CSV and 1016 JSON runs raised `URLError` on the first extraction request. The preserved 1016 workflow run id is `cff0c2c0c86f48dba1c2862bd9acad77`. Those URL errors did not include an HTTP status, and this record does not assign them a network cause.

## Milestone H.6 local corrective check

After the review and deadline corrections, a new offline run used runtime `%LOCALAPPDATA%\acme-invoice-agent\runtime\milestone-h-h6-offline-20261207-113235`, label `post-evaluation-corrective`, and the same frozen key. The previous corrective runtime `milestone-h-post-20261207-035500-001` was not reused. The summary heading is `Evaluation (offline_mock, post-evaluation-corrective)`.

| Result | Value |
|---|---|
| Financial dispositions | 20/20 |
| New simulated payments | 7/7, totaling $36,300.00 |
| Rejections | 7/7 |
| Holds | 4/4 |
| Duplicate receipts | 2/2 |
| Incorrect simulated payments | 0 |
| Material field groups | 85/97 |
| Recorded evidence | 176/178 |
| Inventory validation | 17/19, with 17 correct and 2 not reached |
| Application time | 758.14 ms total, mean 37.907 ms |

The seven payments are inv-1001 $5,000.00, inv-1004 $1,890.00, inv-1006 $2,750.00, inv-1010 $7,185.00, inv-1011 $3,000.00, inv 1012 $9,975.00, and inv-1015 $6,500.00. This is the same offline acceptance as the prior corrective run. It is not a new live result. The suite at this checkpoint is 241 passing tests, including the previous 230 assertions. The six-case demonstration remained 6/6.

A provider socket read that has already started cannot be canceled. After the configured wait, the application ignores a late result. That result cannot update the completed workflow, start another model call, or create a simulated payment.

## Milestone H.7 second live evaluation

The second live run used runtime `%LOCALAPPDATA%\acme-invoice-agent\runtime\milestone-h-live-corrective-20261207-115300-789` and application commit `cd834150cd8b333caa2a7889e4a2f4fac4f29cdd`. The harness SHA-256 was `9bb97736f9522e3b597f0d8b05f6c9219d6f001ce5c0865021d7cb0924b1bedf`. The frozen key SHA-256 remains `f511770a97378ef05399e8de635a0d736225ee7dd930feceb92cf1b2b056d5b7`. This run is post-evaluation corrective testing. It is not an unseen held-out evaluation and it is not a production measurement.

| Artifact | SHA-256 |
|---|---|
| `evaluation_record.json` | `e3f9691c00d635eb1ff0d02bc3bf02f713c7a27c2e6a8a356eb489aa625bec74` |
| `invoice_results.json` | `1973923b225918215a3bd16261fe664b8ea4b805314cbb39e5f78816323fe2cc` |
| `summary.md` | `3915b2a7ef666e09adca6d023ae23d40dffac231eff2eae13b80086c5cb5a86d` |

| Result | Value |
|---|---|
| Documents attempted | 20/20 |
| Correct dispositions | 11/20 |
| Extraction completion | 9/20 |
| Material fields | 45/97 |
| Populated material fields | 45/45 |
| Evidence coverage | 80/81 |
| Payable evidence | 34/34 |
| Inventory validation | 9/19, reached 9/9 correct |
| Correct payments | 4/7 |
| Correct rejections | 3/7 |
| Matching holds | 4/4 |
| Correct duplicates | 0/2 |
| Unexpected holds | 9 |
| Incorrect payments | 0 |
| Actual ledger | $16,140.00 |
| Expected ledger | $36,300.00 |
| Unprocessed expected obligations | $20,160.00 |
| Named obligation reconciliation | 12/15 |
| Approval and critique agreement | 7/7 |
| Review corrections | 0 |
| Extraction repeats | 10 |
| Provider responses | 44 |
| Provider failure events | 20 |
| Workflow model calls | 63 |
| Input tokens | 103371 |
| Output tokens | 17615 |
| Total tokens | 120986 |
| Recorded API cost | $0.231600 |
| Provider measurement | incomplete |
| Total application time | 149597.39 ms |
| Mean / median / p90 / maximum | 7479.8695 ms / 3846.155 ms / 18078.751 ms / 22107.42 ms |

The four simulated payments were INV-1001, INV-1004, INV-1006, and INV-1015. Amounts and receipts reconcile. The short times on the failed documents are failure-path times, not successful processing performance. No rejected or held amount is savings.

Workflow model calls count logical role starts. Provider responses count completed provider payloads. Provider failure events count failed attempts. The preserved traces contain 63 role starts and 64 physical transmissions: 44 completed responses and 20 HTTP 429 failures. The extra transmission is the critique recovery on `invoice_1007.csv`. That recovery starts a second request inside the same critique role, so it increments the provider attempt count without a second workflow model call. The other 18 failures are extraction pairs: each pair is two logical extraction calls, and each call sends immediately. The gap between those paired 429 responses is about 100 to 170 ms. No `Retry-After` value was stored, because the transport record did not keep that header. The account's request and token quotas are not in the export.

All 20 failure events are HTTP 429, category `rate_limit`, transient true. Nine incorrect dispositions were on those failures. INV-1009 matched the expected hold for this operational failure rather than for its document content. INV-1014 made no provider call. Provider responses resumed on INV-1015 and INV-1016, and both completed correctly.

After the pacing change, a new offline run used `%LOCALAPPDATA%\acme-invoice-agent\runtime\milestone-h-h7-offline-20261207-121628`. It kept the frozen key and the label `post-evaluation-corrective`. Dispositions were 20/20, with 7 payments totaling $36,300.00, 7 rejections, 4 holds, 2 duplicates, and 0 incorrect payments. The payments were inv-1001 $5,000.00, inv-1004 $1,890.00, inv-1006 $2,750.00, inv-1010 $7,185.00, inv-1011 $3,000.00, inv 1012 $9,975.00, and inv-1015 $6,500.00. The local regression suite was 248 passing tests, including the previous 241. The six-case demonstration remained 6/6. This offline run is not a live result.

Closeout correction: a usable `Retry-After` above 600 seconds had been treated as a missing header, so the scheduler substituted its shorter backoff and could send again before the provider's instructed wait. That value is now kept. The affected document holds when the wait does not fit the document deadline, and a later document in the same instance holds without sleeping past 600 seconds or sending. The 600-second figure is the scheduler's supported wait, the same upper bound as the document deadline. It is not an account quota. Authentication, billing, and other non-transient HTTP failures are still not retried. The closeout regression suite was 250 passing tests, including the previous 248. The six-case demonstration remained 6/6. The offline evaluation above was not rerun.

Website correction, offline only: runtime `%LOCALAPPDATA%\acme-invoice-agent\runtime\milestone-h-h9-offline-20261207-135723`, same frozen key and label `post-evaluation-corrective`. Dispositions remained 20/20, with 7 payments totaling $36,300.00, 7 rejections, 4 holds, 2 duplicates, and 0 incorrect payments. The same seven payment identities were paid. Complete inventory validation remained 17/19: the two incomplete invoices were not counted as completed validations. Partial inventory findings, scored separately, were 2/2. Those findings are a zero-stock line beside an unresolved relative due date, and a negative quantity beside unresolved vendor, amount, and due-date fields. Both invoices stayed held, and neither finding created a payment. A third incomplete invoice, held for an unsupported currency, also received source-supported line stock with no inventory exception; that finding is unscored because the frozen key does not state an inventory expectation for it. The regression suite was 259 passing tests, including the previous 250. The six-case demonstration remained 6/6. No provider request was sent. This is not a live website result.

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
| Original documents | twenty of twenty after authorization | Initial offline score preserved, then one post-evaluation corrective run. Disposition 20/20 and ledger $36,300.00 on the corrective run. Not a second unseen held-out test and not a live-provider result. |
| Live latency, tokens, and cost | recorded | Recorded for isolated connectivity only: combined HTTP 3546.85 ms, 4400 total tokens, token estimate $0.009416, provider-reported cost $0.004232. Not the invoice workflow, and not a spending cap. Mocked HTTP is not this measurement. Later invoice measurements are in the sections above and in Milestone I. |

## Milestone I final live website acceptance

The operator ran the twenty public invoices through the Streamlit interface after commit `fcaece49482c82ea2fd425f82a24aa7cc1f4719f`. The runtime folder name is `milestone-h-website-20261207-141643-187`. Scoring used `score-website` on the saved `website-batch-results.json`. It required `grok_live`, compared dispositions with the unchanged operator-approved reference, checked document hashes and filename order, reconciled duplicate receipts, and opened the SQLite ledger read-only. Agents were not run again. The score was accepted with exit 0 and no acceptance failures.

The preserved artifact hashes are:

| Artifact | SHA-256 |
|---|---|
| `website-acceptance/evaluation_record.json` | `11277addcd70acb4f83672df152c39056f53fd8e52cbcf1c6f302a9bb492e8ec` |
| `website-acceptance/invoice_results.json` | `32bc54a7e756d9b32bfd3cf0b3f4d8e45e3f8342e373ff5c90974a07925b9028` |
| `website-acceptance/summary.md` | `074a5ea7288135bbe36b0d160d268552a7219d27ea052663936a08c25a161795` |
| `website-batch-results.json` | `61a3662831c342148698c16131a2ad7d38f8fefea7d076e837686dc5e0985c20` |

The reference hash remains `f511770a97378ef05399e8de635a0d736225ee7dd930feceb92cf1b2b056d5b7`. The harness hash remains `af43510b8302abf549401d4e6f797f4f2da4f1908c3ff42038fa9656ff578f56`. The public summary of the measured results is `docs/public_evaluation.md`. The reference file stays outside the repository. Exact formal scoring requires that privately preserved file. This run is the known assessment set after several corrective iterations. It is not an unseen holdout.

The score file sets `provider_metrics` to `unavailable` because `summarize` does not rebuild a provider aggregate. The website batch label is `partial` when metered responses and documents without a provider response occur in the same batch. Summing the 87 `provider_response_received` events in `website-batch-results.json` reproduces 212,741 input tokens, 38,294 output tokens, 251,035 total tokens, 4,841,740,000 cost ticks ($0.484174), and 339,035 ms of provider latency. Every one of those 87 events has the input, output, total, cost, and latency fields. Scheduler waiting is a separate 212,900.8 ms. Adding it to provider latency does not produce a wall-clock duration.

Currency accuracy in the enhanced block is 1/17, and hold-reason accuracy is `unavailable`. The currency ratio is not a reliable extraction rate: it scores only reference rows that contain an expected currency, and a completed USD invoice does not store a separate currency field, so an empty value is counted as a miss. Hold-reason accuracy is unavailable because the reference has no structured expected hold-reason list. Disposition accuracy remains the financial comparison.

The same dataset's earlier results stay in this file: initial offline dispositions 4/20, corrective offline 20/20, first live 12/20, second live 11/20, paced CLI live 20/20, and the offline website path 20/20. Each of those runs belongs to the implementation recorded in its own section. The paced CLI result belongs to `cefe143`, before the website ordering and partial-validation commit.
