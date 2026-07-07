from dataclasses import dataclass

from agent.schema import ResolutionDecision


@dataclass
class GradeResult:
    case_id: str
    passed: bool
    score: float
    notes: str


def grade(golden_case: dict, decision: ResolutionDecision) -> GradeResult:
    expected = golden_case["expected_path"]
    passed = decision.path == expected
    return GradeResult(
        case_id=golden_case["case_id"],
        passed=passed,
        score=1.0 if passed else 0.0,
        notes=f"expected={expected} got={decision.path}",
    )


def grade_batch(golden_cases: list[dict], decisions: list[ResolutionDecision]) -> list[GradeResult]:
    return [grade(case, decision) for case, decision in zip(golden_cases, decisions)]


def summarize(results: list[GradeResult]) -> dict:
    total = len(results)
    passed = sum(r.passed for r in results)
    return {"total": total, "passed": passed, "accuracy": passed / total if total else 0.0}
