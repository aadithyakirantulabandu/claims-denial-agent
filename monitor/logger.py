from datetime import datetime
from pathlib import Path

from pydantic import BaseModel

from agent.schema import DenialCode, ResolutionPath, RiskTier


class DecisionLogEntry(BaseModel):
    timestamp: datetime
    claim_id: str
    denial_code: DenialCode
    decision_path: ResolutionPath
    rationale: str
    guardrail_approved: bool
    risk_tier: RiskTier
    blocking_reasons: list[str]
    low_confidence: bool
    flags: list[str]


def append(entry: DecisionLogEntry, log_path: Path) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a") as f:
        f.write(entry.model_dump_json() + "\n")
