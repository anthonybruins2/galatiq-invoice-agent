# Milestone F expected outcomes

These rows were written before the Streamlit interface behavior. They use the existing workflow and the synthetic fixtures. They do not change financial rules, and they do not treat a mocked transport as a Grok result.

The interface is a local presentation of `Workflow.run`. Offline Demonstration is the default and calls the workflow with mode `offline`, which records `offline_mock`. Grok Live is selected explicitly, requires an acknowledgment that invoice content will be sent, and calls the workflow with mode `grok`. A live failure stays `held` with `model_failure`. The interface does not substitute the offline model.

| Check | Expected result |
|---|---|
| Application start | Title ACME Invoice Intelligence. The screen says payments are simulated. No invoice is processed until Process Invoices. |
| Default mode | Offline Demonstration. |
| Single clean invoice | `paid_mock`, mode `offline_mock`, one simulated ledger row, evidence and inventory taken from the workflow result. |
| Clean plus mismatch | One `paid_mock` and one `rejected` / `stock_mismatch`. One ledger payment. |
| Duplicate submission | The second processing of the same paid invoice is `duplicate`. The ledger still has one payment. A Streamlit rerun without Process Invoices does not call the workflow. |
| Unsupported file | `held` with `input_or_evidence_gap`. No payment. |
| Batch metrics | Counts come from the current batch. Payment amount includes `paid_mock` only. Duplicate, rejected, and held amounts are not added and are not shown as savings. Provider cost, provider latency, and token totals are unavailable when the trace has no provider usage. They are not shown as zero. |
| Exports | JSON and CSV contain the disposition, evidence fields, inventory comparison, role outcomes, and metrics. They do not contain an API key. |
| Live labeling | A result with mode `grok_live` is labeled Grok Live. The automated suite does not send a live request. |

Milestone E's synthetic live acceptance does not extend to the original twenty assessment invoices. The interface does not authorize revisions or real payments.
