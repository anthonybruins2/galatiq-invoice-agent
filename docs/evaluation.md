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
| Live Grok | Real schema-conforming requests and tool results | Not run; credentials/authorization required |
| Original invoice suite | All 20 files; no inappropriate payment; known validation expectations met | Not run; raw documents withheld |
| User experience | Operator can follow reasons and evidence; independent usability evaluation | CLI/demo available; no user study or graphical UI |

No dollar savings or actual error-rate improvement have been measured. Demo times are local synthetic processing only; they exclude real model latency. See `demo_results.json` for individual timings. No monetary API cost was incurred because no model API was called.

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
- No public repository has been created and employer-specific data/AI assistance permissions have not been independently established. Source archive is for candidate review and testing, not automatic submission.
