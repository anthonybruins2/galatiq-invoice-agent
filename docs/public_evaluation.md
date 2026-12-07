# Public evaluation summary

This summary is derived from the preserved website artifacts. It does not include the operator-approved reference, expected-answer rows, API credentials, private configuration, or the runtime database. The original artifacts remain on the operator's machine.

## Method

The operator uploaded all twenty public case invoices through the Streamlit interface and chose **Process Invoices** once, in Grok Live. The application wrote `website-batch-results.json` and the SQLite ledger. Afterward, `score-website` read those files. It checked the execution mode, original hashes, filename order, dispositions, payment amounts, duplicate receipt ids, and ledger rows. It did not call the model and did not insert a payment.

The comparison reference was prepared with AI assistance and approved by the operator before scoring. It is not an official Galatiq payment answer key. The invoice set is the known public case. Results below are not an unseen-holdout measurement.

Functional commit: `fcaece49482c82ea2fd425f82a24aa7cc1f4719f`.

Harness SHA-256: `af43510b8302abf549401d4e6f797f4f2da4f1908c3ff42038fa9656ff578f56`.

Reference SHA-256: `f511770a97378ef05399e8de635a0d736225ee7dd930feceb92cf1b2b056d5b7`.

Runtime folder name: `milestone-h-website-20261207-141643-187`.

| Preserved artifact | SHA-256 |
|---|---|
| `evaluation_record.json` | `11277addcd70acb4f83672df152c39056f53fd8e52cbcf1c6f302a9bb492e8ec` |
| `invoice_results.json` | `32bc54a7e756d9b32bfd3cf0b3f4d8e45e3f8342e373ff5c90974a07925b9028` |
| `summary.md` | `074a5ea7288135bbe36b0d160d268552a7219d27ea052663936a08c25a161795` |
| `website-batch-results.json` | `61a3662831c342148698c16131a2ad7d38f8fefea7d076e837686dc5e0985c20` |

`website-batch-results.json` is the file written by that website runtime. The score was accepted with zero failures.

## Disposition distribution

| Outcome | Count |
|---|---:|
| Simulated payment | 7 |
| Rejection | 7 |
| Hold | 4 |
| Duplicate receipt | 2 |
| Incorrect payment | 0 |
| Additional duplicate payment | 0 |
| Unexpected hold | 0 |
| Application failure | 0 |

Disposition accuracy was 20/20. Payment amount accuracy was 7/7. Fifteen named obligations reconciled. One document in the reference had no obligation id, so it is outside that reconciliation count.

## Ledger

| Stored invoice id | Amount | Receipt |
|---|---:|---|
| inv-1001 | 5000.00 | mock-ed10ac6a77574e9ea6869bd1e7321f12 |
| inv-1004 | 1890.00 | mock-2a2f3c28c54045a28bd728c96db48e01 |
| inv-1006 | 2750.00 | mock-5e60d3a715ba4930a1aabccab730ac75 |
| inv-1010 | 7185.00 | mock-fa30d52de9df43efb81c609e9cd0cc42 |
| inv-1011 | 3000.00 | mock-a7a96d6105774695bf4bc89a3cdfad46 |
| inv 1012 | 9975.00 | mock-9d6490ddebd34eab9d5232b5e33f1ca0 |
| inv-1015 | 6500.00 | mock-92a14ed451094af39152a30492f37670 |

Total: $36,300.00. The space in `inv 1012` is the stored identity. The two duplicate documents returned earlier receipts and added no row.

## Inventory

Complete inventory validation was 17/19. When the full validation stage completed, it was correct on 17/17. Partial findings, scored separately, were 2/2.

The case validation examples were addressed as follows. This list is the case's inventory illustration plus the measured outcome. It is not a payment key.

| Example | Measured validation | Financial disposition |
|---|---|---|
| INV-1001, INV-1004, INV-1006 | Passed | Simulated payment |
| INV-1002 | Stock mismatch | Rejected |
| INV-1003 | Partial: FakeItem quantity 100, stock 0; due date unresolved | Held |
| INV-1008 and INV-1016 | Unknown item | Rejected |
| INV-1009 | Partial: WidgetA quantity -5, stock 15; required fields unresolved | Held |

## Extraction and evidence

| Measure | Result |
|---|---|
| Complete extraction | 17/20 |
| Material field groups | 85/97 |
| Populated material field groups correct | 85/85 |
| Incorrect populated material field groups | 0 |
| Line items | 54/59 |
| Emitted evidence | 176/178 |
| Payable-invoice evidence | 64/64 |
| Approval and critique agreement | 16/16 |
| Review corrections | 0 |
| Extraction repeats | 2 |

The currency ratio inside the enhanced metrics is 1/17, and hold-reason accuracy is unavailable. Those two figures are not extraction or policy accuracy. The currency ratio counts a miss when a completed invoice has no separate currency field. Hold-reason accuracy is unavailable because the reference does not list expected hold-reason codes.

## Provider usage

| Measure | Result |
|---|---|
| Logical model calls | 87 |
| Physical requests | 87 |
| Successful responses | 87 |
| Provider failures | 0 |
| Input tokens | 212,741 |
| Output tokens | 38,294 |
| Total tokens | 251,035 |
| Recorded API cost | $0.484174 |
| Cost per attempted document | $0.0242087 |
| Summed document processing time | 530,951.67 ms |
| Mean / median / p90 | 26,547.5835 / 28,392.425 / 32,351.451 ms |
| Minimum / maximum | 55.11 / 45,554.65 ms |
| Provider latency | 339,035 ms |
| Scheduler waiting | 212,900.8 ms |

The website batch label for provider measurement is `partial` because the batch mixes metered responses with at least one document that made no provider call. The score file's `provider_metrics` value is the string `unavailable` because that report does not recompute the aggregate. The 87 response events are complete and sum to the table above. Scheduler waiting and provider latency are not added together.

## Regression

At the functional checkpoint the suite reported 259 passing tests and the six-case demonstration reported 6 of 6.

## Reproduction

Reviewers can reproduce application execution from this public repository, the pinned assessment invoices, and their own authorized Grok credentials. Offline execution needs no API key. Exact formal scoring against the original evaluation reference requires the privately preserved reference. That file is not in this repository. Historical failed runs remain in `docs/evaluation.md`: initial offline 4/20, first live 12/20, and second live 11/20. The paced live run and the accepted website run are recorded there as well.

## Limitations

The result covers one known set of twenty invoices after the extraction, review, pacing, ordering, and partial-validation corrections. It does not estimate performance on other invoices. It does not show that the case's stated loss, error rate, or delay has changed. Payments are simulated.
