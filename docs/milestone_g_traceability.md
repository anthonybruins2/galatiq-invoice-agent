# Milestone G requirements traceability

Retrieved 7 December 2026 from the public case README at `https://github.com/galatiq-ai/galatiq-case-invoices/blob/main/README.md` and the filename listing of `data/invoices`. File bodies were not downloaded. The 2 December matrix in `docs/requirements.md` stays as history. Where that matrix quoted a source file that is not in this workspace, this record uses the README retrieved above.

The job description `FDE JD Updated.pdf` describes Galatiq's stack. It is not the invoice case. Recruiter email and the original directory screenshots are not in the workspace. Their earlier short quotations are not reused as proof.

Status labels: implemented, offline-verified, mocked-verified, live-verified, held-out-verified, partially satisfied, not implemented, blocked, not applicable.

## Official requirements

| ID | Original requirement | Implementation | Tests and synthetic evidence | Status | Limitation and next action |
|---|---|---|---|---|---|
| OFF-01 | "working prototype — not just designs or slides" | `main.py`, `streamlit_app.py`, `Workflow.run` | Demo 6/6; live interface retest 2/2 | Live-verified for two synthetic invoices | Original dataset not run. Milestone H |
| OFF-02 | Ingestion extracts Vendor, Amount, Items with quantities, and Due Date from PDFs and text | `acme/evidence.py`, `acme/extraction.py`, `acme/verification.py` | `tests/test_workflow.py`, `tests/test_milestone_b.py`; demo five formats | Offline-verified on synthetic files. Live-verified on `clean.txt` and `mismatch.json` | Original layouts are held out |
| OFF-03 | "unstructured text, typos, missing data, and potentially fraudulent entries" | Missing and conflicting evidence holds. A spelling suggestion is not a payable mapping | `test_missing_date`, `test_false_extraction`, unknown-item tests in `tests/test_milestone_b.py` | Partially satisfied | No claim that every messy original layout will pass. H records the first result before any fix |
| OFF-04 | Validate against the SQLite inventory | `acme/tools.py` `lookup_inventory` | Tool permission and stock tests; live retest returned stock 15 and 5 | Live-verified for the two synthetic lookups | Inventory is read-only and is not decremented |
| OFF-05 | Quantity above stock is flagged. The README names INV-1002, 20 GadgetX against stock 5 | Policy in `acme/workflow.py` | Demo `mismatch.json`; live retest DEMO-002 `rejected` / `stock_mismatch` | Live-verified on the synthetic mismatch. The named original file is not verified | Do not treat the synthetic file as INV-1002 |
| OFF-06 | Unknown item is flagged. The README names INV-1008 and INV-1016 | Exact SQL. Unknown names fail | Milestone B unknown-item test | Offline-verified on a synthetic unknown name | Original files not opened |
| OFF-07 | Zero-stock or suspicious item is flagged. The README names INV-1003 and FakeItem stock 0 | Seed and stock policy | Synthetic zero-stock coverage in the workflow tests | Offline-verified on synthetic fixtures | Original INV-1003 not opened |
| OFF-08 | Negative quantity is a data-integrity failure. The README names INV-1009 | Nonpositive quantity rejects | Workflow quantity tests | Offline-verified on synthetic quantities | Original INV-1009 not opened |
| OFF-09 | "Simulate VP-level review" and invoices over $10K require additional scrutiny | `acme/review.py` and the application policy. Exactly 10000 uses ordinary rules | `test_amount_policy`; live retest policy `allow` and `reject` | Live-verified on two synthetic amounts, both below the threshold | No live invoice above $10,000 has been run |
| OFF-10 | "reflection or critique loop" | One approval correction, then hold on persistent disagreement | `test_verifier_correction`, `test_verifier_exhausted`; live clean invoice used one review correction | Live-verified for that one correction. The exhausted-disagreement path is offline-verified | The application, not the model, decides payment |
| OFF-11 | Approved invoices call a mock payment | `acme/ledger.py` `commit_simulated_payment`. The model cannot call it | Payment and duplicate tests; live receipt `mock-f27566cb02a946d482abbed779381976` | Live-verified for one simulated payment | No bank payment exists |
| OFF-12 | Rejected invoices log the rejection with reasoning | Status, reason code, and trace | Demo mismatch; live DEMO-002 | Live-verified for `stock_mismatch` | The log is local |
| OFF-13 | Use Grok through the xAI API. Other models are acceptable without a key | `acme/model.py`, model `grok-4.7`, `POST https://api.x.ai/v1/responses` | Milestone E and the F retest. A.1 is only the connectivity probe | Live-verified for the synthetic workflow | The README sample names `grok-3` and `from xai import Grok`. That sample client is not the runtime |
| OFF-14 | Multi-agent orchestration by a framework or a custom solution | Custom routing in `acme/workflow.py`: extraction, validation, approval, critique, then the payment executor | Traces show separate role starts. Live retest had 7 and 5 calls | Live-verified on the two synthetic invoices | Native multi-agent mode is not used because it does not provide the client-side inventory tool |
| OFF-15 | Function calling, structured outputs, and self-correction | Responses tool call for `lookup_inventory`, Pydantic schemas, one bounded correction | `test_live_transport_contract` is mocked. Provider evidence is Milestone E and the F retest | Live-verified for the synthetic calls. Mocked tests are not this status | A mocked event name is not a provider response |
| OFF-16 | "Assume no internet for external APIs — simulate everything locally" and also use Grok | Offline is the default. Live mode is explicit and does not fall back | Offline suite; authorization hold; live runs labeled `grok_live` | Partially satisfied | The two sentences conflict. The application keeps both paths and labels them. It does not satisfy a reading that forbids every network call |
| OFF-17 | Python, run locally, no cloud deployment | Local CLI, SQLite, and Streamlit | `docs/environment.md` | Offline-verified setup. Live calls leave the machine only in the explicit mode | No cloud deployment was added |
| OFF-18 | Use the sample invoices in `data/invoices` | The path is supported by `main.py --batch` | No test uses those files | Blocked | Copy and evaluate only after Milestone H authorization. Do not tune to their names |
| OFF-19 | Seed WidgetA 15, WidgetB 10, GadgetX 5, FakeItem 0 | `acme/tools.py` setup | Inventory tests and the live stock figures | Live-verified for WidgetA and GadgetX on synthetic invoices | The other two seed rows are offline-verified |
| OFF-20 | `python main.py --invoice_path=data/invoices/invoice1.txt` | `main.py` accepts `--invoice_path` | CLI tests use synthetic paths | Offline-verified for the flag | The example filename is not one of the 20 files |
| OFF-21 | Structured logs and results | JSON result, minimized run trace, and the interface exports | `docs/demo_results.json`; F exports | Live-verified in the retest exports | Run files omit the receipt body. The ledger holds the receipt |
| OFF-22 | Evaluation: Functionality, end to end | The same workflow for CLI and screen | Synthetic and live synthetic dispositions | Partially satisfied | The provided 20 files have not been processed |
| OFF-23 | Evaluation: Code quality, tests, errors, observability | Packages, pytest, reason codes, traces | 207 passing tests | Offline-verified | A passing suite is not a production claim |
| OFF-24 | Evaluation: Agentic sophistication | Separate roles, tools, and one correction | Live traces, not mocked event names | Live-verified on the synthetic workflow | Not verified on the original files |
| OFF-25 | Evaluation: Shipping mindset, a useful MVP | CLI, local screen, pins, and docs | The accepted milestones A through F | Partially satisfied | Publication and the original dataset remain |
| OFF-26 | Evaluation: Presentation and business impact | README and `docs/evaluation.md` | Measured synthetic cost and time are recorded | Partially satisfied | The business framework is prepared for completion after H. Two invoices are not savings |
| OFF-27 | Evaluation: UI/UX | ACME Invoice Intelligence | Offline browser session and the live retest | Live-verified for the synthetic screen | No separate usability study |

## Official optional items

| ID | Original wording | Status | Next action |
|---|---|---|---|
| OPT-01 | "You may extend the seed data" | Not implemented | Not required. The four official rows are the seed |
| OPT-02 | Optional price or vendor tables "if you want" pricing or vendor validation | Not applicable as a requirement | No official price or vendor master was provided |
| OPT-03 | "Above/Beyond" additional features | Implemented beyond the minimum: vendor-scoped identity, revision authorization, and the local screen | Keep them. Do not add more scope before H |

## Submission artifacts

| ID | Requirement | Status | Next action |
|---|---|---|---|
| SUB-01 | "public GitHub repository — GitHub only" | Blocked | Publish only after a separate operator approval |
| SUB-02 | A reviewer can run the prototype from the repository | Implemented in README, `requirements.lock.txt`, and `config.example.json` | The reviewer still needs Python and, for live mode, a local key |
| SUB-03 | The 20 case files are the test inputs | Blocked | They are not in `data/invoices`. Milestone H copies and evaluates them |

## Case facts

The README background states "$2M/year" manual-processing losses, a "30% error rate", and "5-day processing delays". These are the official case baseline. They are not measured results. The current process in the case is email PDFs, manual extraction, a legacy inventory database, VP approval by email, and a banking API. The prototype simulates the inventory, the VP rule, and the payment. It does not connect to a bank.

The official validation table is a partial answer key. It states validation outcomes for INV-1001, 1002, 1003, 1004, 1006, 1008, 1009, and 1016. It does not state field values, amounts, or whether a validation pass must become a payment when another rule applies. "Passes validation" is not by itself a payment instruction. Expected outcomes for the other files are unknown.

The directory listing, retrieved without file bodies, has 20 files and 16 base identifiers, 1001 through 1016. Alternate representations are `invoice_1011`, `invoice_1012`, and `invoice_1013`. `invoice_1004_revised.json` is a separate file from `invoice_1004.json`. `invoice_1014.xml` is present even though the README prose lists PDF, CSV, JSON, and TXT. The sizes are in `docs/milestone_h_plan.md`.

## Operator design objectives

Source: the operator's engineering instructions in `AGENTS.md` and the milestone authorizations. These are not Galatiq rubric rows.

| ID | Objective | What the application does | Demonstrated behavior | Limitation |
|---|---|---|---|---|
| PER-01 | Scalability | Sequential batch, bounded calls, one SQLite file | Two-invoice live batch and the six-case demo | This is not measured high-volume capacity |
| PER-02 | Flexibility | Five parsers and a configurable model | Synthetic TXT, PDF, CSV, JSON, and XML | An unseen layout holds until verification accepts its quotes |
| PER-03 | Adaptability | Offline substitute and explicit live adapter behind one workflow | The same screen ran both modes | Live mode never silently becomes offline |
| PER-04 | Expandability | Parser, tool, and model interfaces | Documented extension points | A new tool still needs an explicit permission scope |
| PER-05 | Robustness | Fail closed, unique payment, one bounded retry | Failed live calls held and did not pay. The retest paid once | Unknown HTTP status on the first live interface batch |
| PER-06 | Plug-and-play use | CLI and a local screen over the same workflow | Offline and live synthetic sessions | The operator still sets the config path and key |
| PER-07 | Maintainability | Pinned dependencies, contracts, and tests | 207 passing tests | Shared files contain more than one milestone |
| PER-08 | Explainability | Evidence, reason codes, stages, and traces | Exports show the decision and its evidence | Minimized run files do not repeat the receipt |
| PER-09 | Measurability | Application time, provider latency, tokens, and cost ticks | The retest recorded all four | Partial usage must not be reported as zero or as the full bill |
| PER-10 | Evidence-grounded accuracy | A quote must contain the value, and inventory must match SQL | 12 of 12 synthetic field instances in the retest | That rate is not original-invoice accuracy |

## Engineering acceptance criteria

Source: `AGENTS.md`, not the case README.

| ID | Criterion | Status |
|---|---|---|
| ENG-01 | Critical regression tests pass | Offline-verified. 207 passed |
| ENG-02 | No incorrect mock payment in the known negative tests, and none in the live synthetic mismatch | Offline-verified and live-verified for those cases |
| ENG-03 | No duplicate payment in the tested scenarios | Offline-verified, including the concurrent test |
| ENG-04 | No unauthorized tool execution in the tested scenarios | Offline-verified |
| ENG-05 | Payable invoices in the evaluated outputs cite required field evidence | Live-verified for the one paid synthetic invoice. Not held-out-verified |
| ENG-06 | Five file formats | Offline-verified on synthetic files |
| ENG-07 | Twenty original documents | Blocked. Zero evaluated |
| ENG-08 | Live latency, tokens, and cost recorded | Live-verified for A.1, Milestone E, and the F retest. Each record stays separate |

## Gaps that remain

No submission-blocking functional defect was found in the accepted workflow. The unpublished repository and the unevaluated original invoices are the remaining official steps. Both wait for operator authorization. Optional seed and price tables are not required.
