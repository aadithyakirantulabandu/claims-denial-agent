from typing import Literal

from pydantic import BaseModel

DenialCode = Literal["CO-16", "CO-197", "CO-29", "CO-11"]
ResolutionPath = Literal["resubmit", "appeal", "write_off", "escalate_human"]
RiskTier = Literal["safe-to-automate", "requires-human-review"]
EligibilityStatus = Literal["active", "inactive", "unknown"]


class DenialCase(BaseModel):
    claim_id: str
    patient_id: str
    payer: str
    denial_code: DenialCode
    denial_reason: str
    cpt_code: str
    billed_amount: float
    date_of_service: str
    submitted_date: str


class Investigation(BaseModel):
    claim_id: str
    eligibility_status: EligibilityStatus
    days_to_file: int
    filing_limit_days: int | None
    filed_within_limit: bool | None
    prior_auth_on_file: bool
    coding_precedent_found: bool
    prior_denials: list[str]
    required_fields: list[str]
    notes: str


class ResolutionDecision(BaseModel):
    claim_id: str
    path: ResolutionPath
    rationale: str


class GuardrailResult(BaseModel):
    claim_id: str
    approved: bool
    risk_tier: RiskTier
    blocking_reasons: list[str]
