# Milestone C — independent approval, critique, and orchestration

Status: accepted within the evaluated offline and mocked scope. Full live invoice processing and the original assessment invoices are not verified.

## Previous expected-answer leakage

Before this milestone, the workflow put `required_decision` and `required_reason` in the approval payload. The offline adapter copied those fields into its opinion. The workflow then accepted the pair only when the opinion and critique matched that supplied answer. The model was being graded against an answer it had already been given.

The application still computes that outcome. It stores it as `policy_outcome` on the run result. It is not copied into the approval payload, the critique payload, or the correction feedback.

## Independent reasoning architecture

The application still chooses the role, the tool permission, the evidence, the correction limit, and the payment. Four roles remain, plus the deterministic executor:

1. Extraction proposes fields. Milestone B verification accepts or rejects them. Extraction cannot pay.
2. Validation may call `lookup_inventory`. The tool returns SQLite rows and a real call id.
3. VP approval recommends approve, reject, or hold from the supplied facts.
4. Critique reads the same facts and the recommendation, then reaches its own disposition.
5. The application writes a simulated payment only after its own policy and both role checks pass.

`acme/review.py` is the offline substitute. `recommend` reads the invoice, inventory rows, amount, threshold, identity flag, and evidence catalog. It ignores `required_decision`, `required_reason`, `expected_decision`, `expected_reason`, `expected_verdict`, `mandatory_decision`, and `mandatory_reason` if someone injects them. Its output is labeled by the offline mode. It is not a Grok response.

## Agent responsibilities

Approval cites rule ids and evidence ids that the application supplied. It may report stock claims and an amount claim. It cannot call payment or edit policy.

Critique recomputes the recommendation from the same records, then compares. Agreement is accepted only when the dispositions match and the cited claims match the rows. A critique that accepts an unsafe approval does not create a payment. The mandatory gate still runs.

## Role-specific evidence retrieval

`approval_view` builds one payload for the current invoice:

- `invoice`: verified id, vendor, amount, due date, and item quantities.
- `field_evidence`: verified values, anchors, and quotes. The whole document is not attached again.
- `inventory`: each requested item, the SQLite stock, the requested quantity, the row source, and the tool call id.
- `policy`: threshold, the hold action above that threshold, the read-only inventory rule, policy version `1`, and the four rule texts.
- `evidence`: invoice source id and version, policy id, inventory snapshot id, and one source id per inventory row.
- `identity`: whether the stored fingerprint is consistent, and the invoice id.

Critique receives that payload plus the approval opinion. The correction text is removed before critique so critique does not grade the feedback. A second approval attempt receives an application correction message, not the critique's own text. The catalog also contains an application identity record for the current invoice.

`store.get` checks authorization before the payload is built. The same check runs again before a provider request, which is the Milestone B transmission gate. Evidence ids come from the store. A model id that is not in the catalog fails closed.

Invoice text, inventory rows, and policy text stay in separate objects. A sibling invoice in the same folder is not retrieved for the run.

## Typed contracts

`Opinion` keeps `decision`, `evidence_ids`, and `reason_code`, and adds `rationale`, `rule_refs`, `risks`, `unresolved`, `stock_claims`, and `amount_claim`. The new fields have defaults, so the older three-field constructor still validates.

`Critique` keeps `accepted`, `evidence_ids`, and `issue_code`, and adds `disposition`, `discrepancies`, `rule_refs`, `feedback`, and `unresolved`. An incomplete critique defaults to hold and unresolved, so it cannot pay.

`StockClaim` is `item`, `stock`, and `requested`. The application compares those fields with the tool rows. A valid evidence id does not make a mismatched stock or amount claim true. The free-text rationale is not treated as proof.

Invalid JSON or a missing required field becomes `model_failure`. The workflow does not replace that response with the offline substitute.

## Individual quantities and aggregate stock

`inventory_requirements` reads every verified line before it builds a stock demand. A quantity of zero or less is a mandatory `nonpositive_quantity` rejection. Those lines do not reduce the quantity requested from stock. Positive repeats of the same item are added, and that positive total is compared with the SQLite row. `WidgetA x 20` followed by `WidgetA x -10` therefore keeps a demand of 20, which is also a stock mismatch. Extraction still returns both lines.

## Consistent agent responses

Payment requires an approval of `approve` with reason `all_checks_pass`, no unresolved issues, and no remaining material risks. Critique must accept that recommendation, recommend `approve`, and carry no material discrepancy. A contradictory combination, such as `approve` with `uncertain` or an acceptance that also lists a discrepancy, stays unpaid. A hold with an unresolved note remains a hold. Agreement between the agents does not override the mandatory gate.

## Evidence coverage

Catalog membership is not enough for payment. An `approve` from either role must cite the current invoice source, the inventory snapshot, every inventory row, the policy snapshot, and the application identity record. It must also cite `inventory-eligibility`, `high-value-threshold`, and `evidence-support`. A policy id with an unrelated rule does not prove the stock or the amount. A rule name outside the application set blocks that `approve`. It does not, by itself, turn a fact-matching `reject` into a hold. Stock and amount claims are still compared with the tool rows and the verified amount. A disagreement on a mandatory rejection still holds when the historical exhausted-verifier case applies. An aligned pair that approves a stock failure stays `rejected`.

## Critique and correction

One correction is allowed. Model feedback is untrusted diagnostic data. The workflow records it with `forwarded` false and does not place that text in the next approval payload. The retry text is chosen from validated discrepancy categories and the application review code. It identifies the evidence relationship and does not name the application's verdict. It cannot change facts, inventory, policy, or permissions. A genuinely unsupported first approval can still be corrected and paid. An instruction embedded in model feedback is not forwarded.

If the second pass still disagrees, the run is `held` with `verification_disagreement`. Historical `test_verifier_exhausted` keeps that outcome: a zero-stock invoice whose approval never supplies supporting claims stays held and unpaid. When the pair is aligned and the mandatory outcome is reject, the status is `rejected`. Those are different cases. The historical assertion was not changed.

## Deterministic final decision

`mandatory_outcome` is separate from both agents:

- Any individual nonpositive quantity, unknown item, zero stock, or positive demand above stock: reject `validation_failed`. Negative and zero lines are judged before positive quantities are summed.
- An inconsistent stored fingerprint: hold, including when stock findings are also present. This preserves the existing revision behavior.
- Amount strictly above $10,000: hold `high_value_review`.
- Otherwise: allow `all_checks_pass`.

Exactly $10,000 uses the ordinary path. An agent hold is kept even when the mandatory outcome is allow. Two agents approving a stock failure stays rejected. Two agents approving an amount above $10,000 stays held. Payment requires mandatory allow, a supported recommendation, approval `approve`, and critique `approve`. The payment is still the existing simulated ledger row.

## Execution limits

`max_model_calls` defaults to 8. The counter increments before each role call and stops with `model_failure` at the limit. The clean path uses 5 calls: extraction, validation request, validation completion, approval, and critique. One correction uses 7. Two extraction attempts plus two validation, approval, and critique calls reach the default ceiling of 8. There is no third approval pass. The locked-read retry is unchanged and still does not retry payment.

## Security boundaries

A role cannot add a tool. `mock_payment` requested by validation is `access_denied` and is not recorded as completed. Documents and tool results stay untrusted. The offline substitute and the critique comparison do not grant a permission that the registry omitted.

A failed Grok approval request stays `held` with `model_failure`. The mode remains `grok_live`. Offline extraction is not substituted.

## Adding another agent

Add the role in the workflow, give it an explicit permission in the tool registry, and build its payload with `approval_view` or a narrower view. Register its evidence ids in the catalog. Do not pass `policy_outcome` or a renamed expected verdict. Count the new call inside `spend` so the path stays inside `max_model_calls`. Add a test that captures the request body and checks it with `contains_leak`.

## Evaluation and limitations

The expected dispositions were written in `docs/milestone_c_expected_outcomes.md` before the gate changed. The first measured run, recorded in `docs/evaluation.md`, was 20/20 Milestone C tests, 17/17 independent Milestone B tests, 144/144 overall, and demonstration 6/6.

An independent audit then failed 8/8 before these corrections: seven financial challenges produced simulated payments, and one correction forwarded an unvalidated instruction. After the corrections that audit passed 8/8. The later local run passed 155/155, including those 8 tests and 3 focused correction tests, and the demonstration remained 6/6. The starting commit was `9cf19d8`. These numbers are synthetic. Independent reinspection did not replace them.

Independent reinspection accepted Milestone C within this offline and mocked scope. That reproduction was 155/155 in 4.37 seconds, the Milestone C audit 8/8, the combined Milestone B and C independent audits 25/25, and the demonstration 6/6. All three independent test-file SHA-256 hashes matched. The only change found in `tests/test_milestone_c.py` was the `high-value-threshold` rule reference on the mocked critique helper. No behavioral assertion was weakened.

These limits remain:

- Raw untrusted model feedback is still retained in diagnostic traces. Milestone D must address log minimization, sanitization, and unnecessary disclosure.
- Milestone E must distinguish an injected mock transport from genuine provider execution. `provider_transmission_attempted` and `provider_response_received` from an injected transport are adapter labels.
- Milestone E must verify actual Grok approval and critique behavior, structured-output compatibility, and evidence-coverage compliance.
- Full live invoice processing and original assessment invoice evaluation remain unverified.

Character budgets are not token or dollar limits. Vendor merging, revision authorization, and payment concurrency stay in Milestone D. OCR, arbitrary layouts, and non-USD invoices stay limited as documented for Milestone B. This suite does not establish production reliability or a measured business saving.
