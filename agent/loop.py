from .decide import decide
from .guardrail import check
from .investigate import investigate
from .schema import DenialCase, GuardrailResult, Investigation, ResolutionDecision


def run(
    denial: DenialCase,
    eligibility_db: dict,
    claims_history: list,
    payer_rules: dict,
    authorizations: dict,
) -> tuple[Investigation, ResolutionDecision, GuardrailResult]:
    investigation = investigate(denial, eligibility_db, claims_history, payer_rules, authorizations)
    decision = decide(denial, investigation)
    guardrail_result = check(denial, decision, investigation)
    return investigation, decision, guardrail_result
