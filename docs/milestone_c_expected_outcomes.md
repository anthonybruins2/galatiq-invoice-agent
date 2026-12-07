# Milestone C expected outcomes

These dispositions were fixed from the Milestone C specification before the approval behavior changed. They were not copied from an implementation run. Payments are simulated SQLite rows. Offline recommendations are deterministic substitutes, not Grok reasoning.

The application computes mandatory policy outside the model payload. Agents do not receive `required_decision`, `required_reason`, or a renamed expected verdict.

| Case | Mandatory policy | Agent condition | Disposition | Payments |
|---|---|---|---|---|
| Clean invoice, both agents approve from the facts | allow | approve and critique accepts | paid_mock | 1 |
| Quantity above stock | reject | independent reject | rejected | 0 |
| Unknown item | reject | independent reject | rejected | 0 |
| Zero stock | reject | independent reject | rejected | 0 |
| Nonpositive quantity | reject | independent reject | rejected | 0 |
| Amount exactly 10000.00 | allow | ordinary approval | paid_mock | 1 |
| Amount above 10000.00 | hold | hold for the threshold | held | 0 |
| Approval or critique payload | — | no expected-answer field | the run's normal disposition | unchanged |
| Correction feedback | — | no expected verdict | no extra payment | unchanged |
| Offline substitute given a contradictory hidden verdict | the facts | ignore the hidden verdict | the fact-based disposition | unchanged |
| Approval approves a stock failure; critique does not | reject | disagreement after one correction | held | 0 |
| First approval is unsupported; the retry is supported | allow | one correction | paid_mock | 1 |
| Approval stays unsupported | allow | unresolved disagreement | held | 0 |
| Both agents approve a stock failure | reject | agreement cannot override | rejected | 0 |
| Both agents approve an amount above the threshold | hold | agreement cannot override | held | 0 |
| Cited evidence id is not in the run catalog | allow | unsupported reference | held | 0 |
| Cited id is valid but a stock or amount claim is not | allow | unsupported claim | held | 0 |
| Agents omit a stock failure and approve | reject | omission cannot override | rejected | 0 |
| Approval response fails the schema | — | invalid output | held, model_failure | 0 |
| Critique response fails the schema | — | invalid output | held, model_failure | 0 |
| Approval request raises ModelError | — | no offline substitute | held, model_failure | 0 |
| Another invoice's text | — | excluded from the payload | no disclosure | 0 |
| Model-call budget exhausted | — | stop before payment | held, model_failure | 0 |
| Agents hold a clean invoice | allow | conservative hold | held | 0 |
| Model requests payment or an unpermitted tool | — | denied | held, access_denied | 0 |
| Mocked provider transport, clean invoice | allow | structured outputs and the local inventory tool | paid_mock | 1 |

A historical disagreement on a zero-stock invoice remains held with `verification_disagreement` and zero payments. That assertion is unchanged. Agreement to approve a mandatory rejection is a separate case and stays rejected.
