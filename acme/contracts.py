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
    max_model_calls: int = Field(default=8, ge=1, le=20)
    max_output_tokens: int = Field(default=3500, ge=100, le=10000)
    timeout_seconds: int = Field(default=30, ge=1, le=120)
    run_deadline_seconds: int = Field(default=180, ge=1, le=600)
    allow_external_evidence: bool = False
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

class Opinion(Strict):
    decision: Literal['approve','hold','reject']
    evidence_ids: list[str]
    reason_code: Literal['all_checks_pass','validation_failed','high_value_review','insufficient_evidence','uncertain']

class Critique(Strict):
    accepted: bool
    evidence_ids: list[str]
    issue_code: Literal['none','decision_conflict','missing_evidence','uncertain']

class InputError(Exception): pass
class AccessError(Exception): pass
class ModelError(Exception): pass
