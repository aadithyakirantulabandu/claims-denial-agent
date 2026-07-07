# Claims Denial Agent

Agentic system for resolving healthcare claims denials. The agent runs a
plan &rarr; act &rarr; validate loop over each denial: investigate the claim
against eligibility, history, and payer rules; decide a resolution path;
then run a guardrail check before anything is executed.

`agent/` implements a deterministic, rule-based baseline (no LLM calls) so
the loop can be graded end-to-end against the golden set from day one — the
rule set in `decide.py` stands in for what would be an LLM prompt in a
production system, and is versioned/graded the same way one would be.
`monitor/` is implemented end to end: `monitor/stream.py` runs a fixed set of
new claims through the loop and logs each decision to `/reports`.

## Layout

- `agent/` — the plan/act/validate loop.
  - `schema.py` — `DenialCase`, `Investigation`, `ResolutionDecision`, `GuardrailResult`.
  - `investigate.py` — plan stage: checks eligibility history (active/inactive as of
    date of service), filing deadline (days-to-file vs. the payer's limit), prior
    authorization (valid auth on file for that payer/CPT/date), and coding accuracy
    (a prior paid claim for the same patient/CPT as precedent).
  - `decide.py` — act stage: picks one of `resubmit`, `appeal`, `write_off`,
    `escalate_human` from the investigation, keyed off the denial code.
  - `guardrail.py` — validate stage, independent of `decide`'s own reasoning:
    blocks auto-resubmission if the claim is past its payer's timely-filing
    deadline (catches decide()'s CO-16 path, which doesn't itself check filing
    deadlines), blocks a CO-197 appeal filed with no authorization ever on
    record (needs a human-prepared retro-auth justification), requires
    escalation on write-offs over $50, blocks any billed amount over $400, and
    blocks patients with 2+ prior denials on record.
  - `loop.py` — wires the three stages together, returning
    `(Investigation, ResolutionDecision, GuardrailResult)`.
  - `test_loop.py` — runs the loop over all 25 golden cases and asserts risk-tier
    agreement stays at/above 80% (currently 23/25); regression guard, not a full
    eval harness. Also has `test_guardrail_blocks_late_resubmission`: a deliberate
    case where `decide()`'s raw recommendation (resubmit a CO-16 denial) would
    fail again as a timely-filing denial, and the guardrail blocks it.
- `data/` — mock system-of-record data and test fixtures.
  - `schema/denial.schema.json` — JSON Schema for a denial case (mirrors `agent/schema.py`).
  - `eligibility_db.json`, `claims_history.json`, `payer_rules.json`, `authorizations.json` — mock backends.
  - `golden_cases.json` — 25 synthetic denied claims across CO-16 (missing info),
    CO-197 (no prior auth), CO-29 (timely filing), and CO-11 (coding mismatch),
    each tagged `safe-to-automate` or `requires-human-review` with an expected
    resolution path.
  - `PAT-2001` in `eligibility_db.json`/`claims_history.json` exists only for the
    monitor's repeat-denial demo below — no golden case references it, so it
    doesn't affect grading.
- `eval/` — grading against the golden set.
  - `grader.py` — `grade` scores one decision against a golden case's `expected_path`
    (1.0/0.0); `grade_batch` and `summarize` roll that up into pass count/accuracy.
  - `run.py` — runs the full agent loop over `data/golden_cases.json`, grades it,
    and writes a labeled, timestamped record to `runs/`. Usage: `python -m eval.run <label>`.
  - `runs/baseline.json`, `runs/tuned.json` — a before/after pair proving out a
    decision-policy change (see below).
- `monitor/` — simulated production monitoring.
  - `claim_stream.json` — 13 new claims (not in the golden set) covering every
    denial code and every guardrail rule at least once, including an unknown
    patient, an unknown payer, a stale resubmission, an oversized write-off/
    resubmission, and a repeat-denial patient.
  - `logger.py` — `DecisionLogEntry` (one record per claim: decision, guardrail
    result, confidence, flags) and `append`, which writes it as a JSONL line.
  - `stream.py` — runs the claim stream through `agent.loop.run`, flags
    `guardrail_blocked` (guardrail didn't approve) and `low_confidence`
    (investigation hit a gap in its own data: an eligibility record it
    couldn't find, or a payer/denial-code pair with no filing rule on
    record), and writes the log to `/reports`. Usage: `python -m monitor.stream`.
  - `test_stream.py` — asserts the flagging logic on a few known cases from
    the stream (a clean case, the two combined-flag cases, and the live
    timely-filing catch).
- `reports/` — write-ups, charts, and monitor logs.
  - `monitor_log.jsonl` — output of the latest `python -m monitor.stream` run:
    13 claims processed, 8 flagged (2 for both `low_confidence` and
    `guardrail_blocked`, 6 for `guardrail_blocked` alone), 5 clean.
  - `render_chart.py` — reads `monitor_log.jsonl` and writes
    `decision_stream_chart.svg` (one tile per claim, colored by decision path,
    red ring on guardrail-blocked claims).
  - `agent_report.md` — the write-up: the guardrail-catch case, the CO-197
    tuning before/after, and the monitoring run, with the chart embedded.

Note: the rule-based `decide` only has access to what `investigate` can derive
from the mock data sources — it can't see the golden set's hidden `context`
(that's ground truth for grading, not agent input). It currently matches the
golden `risk_tier` on 23/25; the remaining misses (e.g. GC-006's missing NPI
isn't recoverable from any mock source) are realistic gaps that a real eval
harness or an LLM-driven `decide` would need to close.

## Before/after: tuning the CO-197 decision rule

`eval/runs/baseline.json` (`python -m eval.run baseline`, current `decide.py`
at the time): **18/25 (72%)** on `expected_path`.

The CO-197 ("no prior auth") branch recommended `escalate_human` outright
whenever no authorization was on file. Three golden cases (GC-009, GC-010,
GC-013) expect `appeal` instead — filing an appeal with a retro-authorization
request is the standard next step, not a dead-end escalation.

**Change**: in `agent/decide.py`, the no-prior-auth branch now returns
`appeal` (with a retro-auth rationale) instead of `escalate_human`. Paired
with that, `agent/guardrail.py` gained a rule blocking auto-execution of a
CO-197 appeal when no authorization was ever on file, since that appeal still
needs a human-prepared clinical justification — this keeps the risk-tier call
correct for those same cases even though the recommended path changed.

`eval/runs/tuned.json` (`python -m eval.run tuned`, after the change):
**21/25 (84%)** on `expected_path` — a real +3 case, +12 point improvement,
with `risk_tier` accuracy unchanged at 23/25 (verified by rerunning
`agent/test_loop.py`, which checks tier agreement independent of path).

Reproduce: `python -m eval.run <label>` any time after changing `decide.py`
or `guardrail.py`, then diff the `summary` blocks in `eval/runs/*.json`.

## Setup

```
pip install -r requirements.txt
```
