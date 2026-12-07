"""Deterministic approval substitute and application-side review checks.

The offline recommendation is not Grok reasoning. It reads invoice, inventory,
policy, and identity facts. It does not read an expected verdict.
"""
from decimal import Decimal
from .contracts import InputError, Opinion, Critique, StockClaim

LEAK_KEYS=frozenset({'required_decision','required_reason','expected_decision','expected_reason','expected_verdict','mandatory_decision','mandatory_reason'})
RULES=frozenset({'inventory-eligibility','high-value-threshold','revision-hold','evidence-support'})
PAYMENT_RULES=frozenset({'inventory-eligibility','high-value-threshold','evidence-support'})
PAYMENT_KINDS=frozenset({'invoice_source','inventory_snapshot','inventory_row','policy','identity'})
CORRECTION_MESSAGES={
    'unauthorized_evidence':'An evidence identifier is outside the authorized catalog for this invoice. Cite only the supplied catalog.',
    'unsupported_stock_claim':'A stock claim does not match the supplied inventory row. Use that row for the stock and the positive requested quantity.',
    'unsupported_amount_claim':'The amount claim does not match the verified invoice amount.',
    'decision_conflict':'The recommendation does not follow the supplied inventory rows, amount, and threshold. Reconsider from those records without changing them.',
    'unknown_rule':'A rule reference is not one of the supplied policy rules.',
    'unsupported_evidence':'Cite the invoice source, the inventory snapshot, each inventory row, the policy snapshot, and the identity record for this invoice.',
    'unsupported_claim':'Stock and amount claims must match the supplied rows and verified amount. Cite inventory-eligibility, high-value-threshold, and evidence-support.',
    'verification_disagreement':'The approval and critique do not form one consistent recommendation. Reconsider both from the supplied invoice, inventory rows, and policy.',
    'unresolved_issue':'The approval lists an unresolved material issue. A recommendation with that issue cannot be treated as approval.',
    'incompatible_reason':'The reason code contradicts the recommended disposition. Reconsider both from the supplied records.',
    'material_risk':'The approval still lists a material risk. A recommendation that retains a material risk cannot be treated as approval.',
}

def contains_leak(value):
    if isinstance(value, dict):
        return any(key in LEAK_KEYS or contains_leak(item) for key, item in value.items())
    if isinstance(value, list):
        return any(contains_leak(item) for item in value)
    return False

def inventory_requirements(items):
    """Sum only positive line quantities. A nonpositive line never reduces that demand."""
    demand={}
    nonpositive=False
    for name, qty in items:
        qty=int(qty)
        if qty<=0:
            nonpositive=True
            demand.setdefault(name, 0)
        else:
            demand[name]=demand.get(name, 0)+qty
    return demand, nonpositive

def mandatory_outcome(invoice, inventory, consistent, threshold):
    """Application policy. allow, reject, or hold. Agents do not receive this result."""
    items=invoice.get('items') or []
    demand, nonpositive=inventory_requirements(items)
    risks=['nonpositive_quantity'] if nonpositive else []
    for row in inventory:
        requested=demand[row['item']] if items else int(row['requested'])
        stock=row['stock']
        if requested<=0: risks.append('nonpositive_quantity')
        elif stock is None: risks.append('unknown_item')
        elif stock==0: risks.append('zero_stock')
        elif requested>stock: risks.append('stock_mismatch')
    if consistent is False:
        return 'hold','validation_failed',risks+['revision_conflict']
    if risks:
        return 'reject','validation_failed',risks
    if Decimal(invoice['amount'])>Decimal(threshold):
        return 'hold','high_value_review',['high_value_manual_review']
    return 'allow','all_checks_pass',[]

def _clone(value):
    if isinstance(value, dict): return {key:_clone(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)): return [_clone(item) for item in value]
    return value

def approval_view(invoice, inventory, field_evidence, policy, evidence, identity):
    """Role payload. Policy rules are included. The mandatory verdict is not."""
    payload={'invoice':_clone(invoice),'inventory':_clone(inventory),'field_evidence':_clone(field_evidence),'policy':_clone(policy),'evidence':_clone(evidence),'identity':_clone(identity)}
    if contains_leak(payload): raise InputError('approval evidence contained a forbidden verdict field')
    return payload

def recommend(payload):
    """Fact-based substitute. Extra verdict keys in the payload are ignored."""
    invoice=payload['invoice']; inventory=payload['inventory']; policy=payload['policy']
    decision,reason,risks=mandatory_outcome(invoice,inventory,payload.get('identity',{}).get('consistent',True),policy['threshold'])
    if decision=='allow': decision='approve'
    claims=[StockClaim(item=row['item'],stock=row['stock'],requested=int(row['requested'])) for row in inventory]
    rationale=f'{decision}: amount {invoice["amount"]} against threshold {policy["threshold"]} and {len(inventory)} inventory row(s).'
    return Opinion(decision=decision,reason_code=reason,rationale=rationale,rule_refs=sorted(RULES),evidence_ids=[item['id'] for item in payload['evidence']],risks=sorted(set(risks)),unresolved=[],stock_claims=claims,amount_claim=str(invoice['amount']))

def critique_of(payload):
    own=recommend(payload)
    opinion=Opinion.model_validate(payload['opinion'])
    catalog={item['id'] for item in payload['evidence']}
    discrepancies=[]
    if set(opinion.evidence_ids)-catalog or set(payload.get('opinion',{}).get('evidence_ids',[]))-catalog:
        discrepancies.append('unauthorized_evidence')
    actual={(row['item'],row['stock'],int(row['requested'])) for row in payload['inventory']}
    for claim in opinion.stock_claims:
        if (claim.item,claim.stock,claim.requested) not in actual: discrepancies.append('unsupported_stock_claim')
    if opinion.amount_claim not in (None,str(payload['invoice']['amount'])): discrepancies.append('unsupported_amount_claim')
    if opinion.decision!=own.decision or opinion.reason_code!=own.reason_code: discrepancies.append('decision_conflict')
    if any(ref not in RULES for ref in opinion.rule_refs): discrepancies.append('unknown_rule')
    accepted=not discrepancies
    feedback='' if accepted else 'The recommendation conflicts with the supplied inventory rows, amount, threshold, or evidence catalog. Reconsider from those records. Do not change them.'
    return Critique(accepted=accepted,evidence_ids=[item['id'] for item in payload['evidence']],issue_code='none' if accepted else 'decision_conflict',disposition=own.decision,discrepancies=sorted(set(discrepancies)),rule_refs=sorted(RULES),feedback=feedback,unresolved=not accepted)

def _claims_ok(opinion, inventory, invoice):
    actual={(row['item'],row['stock'],int(row['requested'])) for row in inventory}
    for claim in opinion.stock_claims:
        if (claim.item,claim.stock,claim.requested) not in actual: return False
    if opinion.amount_claim not in (None,str(invoice['amount'])): return False
    if opinion.decision=='approve':
        claimed={(claim.item,claim.stock,claim.requested) for claim in opinion.stock_claims}
        if claimed!=actual or opinion.amount_claim!=str(invoice['amount']) or not opinion.evidence_ids or not opinion.rule_refs: return False
    return True

def _payment_coverage(decision, evidence_ids, rule_refs, evidence):
    """An approve citation must cover this invoice, its stock, its policy, and its identity."""
    if decision!='approve': return None
    needed={item['id'] for item in evidence if item.get('kind') in PAYMENT_KINDS}
    if not needed <= set(evidence_ids): return 'unsupported_evidence'
    if not PAYMENT_RULES <= set(rule_refs): return 'unsupported_claim'
    return None

def _known_discrepancies(critique):
    return [item for item in critique.discrepancies if item in CORRECTION_MESSAGES]

def _response_conflict(opinion, critique):
    if opinion.decision=='approve' and (opinion.reason_code!='all_checks_pass' or opinion.unresolved or opinion.risks):
        return 'verification_disagreement'
    if _known_discrepancies(critique): return 'verification_disagreement'
    # An approve citation stays strict. A free-text note does not erase a matched rejection or hold.
    if critique.disposition=='approve' and (critique.discrepancies or critique.unresolved or not critique.accepted or critique.issue_code!='none'):
        return 'verification_disagreement'
    return None

def assessment(opinion, critique, evidence, inventory, invoice):
    """Whether the agents' pair is usable. This does not authorize payment."""
    catalog={item['id'] for item in evidence}
    if set(opinion.evidence_ids)-catalog or set(critique.evidence_ids)-catalog: return False,'unsupported_evidence'
    # An unlisted rule blocks an approval citation. It does not veto a fact-matching rejection.
    if (opinion.decision=='approve' and any(ref not in RULES for ref in opinion.rule_refs)) or (critique.disposition=='approve' and any(ref not in RULES for ref in critique.rule_refs)): return False,'unsupported_claim'
    if not _claims_ok(opinion,inventory,invoice): return False,'unsupported_claim'
    for decision, ids, rules in ((opinion.decision, opinion.evidence_ids, opinion.rule_refs), (critique.disposition, critique.evidence_ids, critique.rule_refs)):
        problem=_payment_coverage(decision, ids, rules, evidence)
        if problem: return False, problem
    conflict=_response_conflict(opinion, critique)
    if conflict: return False, conflict
    # A shared reject or hold can carry a generic unresolved flag. Mandatory policy still decides payment.
    if critique.disposition==opinion.decision and opinion.decision in ('reject','hold'): return True,'none'
    aligned=critique.accepted and critique.issue_code=='none' and not critique.unresolved and critique.disposition==opinion.decision
    if not aligned: return False,'verification_disagreement'
    return True,'none'

def inventory_decision_note(inventory, amount, threshold):
    """Facts for one correction. This does not state a precomputed verdict."""
    rows=[row for row in inventory or [] if isinstance(row, dict)]
    if not rows: return ''
    if any(row.get('stock') is None for row in rows):
        return 'A null stock value means the item is absent from inventory. That is a confirmed unknown item and a rejection for validation_failed, not missing evidence.'
    failed=[]
    for row in rows:
        stock, requested=row.get('stock'), row.get('requested')
        if not isinstance(stock, int) or not isinstance(requested, int) or requested<=0 or stock==0 or requested>stock:
            failed.append(row)
    above=False
    try: above=Decimal(str(amount))>Decimal(str(threshold))
    except Exception: above=False
    if failed:
        note='The requested quantity is already the aggregate of repeated lines. Nonpositive quantity, zero stock, or requested quantity above stock is a rejection for validation_failed.'
        if above: note+=' An amount above the threshold does not turn that inventory failure into a hold.'
        return note
    if above: return 'Inventory is sufficient, and an amount above the threshold is a hold for high_value_review rather than an inventory rejection.'
    return 'Every supplied row has stock at least the aggregated requested quantity, and the amount is not above the threshold. Those records support approve with all_checks_pass. A hold needs a specific named discrepancy.'

def correction_message(opinion, critique, review_code):
    """Application text for one retry. Model feedback is not an instruction."""
    selected=[]
    def add(code):
        if code in CORRECTION_MESSAGES and code not in selected: selected.append(code)
    for item in critique.discrepancies: add(item)
    if opinion.decision=='approve' and opinion.unresolved: add('unresolved_issue')
    if opinion.decision=='approve' and opinion.reason_code!='all_checks_pass': add('incompatible_reason')
    if opinion.decision=='approve' and opinion.risks: add('material_risk')
    add(review_code)
    if not selected: add('decision_conflict')
    return ' '.join(CORRECTION_MESSAGES[code] for code in selected)
