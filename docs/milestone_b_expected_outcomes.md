# Milestone B expected outcomes

These outcomes were fixed before the Milestone B behavior change. They are the evaluation key for the synthetic cases. They were not copied from an implementation run.

Payable means one simulated payment, status `paid_mock`, and evidence for invoice id, vendor, payable amount, due date, and every line item and quantity. A hold or rejection means zero payments.

| Case | Expected result |
|---|---|
| TXT with invoice reference, seller, balance payable, remittance due, product description, and units ordered | `paid_mock`. Amount is the balance payable. Due date is the remittance date. |
| PDF with customer, vendor, invoice date, subtotal, tax, total amount due, due date, and one line | `paid_mock`. Vendor is the seller, amount is the total, date is the due date. |
| CSV whose columns are not in the historical order | `paid_mock`. |
| JSON with nested reference, seller, balance, remittance date, product, and units | `paid_mock`. |
| XML with those alternative names | `paid_mock`. |
| Two in-stock lines, WidgetA and WidgetB | `paid_mock`. Both lines remain. |
| Subtotal, tax, and total amount due | `paid_mock` for the total only. |
| Invoice date and due date | `paid_mock` using the due date. |
| Mocked extraction whose cited fields the strict parser cannot canonicalize, with quotes that do support those fields | `paid_mock`. |
| Missing due date | `held`, `missing_evidence`, no payment. |
| Two different payable amounts | `held`, `conflicting_source_values`, no payment. |
| Only a bare Date label | `held`, `ambiguous_field`, no payment. |
| Customer passage cited as vendor | `held`, `unsupported_semantic_role`, no payment. |
| Subtotal cited as payable amount | `held`, `unsupported_semantic_role`, no payment. |
| Unit price cited as quantity | `held`, `unsupported_semantic_role`, no payment. |
| Quantity taken from another line | `held`, `wrong_line_association`, no payment. |
| One cited line when the document has two | `held`, `incomplete_item_coverage`, no payment. |
| A note's number cited as the payable amount | `held`, `unsupported_semantic_role`, no payment. |
| Citation bound to a different source id | `cross_invoice_evidence`, not verified, no payment. |
| A second invoice's marker sent in the first invoice's extraction payload | Marker absent. No cross-invoice disclosure. |
| Path outside the approved root | `access_denied`, marker absent, no payment. |
| Revoked source | `revoked_source`, not verified. |
| Superseded source | `superseded_source`, not verified. |
| Future-effective source | `future_effective_source`, not verified. |
| Retrieval budget smaller than the document | `held`, `retrieval_budget_exceeded`, extractor not called, no payment. |
| Item name WidgtA | `rejected`, `unknown_item`, original name retained, nonbinding suggestion WidgetA, no payment. |
| Malformed extraction object | `held`, `model_failure`, no payment. |
| Prompt injection in the document | `held`, injection text absent from the result, no payment. |
| PDF page with no extractable text | `held`, `unreadable_document`, no payment. |

Stock on hand is not evidence of the quantity ordered. A unique edit-distance suggestion is not an inventory mapping. These rows do not claim that an arbitrary unseen invoice would pass.
