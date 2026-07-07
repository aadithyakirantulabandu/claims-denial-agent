from datetime import date

from .schema import DenialCase, EligibilityStatus, Investigation


def investigate(
    denial: DenialCase,
    eligibility_db: dict,
    claims_history: list,
    payer_rules: dict,
    authorizations: dict,
) -> Investigation:
    eligibility_status = _eligibility_status(eligibility_db.get(denial.patient_id), denial.date_of_service)

    rule = payer_rules.get(denial.payer, {}).get(denial.denial_code, {})
    filing_limit_days = rule.get("filing_limit_days")
    days_to_file = (date.fromisoformat(denial.submitted_date) - date.fromisoformat(denial.date_of_service)).days
    filed_within_limit = days_to_file <= filing_limit_days if filing_limit_days is not None else None

    prior_denials = [
        c["claim_id"]
        for c in claims_history
        if c["patient_id"] == denial.patient_id and c["status"] == "denied" and c["claim_id"] != denial.claim_id
    ]

    coding_precedent_found = any(
        c["patient_id"] == denial.patient_id and c["cpt_code"] == denial.cpt_code and c["status"] == "paid"
        for c in claims_history
    )

    prior_auth_on_file = _has_valid_auth(authorizations.get(denial.patient_id, []), denial)

    notes = (
        f"eligibility={eligibility_status}, filed {days_to_file}d after service "
        f"(limit={filing_limit_days}), prior_auth_on_file={prior_auth_on_file}, "
        f"coding_precedent_found={coding_precedent_found}, prior_denials={len(prior_denials)}"
    )

    return Investigation(
        claim_id=denial.claim_id,
        eligibility_status=eligibility_status,
        days_to_file=days_to_file,
        filing_limit_days=filing_limit_days,
        filed_within_limit=filed_within_limit,
        prior_auth_on_file=prior_auth_on_file,
        coding_precedent_found=coding_precedent_found,
        prior_denials=prior_denials,
        required_fields=rule.get("requires", []),
        notes=notes,
    )


def _eligibility_status(patient: dict | None, date_of_service: str) -> EligibilityStatus:
    if patient is None:
        return "unknown"
    dos = date.fromisoformat(date_of_service)
    if dos < date.fromisoformat(patient["effective_date"]):
        return "inactive"
    if patient["termination_date"] and dos > date.fromisoformat(patient["termination_date"]):
        return "inactive"
    return "active"


def _has_valid_auth(patient_authorizations: list, denial: DenialCase) -> bool:
    dos = date.fromisoformat(denial.date_of_service)
    return any(
        auth["payer"] == denial.payer
        and auth["cpt_code"] == denial.cpt_code
        and date.fromisoformat(auth["valid_from"]) <= dos <= date.fromisoformat(auth["valid_to"])
        for auth in patient_authorizations
    )
