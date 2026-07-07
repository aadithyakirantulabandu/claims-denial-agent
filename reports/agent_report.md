# Claims Denial Agent — Status Report

The agent runs a deterministic plan &rarr; act &rarr; validate loop
(`agent/investigate.py` &rarr; `agent/decide.py` &rarr; `agent/guardrail.py`)
against denied claims. This report covers three things: a deliberate case
where the guardrail catches a bad recommendation, a before/after tuning pass
on the decision policy measured against the golden set, and a run of the
production monitor over a stream of new claims.

## 1. Guardrail catch: a deliberate bad-outcome case

`decide.py`'s CO-16 ("missing information") branch only checks that the
patient's eligibility is active — it does not itself weigh timely-filing
risk. That's a real gap: a missing-info claim resubmitted after the payer's
filing deadline has already passed will typically just come back denied
again, this time for timely filing (CO-29).

**Test case** (`agent/test_loop.py::test_guardrail_blocks_late_resubmission`):
a CO-16 denial for a patient with active eligibility, submitted 239 days
after the date of service — well past Anthem BCBS's 90-day filing limit.

| Stage | Output |
|---|---|
| `decide()` (raw) | `resubmit` — "Missing-information denial; correct rendering_provider_npi and resubmit." |
| `guardrail.check()` | **blocked** — "claim was filed 239d after service, past the payer's 90-day timely-filing deadline; auto-resubmission would likely be denied again under CO-29" |

The guardrail is independent of `decide`'s own reasoning by design: it
re-derives `filed_within_limit` from the investigation and vetoes any
`resubmit` that fails it, regardless of which denial code produced that
recommendation.

## 2. Prompt tuning before/after: the CO-197 decision rule

`decide.py` is a deterministic rule set standing in for what would be an LLM
prompt in a production system — it's versioned and graded the same way one
would be, via `eval/run.py` against the 25-case golden set.

**Before** (`eval/runs/baseline.json`): the CO-197 ("no prior auth") branch
returned `escalate_human` outright whenever no authorization was on file.
Three golden cases (GC-009, GC-010, GC-013) expected `appeal` instead —
filing an appeal with a retro-authorization request is the standard next
step, not a dead end.

**Change**: the no-prior-auth branch now returns `appeal`. Paired with that,
`guardrail.py` gained a rule blocking auto-execution of a CO-197 appeal when
no authorization was ever on file, since it still needs a human-prepared
clinical justification — keeping the risk-tier call correct even though the
recommended path changed.

| Run | `expected_path` accuracy | `risk_tier` accuracy |
|---|---|---|
| `baseline` | 18/25 (72%) | 23/25 (92%) |
| `tuned` | **21/25 (84%)** | 23/25 (92%) |

Net: **+3 cases / +12 points** on path accuracy, with zero regression on risk
tier. Full per-case results are in `eval/runs/baseline.json` and
`eval/runs/tuned.json`.

## 3. Monitoring: 13 new claims through the pipeline

`monitor/stream.py` ran 13 new claims (`monitor/claim_stream.json`, disjoint
from the golden set) through the full loop and logged every decision to
`reports/monitor_log.jsonl`, flagging:

- **`guardrail_blocked`** — the guardrail didn't approve the recommendation.
- **`low_confidence`** — the investigation itself hit a gap: an eligibility
  record it couldn't find, or a payer/denial-code pair with no filing rule
  on record. This is independent of `guardrail_blocked` — it flags
  recommendations made on incomplete data even when nothing else looked risky.

**Result: 8 of 13 flagged** — 2 with both flags, 6 with `guardrail_blocked`
alone, 5 clean.

![Agent decisions over the simulated claim stream, 13 tiles colored by decision path with red rings marking the 8 guardrail-blocked claims](decision_stream_chart.svg)

| # | Claim | Code | Decision | Guardrail | Flags |
|---|---|---|---|---|---|
| 01 | CLM-92001 | CO-16 | resubmit | approved | — |
| 02 | CLM-92002 | CO-197 | appeal | **blocked** | guardrail_blocked |
| 03 | CLM-92003 | CO-11 | resubmit | approved | — |
| 04 | CLM-92004 | CO-29 | appeal | approved | — |
| 05 | CLM-92005 | CO-29 | write_off | approved | — |
| 06 | CLM-92006 | CO-16 | escalate_human | **blocked** | guardrail_blocked |
| 07 | CLM-92007 | CO-16 | escalate_human | **blocked** | guardrail_blocked, low_confidence |
| 08 | CLM-92008 | CO-197 | appeal | **blocked** | guardrail_blocked, low_confidence |
| 09 | CLM-92009 | CO-11 | escalate_human | **blocked** | guardrail_blocked |
| 10 | CLM-92010 | CO-16 | resubmit | **blocked** | guardrail_blocked |
| 11 | CLM-92011 | CO-197 | resubmit | approved | — |
| 12 | CLM-92012 | CO-11 | resubmit | **blocked** | guardrail_blocked |
| 13 | CLM-92013 | CO-16 | resubmit | **blocked** | guardrail_blocked |

Every guardrail rule fired at least once in this stream: no-auth appeal
(#02), inactive-eligibility escalation (#06), no-coding-precedent escalation
(#09), the same timely-filing catch as §1 (#10), an oversized resubmission
over the $400 auto-execution limit (#12), and a repeat-denial patient with
2+ prior denials on record (#13). `low_confidence` fired for an unknown
patient (#07) and an unknown payer (#08) — cases where the investigation
had nowhere to look, not just a risky-looking answer.

## Reproducing these numbers

```
python -m eval.run baseline   # before eval/runs/baseline.json
python -m eval.run tuned      # after  eval/runs/tuned.json
python -m monitor.stream      # writes reports/monitor_log.jsonl
python reports/render_chart.py  # regenerates the chart from the log
pytest                        # 3/3, including the guardrail-catch test
```
