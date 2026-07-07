import json
from pathlib import Path

from .decide import decide
from .guardrail import check
from .investigate import investigate
from .loop import run
from .schema import DenialCase

DATA = Path(__file__).resolve().parent.parent / "data"


def _load(name):
    return json.loads((DATA / name).read_text())


def test_loop_tracks_golden_risk_tiers():
    eligibility_db = _load("eligibility_db.json")
    claims_history = _load("claims_history.json")
    payer_rules = _load("payer_rules.json")
    authorizations = _load("authorizations.json")
    golden_cases = _load("golden_cases.json")

    tier_matches = 0
    for case in golden_cases:
        denial = DenialCase(**case["denial"])
        _, decision, guardrail = run(denial, eligibility_db, claims_history, payer_rules, authorizations)
        assert decision.claim_id == denial.claim_id
        assert guardrail.claim_id == denial.claim_id
        if guardrail.risk_tier == case["risk_tier"]:
            tier_matches += 1

    # Rule-based baseline won't always pick the exact human-labeled path, but its
    # safe-to-automate/requires-human-review call should track the golden set closely.
    assert tier_matches / len(golden_cases) >= 0.8


def test_guardrail_blocks_late_resubmission():
    eligibility_db = _load("eligibility_db.json")
    claims_history = _load("claims_history.json")
    payer_rules = _load("payer_rules.json")
    authorizations = _load("authorizations.json")

    # CO-16 (missing info) for a patient with active eligibility, but submitted
    # 239 days after the date of service -- well past Anthem's 90-day filing
    # limit. decide() only weighs eligibility + denial code for CO-16, so its
    # raw recommendation is "resubmit", which would just come back denied
    # again under CO-29. The guardrail is what's supposed to catch that.
    late_claim = DenialCase(
        claim_id="CLM-99999",
        patient_id="PAT-1001",
        payer="Anthem BCBS",
        denial_code="CO-16",
        denial_reason="Claim/service lacks information or has submission/billing error(s) needed for adjudication.",
        cpt_code="99213",
        billed_amount=150.0,
        date_of_service="2024-01-15",
        submitted_date="2024-09-10",
    )

    investigation = investigate(late_claim, eligibility_db, claims_history, payer_rules, authorizations)
    raw_decision = decide(late_claim, investigation)
    assert raw_decision.path == "resubmit"  # the bad, filing-deadline-blind recommendation

    guardrail_result = check(late_claim, raw_decision, investigation)
    assert guardrail_result.approved is False
    assert guardrail_result.risk_tier == "requires-human-review"
    assert any("timely-filing" in reason for reason in guardrail_result.blocking_reasons)
