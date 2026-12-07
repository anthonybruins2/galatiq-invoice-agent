# Milestone B — extraction, retrieval, and evidence verification

Milestone B makes familiar and unfamiliar invoices pass through the same evidence check. The deterministic parser remains a corroborating reader for the layouts it already understands. It is no longer the only way a cited field can be accepted. Acceptance still requires the application to re-read the authorized source.

The expected dispositions were written in `docs/milestone_b_expected_outcomes.md` before this behavior was implemented. This file describes the implementation. Milestone A.1 live connectivity does not verify it. No original assessment invoice was opened.

## Previous behavior

V1 ingestion parsed TXT, PDF, CSV, JSON, and XML into anchored passages and stored the original bytes by SHA-256. The offline extractor accepted only a small label set and a line pattern such as `WidgetA x 2`. The workflow then required the model proposal to canonicalize to that same invoice and to use the same anchors. A correct citation of an unfamiliar label was rejected because the parser had not produced the same field. A citation of the right number from the wrong line could also survive a loose substring check unless the anchor comparison caught it.

That rule was predictable for the original fixtures. It could not accept a balance-payable label, a remittance date, or a nested product description without pretending those strings were the old labels.

## Implemented behavior

The application still owns routing, tool permission, policy, and payment. The extraction stage now has four pieces:

1. `acme/evidence.py` parses the five formats, stores the original bytes, and records source status, scope, and effective date. `describe` exposes that metadata. `get` still refuses revoked, superseded, foreign, and not-yet-effective sources.
2. `acme/retrieval.py` builds a normalized passage for each anchor: source id, content hash, version (the content hash), type, status, effective date, text, label, value, row or path group, and the neighboring lines. Retrieval returns the whole authorized invoice when it fits `retrieval_budget_chars` (default 24,000). Above that budget it keeps labeled passages and their row or path siblings, marks the selection incomplete, and the workflow stops before the model is called.
3. The extraction agent, or the offline role reader, proposes an `Invoice`: invoice id, vendor, amount, due date, and each item with its quantity. Each fact carries an anchor and a quote. The model cannot create a source id, a permission, or a version.
4. `acme/verification.py` accepts the proposal only after the checks below. The workflow then continues to the existing inventory, approval, verifier, and mock-payment gate. `continue_to_validation` means extraction found a complete supported reading. It does not authorize payment.

No vector database or embedding service was added. For these invoices, sending the whole authorized document with its locators keeps a quantity on the correct row. A partial index would risk paying from an omitted line. The tradeoff is that an invoice over the retrieval budget is held instead of partially approved.

Inventory rows and the approval policy are still separate from invoice passages. Stock is not treated as the quantity ordered.

## Source checks

Before retrieval, and again immediately before extraction, the workflow reloads the source and checks that it is the active `invoice:local` version. The verifier repeats that check:

- The cited source id must be the authorized invoice. A different id is `cross_invoice_evidence`.
- `revoked` and `superseded` sources fail with those codes.
- Any other inactive status, or a different scope, is `unauthorized_source`.
- An effective date after the current UTC day is `future_effective_source`.

Passages from another invoice are not included in the extraction payload. A marker placed only in a second file must not appear in the first file's model input or result.

## Verification

For every required field the verifier uses the passage text, not the model's confidence:

1. The anchor exists in the authorized source.
2. The quote occurs in that passage, and the proposed value occurs in the quote.
3. The label or line pattern has the required role. Payable labels include amount, total, balance payable, and total amount due. Subtotal, tax, unit price, and note do not. Due labels include due date and remittance due. Invoice date, ship date, and a bare `Date` do not. Vendor labels include vendor and seller. Customer, recipient, and ship-to do not.
4. Money values compare as `Decimal` without rounding to force a match. Dates use ISO, `M/D/YYYY`, and English month names. Text matches the source token exactly.
5. An item and a quantity must come from the same line pattern, the same CSV row or structured group, or adjacent labels on the same PDF page. Each citation is consumed once. A later quantity does not pair with an earlier item across a section.
6. A second payable amount, vendor, invoice id, or due date with a different value is a conflict even when the proposal cites one of them.
7. The proposal must cover every item pair found in the document. One valid line does not prove the item list is complete.
8. After those checks, the existing canonical amount, date, and identity rules still apply.

If the strict parser also produces a canonical invoice, the verified reading must match it, including anchors. Disagreement holds. If the strict parser cannot produce one, a proposal that passes the checks above can continue.

A legacy corroboration failure is not a model failure. The messages `item without quantity` and `quantity without item` mean the old aliases did not understand a supported label arrangement, such as `Item` followed by `Units Ordered`. When the model has already returned a proposal, that proposal stays in place and is checked independently. It is not replaced by an offline or flexible reading. The flexible reading is used only when the model is exactly the offline reader and that reader itself returned no proposal. Conflicting values, unsupported currency, invalid values, incomplete item coverage, and security failures are not layout gaps and still block.

A failed model execution is separate. A request that fails, or output that does not validate, stays held with `model_failure`. Offline extraction is not substituted for it.

The role list is bounded. A label outside it, or a relationship the group and line rules cannot see, stays unresolved and the invoice holds. This is not a claim that an arbitrary unseen layout would pass.

## Independent audit corrections

The first Milestone B implementation passed its own 96 tests and the 6-outcome demo. That result remains true and is recorded separately in `docs/evaluation.md`. It did not detect the following defects. Before these corrections, the unchanged independent audit failed 10 of 10 in 2.60s: nine invoices were paid, and one valid mixed-label invoice was held.

| Finding | Root cause | Correction |
|---|---|---|
| B01, unrecognized item records | A pipe-separated line and a `part`/`count` object were outside the line rules, so one recognized line was treated as complete coverage | Those records are material and unresolved. The invoice holds with `incomplete_item_coverage`. `part` and `count` are not added as payable aliases |
| B02, repeated citations | Line comparison used a set, so two citations of one anchor collapsed to one line. Ungrouped item and quantity labels paired across later text | Comparison keeps multiplicity. The same anchor cannot support two lines. Distinct anchors still can. Ungrouped labels pair only when they are adjacent and on the same PDF page |
| B03, terminal labels | `id` and `amount` were classified from the last path segment, so `$.customer.id` became the invoice id and `$.items[0].amount` became the payable total | Parent path scope separates invoice, line, and party fields. A missing invoice id or payable total is not inferred |
| B04, other money and currency | `Outstanding balance` and `Invoice currency` were ignored because they were not the exact payable or currency labels | A label containing `currency` is a currency field. Non-USD holds. A balance, amount, total, or payable label that is neither an accepted payable role nor an accepted non-payable role holds as `unresolved_financial`, whether or not its value parses as a plain decimal |
| B05, legacy layout gap | `Item` plus `Units Ordered` raised `item without quantity` inside the offline reader, before flexible verification | That exact gap, and `quantity without item`, are layout limitations. A proposal already returned by the model is verified and is not replaced. Flexible extraction runs only for the exact offline reader when it has no proposal of its own. A failed or invalid model request does not fall back |
| B06, transmission budget | Retrieval counted anchors and passage text. The first budget correction still measured only the inner evidence JSON | `retrieval_budget_chars` remains the document budget. `model_input_budget_chars` limits the serialized input message list, including instructions, user content, and JSON overhead. The complete request is measured separately and is not that limit. The adapter checks the message list immediately before transport |

Coverage is four separate claims: the source was retrieved, material content was recognized, the recognized material was extracted, and an independent check verified it. Completing the recognized lines does not prove that every item in the document was recognized.

Material content, which must be accounted for or the invoice holds:

- a recognized item and quantity label, or the existing `WidgetA x 2` line pattern
- a three-field pipe or comma record that contains a digit or a currency marker, including a quantity that is not a valid integer
- an object under `items`, `lines`, `line`, `row`, `rows`, `products`, `parts`, or `entries` that is not exactly one recognized item and one recognized quantity
- an item label without an adjacent quantity, a quantity with no paired item, or a quantity in another section or on another PDF page
- a balance, amount, total, or payable label whose role is not already settled, including a value that does not parse as a plain decimal
- a currency label that is not USD

Not material by themselves: a section heading, a note, subtotal, tax, unit price, shipping, discount, or prose that has no digit, currency marker, or financial label. Subtotal and tax remain distinct from the payable total. A comma-separated amount whose first field is only a number, such as a thousands separator, is not treated as an item row.

## Reinspection corrections

After the first audit corrections, the suite was 116/116 and the demo was 6/6. The original audit file remained 10/10. Those results stay in `docs/evaluation.md`. They did not catch the next seven cases. Before this change, `tests/test_milestone_b_reinspection.py` failed 7 of 7 in 1.57s. The four material-recognition cases were paid. The valid mocked proposal was held. The over-budget offline run recorded `transmitted`. A 600-character budget still called the fake transport.

The same synthetic five-line evidence measures three different sizes. These are character counts, not tokens and not dollars:

| Representation | Characters | What it includes |
|---|---|---|
| Inner evidence JSON | 490 | Passages, field context, and feedback |
| Serialized input message list | 1,299 | Developer instructions, the user message, and JSON overhead. This is `model_input_budget_chars` |
| Complete API request | 2,537 | Model, store flag, reasoning setting, output schema, and the input list. Measured only |

A budget of 600 admits the inner JSON and blocks the message list. The adapter raises `model_input_budget_exceeded` before transport. The workflow records `evidence_prepared` and then `evidence_blocked`. It does not record `transmitted`.

Trace names:

| Event | Meaning |
|---|---|
| `evidence_prepared` | Source id, version, anchors, mode, and the three character counts were measured |
| `evidence_blocked` | The serialized input message list exceeded the budget. Nothing was sent |
| `evidence_supplied` | Evidence was given to the exact offline reader or to a mocked model. `mode` is `offline_mock` or `mocked` |
| `provider_transmission_attempted` | The Grok adapter is about to call its configured transport. An offline reader does not emit this. A test can inject a fake transport, and that injection emits this event without contacting a provider |
| `provider_response_received` | The configured transport returned a completed response. `model_response` remains the existing metadata event for that same response. A fake transport can emit it. Milestone E must not treat either provider-labeled event as genuine provider execution |

A legacy `item without quantity` or `quantity without item` error does not discard a proposal the model already returned. Independent verification still has to accept that proposal. The offline flexible reader is not substituted for it. If the model request fails or its output is invalid, the run stays `model_failure` and no offline proposal is created. Legacy conflicts, invalid values, unsupported currency, incomplete item coverage, and security failures still block.

## Failures

Extraction problems hold and include `input_or_evidence_gap` plus a specific code: `missing_evidence`, `ambiguous_field`, `conflicting_source_values`, `unsupported_semantic_role`, `wrong_line_association`, `incomplete_item_coverage`, `incorrect_locator`, `invalid_extracted_value`, `unresolved_financial`, `unsupported_currency`, `retrieval_budget_exceeded`, `model_input_budget_exceeded`, or `unreadable_document`. Inventory problems still reject with `unknown_item`, `zero_stock`, `stock_mismatch`, or `nonpositive_quantity`. Access problems still use `access_denied`. A malformed model object is `model_failure`. Prompt-injection and secret patterns still hold before extraction.

A PDF page with no extractable text, or an encrypted PDF, holds and asks for OCR or an unlocked copy. OCR is not implemented.

## Typo suggestions

After a lookup, an unknown item within edit distance 2 of exactly one inventory name is recorded as `{original, proposed, binding: false, reason: unique_edit_distance}`. A tie records no winner. The lookup, the canonical invoice, and the payment fingerprint keep the original token. `WidgtA` therefore remains unknown even though `WidgetA` is suggested. Vendor alias merging is not part of this milestone.

## Extension procedure

To support another label family:

1. Add the normalized label to exactly one role set in `acme/verification.py`. Do not add a label that also names a subtotal, tax, unit price, customer, invoice date, or purchase order.
2. Add a synthetic document that uses the new label and is not one of the original assessment invoices.
3. Write the expected disposition before running the new code, then assert that disposition, the cited quote, and zero payments when the case should hold.
4. Run the existing suite as well as the new test. Do not change an existing expected disposition to make the run pass.

A new file format still belongs in `PARSERS` in `acme/evidence.py`, with a locator that preserves row, path, or line identity, plus a known-answer test.

## Traceability

| Requirement | Implementation | Test | Status |
|---|---|---|---|
| Five formats remain payable on familiar or alternative labels | `evidence.py`, `verification.py` | `test_txt_alternative_labels`, `test_pdf_financial_context`, `test_csv_reordered_columns`, `test_json_nested_labels`, `test_xml_alternative_names` | offline-verified |
| Parser agreement is corroboration, not a prerequisite | `resolve_extraction` | `test_mocked_model_can_pass_when_strict_parser_cannot` | mocked-verified |
| Role, value, line, and coverage checks | `verify_invoice` | customer, subtotal, unit-price, wrong-line, note, and incomplete-item tests | offline-verified and mocked-verified |
| Conflicts, missing fields, and ambiguous dates hold | `verify_invoice` | `test_contradictory_payable_amounts_hold`, `test_missing_due_date_is_explicit`, `test_bare_date_is_ambiguous` | offline-verified |
| Authorized, current evidence only | `EvidenceStore.get`, `verify_invoice` | revoked, superseded, future, foreign, unauthorized-path, and cross-invoice tests | offline-verified |
| Retrieval budget fails closed | `retrieve`, workflow gate | `test_retrieval_budget_blocks_before_extraction`, `test_partial_retrieval_is_incomplete` | offline-verified |
| Serialized model input stays within its own budget | message-list measurement in `model.py`, checked again before transport | `test_serialized_payload_stays_within_budget_and_records_provenance`, `test_model_input_budget_holds_before_extraction`, `test_actual_serialized_model_input_budget` | offline-verified and mocked-verified |
| A valid mocked proposal survives a legacy layout gap | `resolve_extraction` | `test_valid_mocked_grok_proposal_with_legacy_layout_gap` | mocked-verified |
| Repeated lines at different anchors remain supported | multiplicity-preserving comparison | `test_repeated_lines_at_distinct_anchors_pay` | offline-verified |
| Unrecognized item-like records hold | recognition coverage | independent audit plus `test_in_stock_pipe_record_is_unparsed_and_holds` and `test_in_stock_part_count_object_holds` | offline-verified |
| Path scope and unresolved money hold | `classify` | independent audit plus `test_subtotal_tax_and_explicit_usd_pay_the_total` and `test_unresolved_outstanding_balance_holds_with_no_payment` | offline-verified |
| A failed non-offline model does not fall back | `resolve_extraction` | `test_failed_non_offline_model_does_not_fall_back` | mocked-verified |
| Typo hints do not pay | `suggest_item` | `test_typo_suggestion_does_not_authorize_payment` | offline-verified |
| Live Grok extraction of an invoice | not run | Milestone E | not verified |
| Original 20 invoices | not opened | Milestone H | not verified |

## Remaining limits

- The verifier recognizes the documented label families, path roles, and line relationships. It does not understand arbitrary wording, scanned images, or layouts whose fields are not tied to a label, row, path, or line. A supported item and quantity that are separated by an ordinary sentence stay unresolved, because later text is not paired automatically.
- A pipe or comma record is material only when it has exactly three fields and a digit or currency marker. A different separator, a wrapped row, or an amount written only in prose can still be missed. This is not universal invoice recognition.
- A pipe-separated line with a digit or currency marker is an unresolved item record, including a fractional quantity. A comma row whose first field is only a number is left as a numeric amount so a thousands separator is not treated as an item. An item-collection object that uses labels outside the item and quantity sets also holds, even when the named product is in stock.
- The 96/96 result did not catch the first audit. The later 116/116 result did not catch the seven-case reinspection. The current 124/124 result and 6/6 demo are observed outcomes for these fixtures. They are not a universal safety or correctness guarantee, and they are not a live measurement. Character budgets are not token or monetary limits.
- USD and US date forms remain assumptions. An explicit non-USD currency holds. Tax and discount are not invented when the source does not state them.
- A transport failure can still leave usage unknown for a live request. That gap stays in the accepted connectivity script and was not changed here.
- Approval still receives the application's `required_decision` until Milestone C. Vendor identity merging waits for Milestone D.
- Passing these synthetic cases is not a universal guarantee, and it is not a live measurement of invoice processing.
