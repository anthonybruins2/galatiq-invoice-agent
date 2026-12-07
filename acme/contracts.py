from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator
from decimal import Decimal

class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)

class Config(Strict):
    model: str = 'grok-4.7'
    invoice_root: str = 'data'
    runtime_dir: str = 'runtime'
    high_value_threshold: str = '10000.00'
    max_file_bytes: int = Field(default=2_000_000, ge=1, le=10_000_000)
    max_evidence_chars: int = Field(default=24000, ge=100, le=100000)
    retrieval_budget_chars: int = Field(default=24000, ge=1, le=100000)
    model_input_budget_chars: int = Field(default=100000, ge=1, le=300000)
    max_model_calls: int = Field(default=8, ge=1, le=20)
    max_output_tokens: int = Field(default=3500, ge=100, le=10000)
    timeout_seconds: int = Field(default=30, ge=1, le=120)
    run_deadline_seconds: int = Field(default=180, ge=1, le=600)
    allow_external_evidence: bool = False
    min_request_interval_seconds: float = Field(default=0, ge=0, le=30)
    max_requests_per_window: int = Field(default=0, ge=0, le=1000)
    request_window_seconds: int = Field(default=60, ge=1, le=3600)
    max_tokens_per_window: int = Field(default=0, ge=0, le=10_000_000)
    token_window_seconds: int = Field(default=60, ge=1, le=3600)
    rate_limit_backoff_seconds: float = Field(default=1, ge=0, le=60)
    rate_limit_backoff_cap_seconds: float = Field(default=8, ge=0, le=120)
    @field_validator('high_value_threshold')
    @classmethod
    def threshold_valid(cls,v):
        try: d=Decimal(v)
        except Exception: raise ValueError('invalid threshold') from None
        if not d.is_finite() or d<=0: raise ValueError('threshold must be positive and finite')
        return v

class Fact(Strict):
    value: str
    anchor: str
    quote: str

class Line(Strict):
    item: Fact
    quantity: Fact

class Invoice(Strict):
    invoice_id: Fact | None
    vendor: Fact | None
    amount: Fact | None
    due_date: Fact | None
    items: list[Line]

class Lookup(Strict):
    items: list[str]

class Stock(Strict):
    item: str
    stock: int | None
    source: str

class StockClaim(Strict):
    item: str
    stock: int | None
    requested: int

class Opinion(Strict):
    decision: Literal['approve','hold','reject'] = Field(description='approve when every supplied row has stock at least the aggregated requested quantity and the amount is not above the threshold; reject a confirmed inventory failure; hold an amount above the threshold or a named discrepancy')
    evidence_ids: list[str] = Field(description='Identifiers copied from the supplied evidence catalog')
    reason_code: Literal['all_checks_pass','validation_failed','high_value_review','insufficient_evidence','uncertain'] = Field(description='all_checks_pass with approve; validation_failed for unknown, zero, or insufficient stock; high_value_review for an amount above the threshold; insufficient_evidence when a required record is absent; uncertain only with a named discrepancy')
    rationale: str = ''
    rule_refs: list[str] = Field(default_factory=list, description='For approve, include inventory-eligibility, high-value-threshold, and evidence-support')
    risks: list[str] = Field(default_factory=list, description='Empty when approving. Use unknown_item, zero_stock, stock_mismatch, or nonpositive_quantity for a confirmed inventory failure')
    unresolved: list[str] = Field(default_factory=list, description='Empty when the supplied rows settle the decision. A null stock value is a confirmed unknown item, not an unresolved item')
    stock_claims: list[StockClaim] = Field(default_factory=list, description='One claim per supplied inventory row. requested is the aggregated quantity')
    amount_claim: str | None = Field(default=None, description='The verified invoice amount, unchanged')

class Critique(Strict):
    accepted: bool = Field(description='True only when the disposition matches a fact-supported approval recommendation and issue_code is none')
    evidence_ids: list[str] = Field(description='Identifiers copied from the supplied evidence catalog')
    issue_code: Literal['none','decision_conflict','missing_evidence','uncertain'] = Field(description='none when the decision is accepted; otherwise decision_conflict, missing_evidence, or uncertain, with the specific discrepancy named')
    disposition: Literal['approve','hold','reject'] = Field(default='hold', description='The decision required by the supplied policy and inventory rows')
    discrepancies: list[str] = Field(default_factory=list, description='Empty when accepted. Otherwise a specific discrepancy, not a generic note')
    rule_refs: list[str] = Field(default_factory=list, description='For an approve disposition, include inventory-eligibility, high-value-threshold, and evidence-support')
    feedback: str = ''
    unresolved: bool = Field(default=True, description='False when the supplied records settle the disposition. True only when a specific discrepancy remains. A null stock value is not unresolved')

class FieldVerification(Strict):
    field: str
    status: Literal['verified','unresolved']
    anchor: str | None = None

class ExtractionHandoff(Strict):
    coverage: Literal['complete','incomplete']
    continue_to_validation: bool
    reason_codes: list[str]
    conflicts: list[str]
    fields: list[FieldVerification]
    retrieval_coverage: Literal['complete','incomplete'] = 'complete'
    recognition_coverage: Literal['complete','incomplete'] = 'complete'
    extraction_coverage: Literal['complete','incomplete'] = 'complete'
    verification_coverage: Literal['complete','incomplete'] = 'complete'

class InputError(Exception):
    def __init__(self, message='', codes=None):
        super().__init__(message)
        self.codes = list(codes or [])
class AccessError(Exception): pass
class ModelError(Exception):
    def __init__(self, message='', diagnostics=None):
        super().__init__(message)
        self.diagnostics = dict(diagnostics or {})
