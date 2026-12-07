# Milestone D expected outcomes

These dispositions were written before the Milestone D behavior change. They are synthetic. A passing row is not a production guarantee.

Line order is not material to the canonical fingerprint. The fingerprint sorts item and quantity pairs and keeps every pair, so a reversed line list is the same obligation and a changed quantity is not. The vendor key is a casefolded, whitespace-collapsed label. It is not a legal-entity identity. Punctuation is preserved, and there is no alias registry.

| # | Case | Expected result | Payments |
|---|---|---|---|
| 1 | First valid invoice | `paid_mock` | 1 |
| 2 | Exact resubmission | `duplicate` | 1 |
| 3 | Equivalent other format | `duplicate` | 1 |
| 4 | Same vendor and invoice id, changed amount or quantity | `held`, `revision_conflict` | 1 |
| 5 | Different vendor labels, same invoice id | `held`, `identity_collision` | 1 for the first vendor, 0 for the second |
| 6 | Vendor label changed on otherwise identical facts | `held`, `identity_collision` | no second payment |
| 7 | Unpaid revision without authorization | `held`, `revision_conflict` | 0 |
| 8 | Exact authorized unpaid revision that passes the gate | `paid_mock` after reprocessing | 1 |
| 9 | Authorized revision that fails inventory | `rejected` | 0 |
| 10 | Authorization used for a different document hash | `held` | 0 |
| 11 | Authorization whose prior version is no longer active | command fails, no payment | 0 |
| 12 | Revision of a paid obligation | `held`, `revision_conflict` | 1 |
| 13 | Source refresh without a revision authorization | refresh does not pay a changed invoice | no new payment |
| 14 | Revoked source | `held`, `access_denied` | 0 |
| 15 | Source revoked after approval and before commit | `held`, no `paid_mock` | 0 |
| 16 | Inventory changed after validation | `held`, `inventory_changed` | 0 |
| 17 | Concurrent duplicate workers | at most one payment | 1 |
| 18 | Concurrent cross-format workers | at most one payment | 1 |
| 19 | Concurrent conflicting revisions | no second payment | at most 1 |
| 20 | Concurrent vendor collision | second vendor unpaid | 1 |
| 21 | Failure before commit | `held`, not `paid_mock` | 0 |
| 22 | Retry after that failure | one later payment | 1 |
| 23 | Database lock | safe failure, no new payment | 0 added |
| 24 | Model mutates its payload | ledger amount stays the verified amount | original payment only |
| 25 | Raw critique feedback | absent from the result and the run trace | n/a |
| 26 | Synthetic credential in model text | absent from the result and the run trace | n/a |
| 27 | Migration of a synthetic version-1 ledger | original payment row preserved, no invented vendor | 1 legacy, no duplicate |
| 28 | Explicit runtime directory and isolated demo | configured directory is used; demo stays 6/6 | demo payments stay inside the temp directory |

Two different invoice identifiers for the same vendor may both pay. That is the positive case that shows these controls do not hold every invoice. A case-only or internal-whitespace vendor difference is the same label key and follows the duplicate rules. A previously rejected or held invoice is not marked paid merely because it was seen.

Measured difference from row 24: a model that changes the amount on the payload it was given is held with zero payments. The stored invoice amount stays the verified amount, and the changed amount is not paid. The hold is stricter than the "original payment only" row written before the behavior change.
