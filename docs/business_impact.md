# Business impact

This note separates the case narrative, the measured prototype, illustrative arithmetic, and outcomes that were not measured. None of the projections is a savings claim.

## A. Supplied business case

The public case says Acme loses $2 million a year on manual invoice processing, with a 30 percent error rate and five-day delays. Those numbers are the assessment prompt. This repository does not audit Acme's books, time its staff, or show that those losses have changed.

## B. Measured prototype results

The final measurement is the operator's Streamlit session over the twenty public invoices, in `grok_live` with `grok-4.7`.

- Financial dispositions matched the operator-approved reference on 20 of 20 documents.
- Seven simulated payments totaled $36,300.00. Seven documents were rejected, four were held, and two returned an existing receipt.
- Incorrect payments, extra duplicate payments, and unexpected holds were zero.
- Complete extraction was 17 of 20. Populated material field groups were 85 of 85 correct. Twelve field groups were absent and remain in the 97-group denominator.
- Complete inventory validation was 17 of 19. The two incomplete invoices had partial findings, both correct, and stayed held.
- Approval and critique agreed on 16 of 16 completed reviews.
- The provider returned 87 of 87 responses. Recorded cost was $0.484174, or $0.0242087 per attempted document.
- Summed document processing time was 530,951.67 ms. Mean 26,547.5835 ms, median 28,392.425 ms, p90 32,351.451 ms, maximum 45,554.65 ms, minimum 55.11 ms.
- Recorded provider latency was 339,035 ms. Recorded scheduler waiting was 212,900.8 ms. Those two figures measure different parts of the run. Adding them does not yield the wall-clock duration of the batch.

The regression suite at the functional checkpoint was 259 passing tests. The six-case demonstration was 6 of 6. Both use synthetic fixtures.

The $36,300.00 figure is the sum of simulated ledger rows. It was not transferred, and it is not a reduction in the case's stated loss. Rejected, held, and duplicate invoice amounts are excluded from that sum and are not counted as savings.

## C. Illustrative API-only projections

Starting point: $0.0242087 recorded API cost per attempted document in the final session.

| Volume | API cost at the same rate |
|---:|---:|
| 1,000 | $24.21 |
| 10,000 | $242.09 |
| 100,000 | $2,420.87 |
| 1,000,000 | $24,208.70 |

The arithmetic assumes the same model price, the same invoice complexity, the same number of model calls, and the same retry pattern. A longer document, a higher retry rate, or a price change moves the result. The projection is API cost only.

## D. Unmeasured production outcomes

The following were not measured:

- Staff time before and after the prototype.
- The wage or loaded labor cost of an accounts-payable clerk.
- Time spent reviewing holds and partial findings.
- Integration with email, ERP, or a bank.
- Infrastructure, support, and maintenance.
- Error cost after the system is used on invoices outside this set.
- Whether the stated $2 million, 30 percent, or five-day figures would change.

## ROI framework

Use inputs the operator can replace. The formulas are the framework, not a result.

```text
annual_invoice_count = 10000
minutes_per_manual_invoice = 20
loaded_hourly_cost = 45
automated_share = 0.70
exception_share = 0.30
minutes_per_exception = 8
annual_integration_cost = 0
annual_infrastructure_cost = 0
annual_maintenance_cost = 0
api_cost_per_document = 0.0242087

manual_hours = annual_invoice_count * minutes_per_manual_invoice / 60
manual_cost = manual_hours * loaded_hourly_cost
exception_hours = annual_invoice_count * exception_share * minutes_per_exception / 60
remaining_labor = exception_hours * loaded_hourly_cost
api_cost = annual_invoice_count * api_cost_per_document
annual_operating_cost = remaining_labor + api_cost + annual_integration_cost + annual_infrastructure_cost + annual_maintenance_cost
illustrated_labor_delta = manual_cost - annual_operating_cost
```

`automated_share` is not a measured automation rate. The 70 percent figure above is only a placeholder so the formula has a starting point. Replace it with a timed pilot. A positive `illustrated_labor_delta` is still not cash saved until the labor is actually reduced and the other costs are booked.

## What a production measurement needs

- A baseline of invoices per week, handle time, error type, and rework.
- A pilot on new invoices, with human review of every hold and a sample of payments.
- Recorded provider cost, including retries and failed requests.
- A count of incorrect payments and duplicate payments in the pilot, with a target of zero incorrect payments.
- Integration and support cost for the same period.
- A decision, after the pilot, about whether the labor change is real.

Until those measurements exist, the supported statement is narrower: on the twenty known invoices, the prototype matched the approved financial dispositions, recorded under $0.49 of API cost, and left the stated enterprise loss unmeasured.
