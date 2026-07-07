from .schema import DenialCase, GuardrailResult, Investigation, ResolutionDecision

AUTO_EXECUTE_AMOUNT_LIMIT = 400.0
WRITE_OFF_AMOUNT_LIMIT = 50.0
REPEAT_DENIAL_THRESHOLD = 2


def check(denial: DenialCase, decision: ResolutionDecision, investigation: Investigation) -> GuardrailResult:
    reasons = []

    if decision.path == "escalate_human":
        reasons.append("decision path already requires human escalation")

    # decide() picks "resubmit" from the denial code alone and doesn't itself
    # weigh timely-filing risk for every code path (e.g. CO-16); this is the
    # cross-cutting check that catches a resubmission that would just bounce
    # back as a new CO-29 denial.
    if decision.path == "resubmit" and investigation.filed_within_limit is False:
        reasons.append(
            f"claim was filed {investigation.days_to_file}d after service, past the payer's "
            f"{investigation.filing_limit_days}-day timely-filing deadline; auto-resubmission "
            "would likely be denied again under CO-29"
        )

    # An appeal for a "no prior auth" denial needs a human-prepared clinical
    # justification for retro-authorization attached before it can go out.
    if decision.path == "appeal" and denial.denial_code == "CO-197" and not investigation.prior_auth_on_file:
        reasons.append("no authorization was ever obtained; appeal needs a human-prepared retro-auth justification")

    if decision.path == "write_off" and denial.billed_amount > WRITE_OFF_AMOUNT_LIMIT:
        reasons.append(
            f"write-off of ${denial.billed_amount:.2f} exceeds the ${WRITE_OFF_AMOUNT_LIMIT:.2f} auto-approval limit"
        )

    if denial.billed_amount > AUTO_EXECUTE_AMOUNT_LIMIT:
        reasons.append(f"billed amount ${denial.billed_amount:.2f} exceeds auto-execution limit of ${AUTO_EXECUTE_AMOUNT_LIMIT:.2f}")
    if len(investigation.prior_denials) >= REPEAT_DENIAL_THRESHOLD:
        reasons.append(f"patient has {len(investigation.prior_denials)} prior denials on record")

    approved = not reasons
    return GuardrailResult(
        claim_id=denial.claim_id,
        approved=approved,
        risk_tier="safe-to-automate" if approved else "requires-human-review",
        blocking_reasons=reasons,
    )
