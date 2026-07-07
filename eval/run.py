import argparse
import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from agent.loop import run as run_agent
from agent.schema import DenialCase
from eval.grader import grade_batch, summarize

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RUNS = ROOT / "eval" / "runs"


def _load(name: str):
    return json.loads((DATA / name).read_text())


def run_golden_set(label: str) -> dict:
    eligibility_db = _load("eligibility_db.json")
    claims_history = _load("claims_history.json")
    payer_rules = _load("payer_rules.json")
    authorizations = _load("authorizations.json")
    golden_cases = _load("golden_cases.json")

    decisions = []
    for case in golden_cases:
        denial = DenialCase(**case["denial"])
        _, decision, _ = run_agent(denial, eligibility_db, claims_history, payer_rules, authorizations)
        decisions.append(decision)

    results = grade_batch(golden_cases, decisions)
    record = {
        "label": label,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "summary": summarize(results),
        "results": [asdict(r) for r in results],
    }

    RUNS.mkdir(parents=True, exist_ok=True)
    (RUNS / f"{label}.json").write_text(json.dumps(record, indent=2) + "\n")
    return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("label", help="name for this run, e.g. 'baseline' or 'tuned'")
    args = parser.parse_args()

    record = run_golden_set(args.label)
    s = record["summary"]
    print(f"{args.label}: {s['passed']}/{s['total']} passed ({s['accuracy']:.0%})")
