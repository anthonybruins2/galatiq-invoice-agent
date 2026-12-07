# Submission requirement matrix

Source of the requirements: the public case README at revision `2f150152b962ccd24b35e515e56b04f673d410bc`, https://github.com/galatiq-ai/galatiq-case-invoices. This matrix does not assign an official grade. Status words describe the implemented prototype.

| Requirement | Implementation | Tests and evidence | Status | Limitation |
|---|---|---|---|---|
| Local Python prototype | `main.py`, `streamlit_app.py`, `acme/` | Offline demo and CLI smoke on `data/fixtures/clean.txt` | Satisfied | Single process and local SQLite |
| Invoice ingestion | `acme/evidence.py` stores original bytes and passages | Format tests and the twenty-document website run | Satisfied | No OCR for a PDF with no text |
| Required fields | Invoice id, vendor, amount, items, quantities, due date in `acme/extraction.py` and `acme/verification.py` | Field evidence on payable invoices 64/64 in the website session | Satisfied when the source supports the field | Three case invoices stay incomplete and held |
| TXT, PDF, CSV, JSON, XML | Parsers in `acme/evidence.py` | Five of five formats in the website batch | Satisfied | Other formats hold |
| Authoritative SQLite inventory | `acme/tools.py` seeds WidgetA 15, WidgetB 10, GadgetX 5, FakeItem 0 | Tool permission tests and live `lookup_inventory` calls | Satisfied | Stock is not decremented |
| Inventory validation | `mandatory_outcome` for complete invoices; `partial_line_facts` for incomplete ones | Complete validation 17/19 and partial findings 2/2 | Satisfied, with partial results labeled incomplete | Partial findings do not pay and are not a full validation |
| VP-style approval | Approval role in `acme/model.py`, gated by `acme/workflow.py` | Agreement 16/16 on completed reviews | Satisfied | The role recommends. It does not pay |
| High-value review | Amounts above $10,000 hold in `acme/review.py` | Policy tests; threshold shown as $10,000.00 | Satisfied | Exactly $10,000 uses ordinary rules |
| Independent critique | Critique role, separate call and schema | Disagreement tests; live agreement 16/16 | Satisfied | One correction, then a hold if they still disagree |
| Bounded self-correction | One extraction repeat and one review correction | Final session: 2 extraction repeats, 0 review corrections | Satisfied | Not an open-ended repair loop |
| Tool calling | `lookup_inventory` only, executed by the application | Tool-scope tests and provider traces | Satisfied | Payment is not a model tool |
| Structured outputs | `acme/contracts.py` | Invalid-output tests hold the invoice | Satisfied | A schema failure is a hold, not a guess |
| Genuine Grok execution | `grok-4.7` through `POST https://api.x.ai/v1/responses` | Website session: 87 responses, 0 failures, $0.484174 | Satisfied for that session | Offline mode is a separate, labeled substitute |
| Multi-agent orchestration | Custom workflow with extraction, approval, and critique | `docs/architecture.md` and the live traces | Satisfied as a custom orchestrator | Not LangGraph, CrewAI, or AutoGen |
| Simulated payments | `acme/ledger.py` | Seven receipts, $36,300.00, zero incorrect payments | Satisfied | Not a bank transfer |
| Logged rejections and holds | Reason codes, traces, and the website panels | 7 rejections and 4 holds in the website session | Satisfied | Logs can contain invoice data and should stay private |
| Required CLI | `python main.py --invoice_path=...` and `--batch` | Smoke run paid the synthetic fixture | Satisfied | The verified command uses the virtualenv interpreter |
| Streamlit website | `streamlit_app.py` on the same workflow | Operator ran all twenty invoices in the browser | Satisfied | Local single-user screen on the same workflow |
| Public GitHub submission | Remote `https://github.com/anthonybruins2/galatiq-invoice-agent.git` | The remote exists. The documentation release has not been pushed | Not completed | Visibility and the default-branch update still require the operator's approval |

## Official validation examples

| Case example | Measured result |
|---|---|
| INV-1001, INV-1004, INV-1006 within stock | Validation passed and a simulated payment was recorded |
| INV-1002 quantity above stock | Rejected for stock mismatch |
| INV-1003 FakeItem | Partial finding: quantity 100, stock 0, due date unresolved, disposition held |
| INV-1008 and INV-1016 unknown items | Rejected for unknown item |
| INV-1009 negative quantity | Partial finding: WidgetA quantity -5, stock 15, required fields unresolved, disposition held |

The case table asks for those inventory flags. It does not define the payment disposition. The holds on INV-1003 and INV-1009 follow the evidence rule. The comparison reference is operator-approved and AI-assisted. It is not Galatiq's official final payment key.

## Grading categories

These are observations, not grades or weights.

| Category | What a reviewer can check |
|---|---|
| Functionality | CLI, offline demo, and the live website session cover ingest, validate, approve, critique, and simulated pay or reject |
| Code quality | 259 passing tests, strict schemas, and a payment path with explicit failure cases |
| Agentic sophistication | Three model roles, structured outputs, one inventory tool, and bounded correction, with policy kept outside the model |
| Shipping mindset | Earlier failed runs are retained, and the last code change stopped at the corrections required for the website session |
| Presentation | README, architecture, business impact, and the public evaluation summary |
| Above and beyond | Evidence anchors, duplicate and revision controls, pacing, partial findings, and read-only scoring |
| UI/UX | One batch action, visible order and configuration, and separate panels for evidence, inventory, agents, and payment |

## Optional case ideas that were not built

The case allows extra inventory columns, price checks, and common agent frameworks. This prototype does not add price or vendor master data, and it does not adopt a framework. Those omissions are deliberate. The payment gate and the SQLite lookup were the requirements that needed to stay obvious.
