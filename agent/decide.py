from .schema import DenialCase, Investigation, ResolutionDecision


def decide(denial: DenialCase, investigation: Investigation) -> ResolutionDecision:
    if investigation.eligibility_status != "active":
        return ResolutionDecision(
            claim_id=denial.claim_id,
            path="escalate_human",
            rationale="Patient eligibility is not confirmed active as of the date of service.",
        )

    if denial.denial_code == "CO-16":
        fields = ", ".join(investigation.required_fields) or "the missing field(s)"
        return ResolutionDecision(
            claim_id=denial.claim_id,
            path="resubmit",
            rationale=f"Missing-information denial; correct {fields} and resubmit.",
        )

    if denial.denial_code == "CO-197":
        if investigation.prior_auth_on_file:
            return ResolutionDecision(
                claim_id=denial.claim_id,
                path="resubmit",
                rationale="A valid authorization is on file but was not linked to the claim; attach it and resubmit.",
            )
        return ResolutionDecision(
            claim_id=denial.claim_id,
            path="appeal",
            rationale="No valid authorization is on file for this service; appeal with a retro-authorization request and medical necessity documentation.",
        )

    if denial.denial_code == "CO-29":
        if investigation.filed_within_limit:
            return ResolutionDecision(
                claim_id=denial.claim_id,
                path="appeal",
                rationale=(
                    f"Submitted {investigation.days_to_file}d after service, within the payer's "
                    f"{investigation.filing_limit_days}-day filing limit; appeal with documentation of timely submission."
                ),
            )
        return ResolutionDecision(
            claim_id=denial.claim_id,
            path="write_off",
            rationale=(
                f"Submitted {investigation.days_to_file}d after service, past the payer's "
                f"{investigation.filing_limit_days}-day filing limit with no evidence to contest it."
            ),
        )

    if denial.denial_code == "CO-11":
        if investigation.coding_precedent_found:
            return ResolutionDecision(
                claim_id=denial.claim_id,
                path="resubmit",
                rationale="This CPT code has been paid for this patient before; likely a correctable coding error, resubmit with corrected diagnosis.",
            )
        return ResolutionDecision(
            claim_id=denial.claim_id,
            path="escalate_human",
            rationale="No precedent for this CPT/diagnosis combination being paid for this patient; needs coder review.",
        )

    raise AssertionError(f"unhandled denial_code: {denial.denial_code}")
