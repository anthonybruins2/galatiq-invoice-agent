# Milestone F presentation expectations

These rows were written before the presentation refinement. They do not change extraction, policy, identity, or payment behavior.

| Check | Expected result |
|---|---|
| Display amounts | Verified amounts render as USD with a symbol and two decimal places. Exports keep the workflow's original amount string. |
| Evidence coverage | Coverage counts the field instances present in the workflow record, including each line item and quantity. It is not a fixed count of six. A field is verified only when the workflow status is `verified`. |
| Missing values | A missing amount, provider measurement, or unrecorded field stays unavailable. It is not shown as zero. |
| Duplicate batch | A duplicate receipt contributes zero to the new simulated payment amount. The invoice amount remains visible as the original obligation amount. |
| Ledger | The persistent ledger count and amount are labeled separately from the current batch. |
| Batch summary export | The summary uses the same batch and ledger figures as the dashboard. |
| Payment status | A simulated receipt is confirmed from the ledger row. The identity `payment_status` is labeled as a pre-payment snapshot. |
| Unsupported file | An unsupported upload stays `held` with `input_or_evidence_gap` and creates no payment. |
| Provider calls | Rendering, uploading, and rerunning the screen do not send a provider request. Offline provider metrics say unavailable. |

A successfully executed rejection remains a completed business decision. Offline Demonstration stays labeled as the offline simulation.
