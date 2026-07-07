import json

from .stream import run_stream


def test_stream_flags_low_confidence_and_guardrail_blocked():
    log_path = run_stream("test_stream_log.jsonl")
    try:
        entries = {json.loads(line)["claim_id"]: json.loads(line) for line in log_path.read_text().splitlines()}
        assert len(entries) == 13

        assert entries["CLM-92001"]["flags"] == []  # clean resubmit, nothing missing

        unknown_patient = entries["CLM-92007"]
        assert set(unknown_patient["flags"]) == {"guardrail_blocked", "low_confidence"}

        unknown_payer = entries["CLM-92008"]
        assert set(unknown_payer["flags"]) == {"guardrail_blocked", "low_confidence"}

        assert entries["CLM-92010"]["flags"] == ["guardrail_blocked"]  # late resubmission caught
    finally:
        log_path.unlink(missing_ok=True)
