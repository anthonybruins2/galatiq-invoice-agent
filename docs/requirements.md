# Requirements traceability matrix

Baseline: December 2, 2026. Galatiq README screenshots and recruiter email supplied by the user; two new directory screenshots; user's personal requirements in the conversation. Exact short phrases are quoted where useful. Status refers only to evidence available today.

**V** = verified in local synthetic test or inspection (not original case or live provider); **P** = partially implemented or verified only at a narrower scope; **B** = blocked on actual inputs/authorization/live access; **N** = not implemented. No original invoice contents have been inspected. All Galatiq business-case numbers are assumptions supplied by the assessment. Source keys: S02 recruiter email; S03 README objective/workflow; S04 technical requirements/resources; S05 SQLite seed; S06 known expectations; S07 CLI/payment example; S08 rubric/submission; S09 original directory screenshot; S10 user engineering instructions; S12/S13 final file listings. The file `docs/test_output.txt` is the actual local test run, and `docs/demo_results.json` contains actual offline synthetic results with evidence/trace. Test names refer to `tests/test_workflow.py`.

| ID | Requirement and source | Design / implementation | Acceptance test | Evidence and status |
|---|---|---|---|---|
| G01 | S03: “working prototype — not just designs or slides” | CLI, persistent local DB, explicit workflow | Clean invoice reaches mock payment; mismatch rejected | V — demo 6/6; `test_formats` |
| G02 | S04: “Multi-Agent Orchestration” using framework or custom solution | Four roles with explicit workflow, separate live model requests | Trace shows extraction, validation, approval, verifier | P — offline and intercepted HTTP verified; live B |
| G03 | S04: “Use xAI's Grok as the core reasoning engine” (alternatives acceptable without key) | `Grok` Responses adapter, configurable model | Authorized live smoke test | B — docs checked; `test_live_transport_contract` mocked only |
| G04 | S03: invoice documents “PDFs, text files” — PDF | pypdf page/line parser | Clean PDF pays; corrupt PDF holds | V — `test_formats`, `test_parse_failure`; real layouts B |
| G05 | S03: TXT ingestion | UTF-8 line parser | Clean text pays | V — `test_formats`; actual TXT B |
| G06 | S04: sample CSV | Row/column parser | Clean CSV pays, malformed row holds | V — `test_formats`, `test_parse_failure`; actual CSV B |
| G07 | S04: sample JSON | Strict JSON path parser | JSON valid, invalid and duplicate key cases | V — `test_json_quantity_before_item`, `test_parse_failure`; actual JSON B |
| G08 | S03: “Vendor, Amount, Items (with quantities), and Due Date” | Strict Invoice/Fact/Line contracts plus invoice ID | Values and locators corroborated; missing field held | V — `test_formats`, `test_missing_date`, `test_false_extraction`, `test_wrong_field_locator` |
| G09 | S03: “unstructured text, typos, missing data, and potentially fraudulent entries” | Conservative extraction, missing/ambiguous hold, stock flags | Messy fields/typos and suspicious entries handled | P — missing and suspicious fixtures verified; broader typo/layout coverage and real data B |
| G10 | S05: local persistent SQLite schema/seed | `tools.setup`, four exact seed rows | Queries return correct inventory and persist | V — `test_formats`, `test_bad_stock`, demo |
| G11 | S03/S06: quantity exceeding available stock | Aggregate item quantities, compare stock | 20 GadgetX vs 5 rejected | V — synthetic `test_bad_stock`, demo mismatch; INV-1002 B |
| G12 | S06: “unknown item” | Exact parameterized lookup | WidgetC rejected | V — `test_bad_stock`; INV-1008/1016 B |
| G13 | S06: “data integrity issue” | Positive quantity, valid amount/date | Negative/zero quantities rejected; invalid amount held | V — `test_bad_stock`, `test_amount_policy` |
| G14 | S03: “Simulate VP-level review with rule-based decision-making” | Opinion plus deterministic policy | Clean approve, mismatch reject, high-value hold | P — local substitute; live model B |
| G15 | S03: invoices “over $10K require additional scrutiny” example | Strict greater-than threshold; high-value hold | 10000.00 pays, 10000.01 holds | V — `test_amount_policy`; policy assumption documented |
| G16 | S03/S04: “reflection or critique loop”; “self-correction loops” | Verifier and single correction | First wrong opinion corrected; persistent disagreement blocks | V — `test_verifier_correction`, `test_verifier_exhausted` (mocked) |
| G17 | S04: “Function calling / tool use” | Actual SQLite handler; model-request protocol with call IDs | Local query executes, result tied to actual request; HTTP continuation correct | P — `test_live_transport_contract` intercepted, real API B |
| G18 | S04: “structured outputs” | Strict Pydantic and JSON schemas | Bad or unsupported output blocked | V local contract; live structured response B |
| G19 | S03/S07: approved → call mock payment | Local unique payment ledger | Approved run creates one receipt | V — `test_formats`, `test_duplicate_and_revision` |
| G20 | S03: rejected → “log the rejection with reasoning” | Structured status/reason codes/trace | Rejected no payment, reasons recorded | V — `test_bad_stock`, demo result |
| G21 | S04: “Run locally — no cloud deployment” | Local CLI and SQLite | Offline demo runs without API calls | V local; live exception requires confirmation |
| G22 | S04: “Assume no internet for external APIs — simulate everything locally” | Mock bank; offline mode; explicit live egress flag | No external calls offline; live blocked unless authorized | V offline and authorization test; interpretation of Grok exception B |
| G23 | S07: `python main.py --invoice_path=data/invoices/invoice1.txt` | Compatible CLI flag | Run individual CLI and batch | V — CLI batch executed; original path B |
| G24 | S07: “structured logs and results” | JSON results and minimized local traces | Inspect call IDs, status, timing | V — `docs/demo_results.json`, CLI output |
| G25 | S08: “public GitHub repository — GitHub only” | Source archive ready for user to review and publish | Public repo opens and instructions reproduce | B — not published; not a submitted solution |
| G26 | S12/S13: `invoice_1014.xml` | defusedxml path parser | Safe XML parses; entity attack refused | V — `test_formats`, `test_parse_failure`; actual XML B |
| G27 | S08: “Functionality” | Full offline workflow | All known synthetic dispositions | V synthetic; held-out suite B |
| G28 | S08: “Code Quality” | Modular code, typed contracts, tests and error codes | Regression passes and review | P — 46 tests pass; independent code review and fresh Windows install B |
| G29 | S08: “Agentic Sophistication” | Four roles, native custom tool calls, critique | Live trace includes real model requests | P — mock protocol only; live B |
| G30 | S08: “Shipping Mindset” | Small runnable MVP; no infrastructure or real payments | Quick reproducible local demo | V synthetic demo; candidate should run locally |
| G31 | S08: “Presentation” | README, demo, decisions, impact metrics | Candidate explains choices and shows actual run | P — docs included; candidate demonstration B |
| G32 | S08: “Above/Beyond” | Duplicate control, source lifecycle, adversarial tests | Duplicate and revision scenarios; revoked sources blocked | V — synthetic tests; actual fixture coverage B |
| G33 | S08: “UI/UX” | JSON CLI plus readable demo summary | Operator can interpret status and errors | P — CLI/demo present; no graphical dashboard or usability study |
| G34 | S12/S13: revised 1004 and alternate 1011/12/13 representations | Content hash separate from canonical invoice ID; revision hold | Same canonical cross-format duplicate; changed ID revision blocked | V — `test_cross_format_duplicate`, `test_duplicate_and_revision`; originals B |
| G35 | S04: use supplied sample inputs for testing | Held-out evaluation plan | Inspect and run all 20 original files with known validation expectations | B — user intentionally withheld contents |
| P01 | S10: scalable, flexible, adaptable, expandable, robust, plug and play | Sequential batch, adapters, settings, tests | Batch plus component substitution and load test | P — batch/adapters verified; concurrency, load, production scale untested |
| P02 | S10 §1: inventory each accessible file, flag gaps/conflicts | Intake and final filename inventory in conversation | Account for each input and missing material | V for screenshots; actual raw dataset B |
| P03 | S10 §1: requirement ID, exact requirement/source, design, acceptance, evidence/status | This matrix | Each rubric and major requirement traced | V documentation; verification status explicit |
| P04 | S10 §1: honor AI assistance, data handling, technology, submission | Local-only defaults; no keys, no public submission | Confirm employer/account policy | P — implementation safeguards; employer confirmation B |
| P05 | S10 §2: official current Grok model/API/tools/availability/data handling | README official links, model configurable, source comparison | Verify docs plus authorized live smoke | P — docs verified; account model availability and API B |
| P06 | S10 §2: compare native vs application orchestration and observable custom tools | Custom orchestration decision | Compare specific native limitations | V documentation; no native live test |
| P07 | S10 §2: interchangeable components, permissions and budgets | Parser registry, model interface, config, tool registry | Substitute adapter; scoped calls; bounded loops | V for mocks; hard monetary cap and production rate limiter N |
| P08 | S10 §2: distinguish Grok chat/Build vs runtime; exact setup | README Windows/Linux instructions | Follow setup and independently run | P — tested Linux env; user machine B |
| P09 | S10 §2: credentials server-side, out of chat, source and logs | Environment variable only, .gitignore, no prompt logging | Test egress gate and request body secret exclusion | V tested; comprehensive secret scan/DLP N |
| P10 | S10 §3: fewest meaningful agents; application controls routing, permissions, handoffs, retries, completion | Four roles and deterministic executor | Observe each stage and failure routing | V offline; actual live B |
| P11 | S10 §3: each agent purpose, inputs, tools, sources, schema, failure | README and `contracts.py` | Validate role and output contracts | V local; structured handoff envelope is workflow state, not separately validated transport |
| P12 | S10 §3: parallel independent tasks where useful, step/latency/cost limits | Sequential dependent stages; batch sequential; max calls/output/time | Budget behavior and load | P — bounded calls/config; no parallel workload test, hard deadline/dollar cap N |
| P13 | S10 §3: trace input through retrieval, handoffs, actual functions and final verification | `demo_results.json` | Trace actual inventory handler and mock payment | V offline; live trace B |
| P14 | S10 §4 Ingest: actual formats, originals, normalize and anchors, preserve headers/units/dates | Five parsers, SHA-256 originals and passages | Each format known result and locator | V for synthetic formats; OCR not bundled; actual layouts B |
| P15 | S10 §4 Ingest: corrupt/encrypted/unsupported/unreliable input and resolution | Parse fail-closed; scanned/encrypted PDF messages | Invalid file and malicious XML held | P — corrupt/unsupported tests pass; encrypted/scanned PDF manual checks not exercised |
| P16 | S10 §4 Refresh: approved sources, IDs/versions/effective dates/refresh/approval/scope | Explicit source ingestion, refresh/revoke CLI; source status & version hash | New version searchable before old superseded | V — `test_source_refresh_transaction`, `test_revoked_source` |
| P17 | S10 §4 Refresh: dedup, exclude superseded/revoked, latest applicable, flag stale/conflicts | Hash dedup, active check and effective date, conflict hold | Old unavailable; future version blocked | P — explicit refresh tested; historical as-of search, age expiry/automatic freshness N |
| P18 | S10 §4 Retrieve: only authorized scope/version, right method, fact coverage | Full bounded invoice by ID; exact stock query; policy snapshot | Wrong source/field/call rejected | V synthetic; no generic semantic search/rephrasing (not needed here) |
| P19 | S10 §4 Answer/verify: source/locator per material claim, deterministic checks | Field evidence and snapshot references; strict expected decision | Wrong field value/locator and unsupported opinion held | V synthetic; no broad citation entailment benchmark |
| P20 | S10 §4 Answer/verify: missing evidence → specify needed info, pause and resume; outages separate | Held statuses, error codes and retry by rerun | Missing date vs permanent DB failure | P — rerun supported, no persisted checkpoint/resume UI; human repair flow N |
| P21 | S10 §5 Access before retrieval, recheck before model/user | Approved root, source scope/status checks, scoped tools | Unauthorized path and revoked source denied | V single-user scope; no multi-user auth or authorization at exported file level |
| P22 | S10 §5 Treat untrusted docs/tool results as data; no permissions or secret exposure | Role separation, strict tools, suspicious pattern guard, limited logs | Malicious document and unauthorized calls | V observed fixtures; not universal injection/leak guarantee |
| P23 | S10 §5 Hosting/retention confirmation before transmission | Offline default and explicit live authorization flag | Live blocked by default | V gate test; actual approval/retention B |
| P24 | S10 §5 Function registry: name, handler, backing system, permissions, schemas and call IDs | `Registry`, Lookup/Stock contracts; payment not model-accessible | Malformed/scope/permission tests, actual local results | V inventory tool; payment separate internal executor, not general tool registry |
| P25 | S10 §5 Read-only except authorized writes; validated returned results | Read-only stock; authorized local index/log/payment writes | Unauthorized payment blocked; ledger unique | V — `test_tool_permission`, duplicate test |
| P26 | S10 §5 Distinguish input/retrieval/tool/internal failures | Structured error categories | Corrupt/unauthorized/bad call/internal failures held | P — broad input/evidence gap shares one code, invalid tool input shares it too |
| P27 | S10 §5 Bounded recovery using trusted runbook, verify recovery | SQLite locked-read retry once; no agent code modification | Transient success vs permanent hold | V — `test_transient_recovery`, `test_permanent_failure`; runbook below |
| P28 | S10 §6 MVP then expand, evaluations after changes | Synthetic fixture suite, tests, demo | Run tests after modifications | V — actual final local test output |
| P29 | S10 §6 Cover normal, missing/ambiguous/stale/conflict, parse, unauthorized, injection, malformed tools, recoverable failure | Tests listed above | Known outcomes and sources | P — 46 synthetic cases; expiry age, broad red-team suite and held-out data B/N |
| P30 | S10 §6 Measure retrieval, citations, asks, tools, leakage, latency/cost | Known expected results, wrong locator, permissions, trace timing | Expected status and local evidence; live usage | P — demo metrics/negative tests; full retrieval precision/recall, leak benchmark, live cost B/N |
| P31 | S10 §6 Pass criteria explicit; zero observed leaks not universal | Evaluation report | All deterministic tests; zero prohibited mock payment on negative fixtures | V for tested fixtures; no claim of universal safety |
| P32 | S10 §6 Separate mocked from verified live Grok | Offline mode label; intercepted HTTP test distinct | Live record actual API responses | V distinction; actual Grok B |
| P33 | S10 §6 deliver runnable prototype, README, config, demo, evaluation, matrix | Archive contents | Unzip/run tests/demo | V local; Windows and case files B |
| P34 | S10 §6 show adding new source/tool without rewriting workflow | README extension instructions and parser map | Add test source and handler | P — five adapters and model substitute exercised; new generic tool requires extending scope contract |
| P35 | S10 §6 only verified with actual output/test, specific commands for blockers | README and evaluation | Compare evidence with status | V documentation; remaining B/N clearly stated |

The rows above are the 2 December 2026 V1 matrix. Phase 0 later reproduced the synthetic suite on Windows: 46 tests passed and the demo was 6/6. That reproduction does not verify live Grok or the original invoices. P08 and P33 remain blocked for those two items. Milestone A.1 later live-verified an isolated synthetic connectivity probe. That result is recorded in `docs/evidence/milestone_a1_live_summary.json`. It does not change these historical labels and does not live-verify invoice processing.

## Phase 1 status words

New work uses: planned, implemented, offline-verified, mocked-verified, live-verified, held-out-verified, and blocked. Historical V, P, B, and N labels stay on the rows above.

## Approved corrections and milestones

Corrections approved 3 December 2026. None of the behavioral corrections are implemented. Milestone A records them and does not change application logic.

| ID | Correction or milestone | Acceptance | Phase 1 status |
|---|---|---|---|
| M-A | Engineering instructions, environment record, reproducible pins, publication corrections | 46/46 tests, 6/6 demo, no behavior diff | implemented; Milestone A rerun passed 46 tests and 6/6 demo outcomes |
| M-A1 | Synthetic nonsensitive connectivity check before behavioral work: authenticated access, grok-4.7 or a documented alternative, Responses API, structured outputs, custom function calling, matching call-id continuation, usage metadata | Provider metadata recorded, or a blocker recorded with no offline fallback | live-verified on 4 December 2026 within this isolated synthetic connectivity scope. Operator-supplied summary: `docs/evidence/milestone_a1_live_summary.json`. Mocked tests in `tests/test_grok_connectivity.py` remain separate and are not that provider evidence. Milestone E remains separate |
| M-B | Flexible extraction and retrieval with independent evidence checks | Unfamiliar layouts and misleading quotations hold or pass only with source support | accepted within the tested offline and mocked scope. History remains visible: first run 96/96 and demo 6/6; first audit failed 10/10, then passed 10/10 at suite 116/116; reinspection failed 7/7, then passed. Independent acceptance: 124/124 in 2.81 seconds, 17/17 audit and reinspection tests, demo 6/6, both SHA-256 hashes matched, no live API call, and no original invoice access. Not live-verified. Milestone A.1 does not verify extraction. Original invoices remain unevaluated. Observed tests are not a universal guarantee |
| M-C | Independent approval and verifier; application still owns mandatory policy | Model cannot loosen a mandatory reject; clean disagreement holds; each line quantity is judged before aggregation; payment requires consistent, evidenced approve responses | accepted within the tested offline and mocked scope. History remains visible: pre-audit suite 144/144; independent audit failed 8/8, then passed 8/8 after the four corrections; local suite 155/155 in 12.17 seconds. Independent acceptance: 155/155 in 4.37 seconds, Milestone C audit 8/8, combined Milestone B and C independent audits 25/25, demo 6/6, all three independent SHA-256 hashes matched. The mocked critique helper gained only the `high-value-threshold` rule reference; no behavioral assertion was weakened. Not live-verified. Original invoices remain unevaluated. Raw untrusted model feedback remains in diagnostic traces for Milestone D. Milestone E must separate injected transports from provider execution and must verify live approval, critique, structured outputs, and evidence coverage |
| M-D | Revisions, collision review, unique payments | Tests below, including concurrent attempts | planned. Milestone C leaves raw untrusted model feedback in diagnostic traces. This milestone must address log minimization, sanitization, and unnecessary disclosure |
| M-E | Full synthetic multi-agent Grok workflow, clean and negative | Provider responses, latency, tokens, and cost; no unauthorized payment | blocked until executed; A.1 and accepted Milestone C do not close E. Mocked transport injection can emit `provider_transmission_attempted` and `provider_response_received`. Those labels are not genuine provider execution and must be separated from provider-response evidence. E must verify actual Grok approval and critique behavior, structured-output compatibility, and evidence-coverage compliance. Full live invoice processing and original assessment invoice evaluation remain unverified |
| M-F | Streamlit on the same workflow | Offline rerun does not double-pay; live control waits for E | planned; may proceed offline after authorization even if E is outstanding |
| M-G | Expanded regression | Targets below, quoted from an actual run | planned |
| M-H | Twenty original documents | Initial score saved before any targeted fix | blocked until a separate authorization |
| M-I | Final audit | Matrix matches artifacts; no production claim | planned |
| C01 | Vendor-scoped identity plus a pre-payment collision hold. Do not assume spelling variants are different obligations. Do not auto-merge vendors or aliases. | Identical ids with different vendors; minor spelling variations; cross-format equivalents; changed content; concurrent duplicate attempts | planned |
| C03 | Item typo suggestions are not payable mappings. Unknown items still fail inventory validation. | A plausible unknown name cannot be paid through fuzzy matching | implemented for item names; offline-verified. The original token is preserved and a unique edit-distance hint is nonbinding. Vendor alias merging remains Milestone D |
| C04 | If live Grok is unavailable, keep the blocker and continue authorized offline work. Never silently fall back. | Mode label stays distinct; live rows stay unverified without provider responses | planned; V1 already holds unauthorized grok mode |

## Engineering acceptance targets

These targets are project criteria, not Galatiq rubric weights. A zero in the current suite is not a universal guarantee.

| Target | Required | Evidence at Milestone A |
|---|---|---|
| Critical regression tests | 100 percent passing | Phase 0: 46/46. Milestone A rerun is in `docs/environment.md`. |
| Incorrect mock payments in known negative tests | zero | V1 assertions. Not a universal guarantee. |
| Duplicate mock payments in tested scenarios | zero | V1 duplicate tests. Concurrent case is planned, not yet tested. |
| Unauthorized tool executions in tested scenarios | zero | V1 permission tests. |
| Unauthorized evidence disclosures in tested scenarios | zero | V1 path and secret-string assertions. Not comprehensive DLP. |
| Unsupported verified material claims in evaluated outputs | zero | V1 false-extraction and wrong-locator tests. Broader coverage is planned. |
| Required field evidence coverage for payable invoices | 100 percent | V1 payable fixtures cite field evidence. Phase 1 coverage rules are planned. |
| Required file formats | five of five | TXT, PDF, CSV, JSON, XML on synthetic fixtures. |
| Original assessment documents | twenty of twenty after authorization | Blocked. Zero of twenty evaluated. |
| Live latency, token usage, and measurable cost | recorded and reported | Recorded for the isolated connectivity probe on 4 December 2026: combined HTTP latency 3546.85 ms, 4246 input tokens, 154 output tokens, 4400 total tokens, token-based estimate $0.009416, provider-reported cost $0.004232 from 42320000 ticks. Combined HTTP latency is not end-to-end time. This is not a full workflow measurement, a zero-data-retention claim, or a verified spending cap. Mocked tests do not count. Milestone B adds no live measurement. |

## Runbook for the implemented recovery

Trigger: `sqlite3.OperationalError` containing `locked` during a read-only inventory lookup. Action: wait 50 ms, repeat that same authorized query once; never retry a payment as part of this runbook. Verification: returned records validate against the requested item set, schema and nonnegative stock, then the final payment gate rechecks inventory. If the repeat fails, record internal failure and hold. This is an application-authored trusted runbook, not instructions retrieved from an invoice. The recovery test injects one transient lock and verifies a successful replay; another test injects persistent locks and verifies no payment.
