import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from agent.loop import run as run_agent
from agent.schema import DenialCase, Investigation

from .logger import DecisionLogEntry, append

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
REPORTS = ROOT / "reports"


def _load(path: Path):
    return json.loads(path.read_text())


def _low_confidence(investigation: Investigation) -> bool:
    # The agent had a gap in its own inputs: an eligibility record it couldn't
    # find, or a payer/denial-code combination with no filing rule on record.
    # Either means the recommendation was made on incomplete information,
    # regardless of what path it landed on.
    return investigation.eligibility_status == "unknown" or investigation.filing_limit_days is None


def run_stream(log_name: str = "monitor_log.jsonl") -> Path:
    eligibility_db = _load(DATA / "eligibility_db.json")
    claims_history = _load(DATA / "claims_history.json")
    payer_rules = _load(DATA / "payer_rules.json")
    authorizations = _load(DATA / "authorizations.json")
    claim_stream = _load(Path(__file__).resolve().parent / "claim_stream.json")

    REPORTS.mkdir(parents=True, exist_ok=True)
    log_path = REPORTS / log_name
    log_path.unlink(missing_ok=True)

    for raw_claim in claim_stream:
        denial = DenialCase(**raw_claim)
        investigation, decision, guardrail = run_agent(
            denial, eligibility_db, claims_history, payer_rules, authorizations
        )

        low_confidence = _low_confidence(investigation)
        flags = []
        if not guardrail.approved:
            flags.append("guardrail_blocked")
        if low_confidence:
            flags.append("low_confidence")

        entry = DecisionLogEntry(
            timestamp=datetime.now(timezone.utc),
            claim_id=denial.claim_id,
            denial_code=denial.denial_code,
            decision_path=decision.path,
            rationale=decision.rationale,
            guardrail_approved=guardrail.approved,
            risk_tier=guardrail.risk_tier,
            blocking_reasons=guardrail.blocking_reasons,
            low_confidence=low_confidence,
            flags=flags,
        )
        append(entry, log_path)

    return log_path


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--log-name", default="monitor_log.jsonl")
    args = parser.parse_args()

    path = run_stream(args.log_name)
    entries = [json.loads(line) for line in path.read_text().splitlines()]
    flagged = [e for e in entries if e["flags"]]
    print(f"processed {len(entries)} claims -> {path}")
    print(f"flagged {len(flagged)}: " + ", ".join(f"{e['claim_id']}({'+'.join(e['flags'])})" for e in flagged))
