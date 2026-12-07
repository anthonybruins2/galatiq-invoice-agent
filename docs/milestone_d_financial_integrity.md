# Milestone D — financial identity, revisions, and simulated payments

Status: implemented. The synthetic suite is offline-verified. Full live invoice processing and the original assessment invoices are not verified. This is one local SQLite file, not a multi-machine ledger.

## Financial identity

The application, not a model, assigns identity. These values stay distinct:

| Identity | Value |
|---|---|
| Document hash | SHA-256 of the original bytes. This is the source id. |
| Canonical fingerprint | SHA-256 of the normalized vendor key, invoice key, amount, due date, and sorted item-quantity pairs. |
| Vendor label key | NFKC, trimmed, casefolded, with internal whitespace collapsed to one space. Punctuation and suffixes stay. |
| Invoice key | The same normalization applied to the invoice id. |
| Obligation id | SHA-256 of the vendor key, a unit separator, and the invoice key. |
| Version | An integer that starts at 1 and increases only when an authorized revision becomes active. |
| Run id | One workflow execution. |
| Payment id | One committed simulated ledger row. |

The vendor key is a deterministic label. It is not an independently verified legal entity. There is no alias registry and no fuzzy merge. `North Supply` and `north   supply` share a key. `North Supply` and `North Supply.` do not. A missing vendor or invoice id holds. The original verified vendor string is stored and is not replaced by the key.

Line order is not material. The fingerprint sorts every `(item, quantity)` pair and keeps duplicates, so reversing two lines does not hide a quantity or price change.

The filename is not an identity.

## Secondary collision protection

Before a new obligation is inserted, the same invoice key is compared with obligations already stored under a different vendor key and with legacy rows that have no vendor. A match records both labels, the source hashes, and the fingerprints, preserves both source records, and holds `identity_collision` or `legacy_identity_unscoped`. The new document is not paid and the vendors are not merged. A collision is a review condition, not a fraud finding. No model can clear it.

The first vendor to commit the obligation can still complete that obligation. A later different label cannot.

## Revision lifecycle

An unpaid obligation keeps its first fingerprint as the active version. A different fingerprint holds `revision_conflict` until the operator authorizes that exact pair of documents. Authorization does not pay. The revised document must still pass extraction, inventory validation, approval, critique, and the payment transaction. A paid obligation stays held. There is no refund, adjustment, or second payment.

Activation re-reads the authorization inside its own immediate transaction. The prior source and the proposed source must both still be active, in the `invoice:local` scope, and already effective. The vendor key, invoice key, fingerprints, payment state, and any recorded collision are checked again. If the prior source has been revoked or superseded, the authorization is marked `stale` and the revision does not become active. A later payment of an unpaid revision also refuses when that prior source is no longer eligible. An already paid duplicate still returns the existing receipt.

Source refresh remains the existing `--refresh_source` operation. It does not write a revision authorization.

### Operator procedure

The person at the keyboard is trusted only as the local operating-system user. The CLI does not treat a typed name as an authenticated identity.

1. Process the original and the proposed file. The hold result includes `source_id` and `identity`.
2. Inspect, without writing an authorization:

```powershell
.\.venv\Scripts\python.exe main.py --inspect_revision --prior-source <active-source-hash> --proposed-source <proposed-source-hash>
```

The JSON shows the vendor key, invoice id, both fingerprints, the active version, the payment state, and field differences.

3. Authorize only that pair:

```powershell
.\.venv\Scripts\python.exe main.py --authorize_revision --prior-source <active-source-hash> --proposed-source <proposed-source-hash> --reason "why this unpaid version may be reprocessed"
```

The prior hash must be the active version, the proposed source must be active, the vendor key and invoice key must be unchanged, and no payment may exist. The reason is at most 500 characters.

4. Process the proposed file again. The gate still decides payment.

An authorization for one pair does not cover another hash. After the proposed version becomes active, an authorization that still names the old prior fails.

## Transaction boundary

Model calls finish before the payment transaction opens. `BEGIN IMMEDIATE` then re-reads, on the same connection:

- the source exists, is active, has scope `invoice:local`, and is not future-effective
- a revised active version has exactly one applied authorization for that version's stored source and fingerprint, the prior version matches that authorization, and both the prior source and the proposed source are still eligible. The incoming file hash is not the lookup key, so another format of the same version cannot skip a revoked prior. Version 1 has no revision authorization. An already paid fingerprint still returns the existing receipt before this check.
- the obligation fingerprint, vendor key, and invoice key match the verified invoice
- the source is not a recorded collision candidate
- no legacy unscoped row exists for that invoice key
- no payment exists for the obligation; the same fingerprint returns the existing payment id
- inventory stock still matches the validation snapshot
- mandatory policy is still allow
- approval and critique are both accept/approve

The insert uses `obligation_id` as the primary key. The trace event `tool_completed` for `mock_payment` is written only after commit. `paid_mock` is set only when that commit returns. A different fingerprint for an existing payment does not insert another row.

If the stock rows changed, the transaction rolls back and the run holds `inventory_changed`. It does not pay from the old snapshot and it does not decrement stock.

SQLite here serializes writers in one local file. That is not a distributed transaction guarantee.

## Concurrency

Tests start two workflow threads, two connections, and a barrier so both reach `register` or the payment function together. The measured results were: one payment for two workers on the same file, one payment for a TXT/JSON pair, at most one payment for two conflicting revisions, and one payment plus an `identity_collision` hold for two vendor labels. A lock held by another connection produced a hold and no new payment. The read retry remains one attempt and does not retry payment.

## Failure and reconciliation

A hook that raises before the insert rolls the transaction back. The status is `held`, not `paid_mock`, and the payments table stays empty. A later run of the same document pays once. A unique-key conflict rereads the committed row and returns the existing payment when the fingerprint matches.

## Logging

Ordinary results, CLI JSON, and run files keep application categories and validated structured fields. They omit rationale, feedback, and free-text unresolved or risk strings. Unknown unresolved text is replaced by `unresolved_issue`. Evidence identifiers that are not in the application catalog are omitted. Discrepancy strings outside the application category list are omitted. A mismatched model amount claim is omitted; the verified invoice amount in the result is left as extracted. Critique is built from a new evidence view, so a substituted adapter cannot change the invoice facts the critique sees by editing the approval payload. Strings that match the existing secret pattern are replaced with `[redacted]`. A home-directory prefix in a diagnostic string is replaced with `[home]`. This is not comprehensive data-loss prevention. The payment decision uses the original review objects, not the sanitized presentation.

## Runtime and migration

`config.example.json` still uses `runtime_dir` of `runtime`, and that default is inside the project tree. Tests and `demo.py` keep using their own explicit directories. The recommended directory for a persistent ledger outside OneDrive is `%LOCALAPPDATA%\acme-invoice-agent\runtime`, from `ledger.recommended_runtime_dir()`. Selecting it requires an explicit local config. Nothing is moved, deleted, or overwritten automatically.

A database without schema version 2 is refused with `schema_upgrade_required`. It is not migrated by a normal run. Stop other writers first, then:

```powershell
.\.venv\Scripts\python.exe main.py --migrate-schema --confirm-backup
```

The command uses SQLite's backup API, including a WAL checkpoint, and writes that backup beside the configured database. Migration then validates the version-1 shape, reads every historical payment and seen row, and applies the schema change in one `BEGIN IMMEDIATE` transaction. It does not use `executescript`, because that statement commits early. The schema version is written only after the copied payment ids, amounts, and seen-row count match the historical rows. A failure rolls the transaction back, so the original `payments` table and its rows remain usable under the original schema. The backup file is left in place.

Historical invoice ids are stored as they were. Lookup applies the current NFKC, trim, casefold, and whitespace normalization, so a later document with an equivalent id holds `legacy_identity_unscoped`. Distinct historical payments that normalize to the same id are both kept, with `vendor_key` null. No vendor is invented. That overlap is a review hold, not a merged payment.

## Limits

Milestone E still has to separate an injected transport from a provider response and still has to verify live approval, critique, structured output, and evidence coverage. Original invoices were not evaluated. There is no alias registry, no refund, and no multi-machine lock. A passing synthetic suite is not a production or savings claim.
