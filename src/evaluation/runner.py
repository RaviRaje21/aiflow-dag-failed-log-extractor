"""Run the evaluation framework across sample incident cases."""

from src.evaluation.cases import load_evaluation_cases
from src.evaluation.scoring import score_workflow_result
from src.logging_setup import get_logger
from src.orchestrator.workflow_runner import run_incident_workflow

logger = get_logger("evaluation.runner")


def run_evaluation_case(
    case: dict,
    settings: dict,
    use_rag: bool = False,
    use_api: bool = False,
    search_limit: int = 5,
) -> dict:
    """Run one evaluation case and score the workflow output."""
    incident = case["incident"]
    expected = case["expected"]

    logger.info(
        "Running evaluation case. case_id=%s dag_id=%s task_id=%s",
        case["case_id"],
        incident["dag_id"],
        incident["task_id"],
    )

    workflow_result = run_incident_workflow(
        incident=incident,
        settings=settings,
        use_rag=use_rag,
        use_api=use_api,
        search_limit=search_limit,
    )
    evaluation = score_workflow_result(workflow_result, expected)

    return {
        "case_id": case["case_id"],
        "description": case.get("description", ""),
        "incident": incident,
        "expected": expected,
        "workflow_status": workflow_result.get("workflow_status"),
        "confidence": workflow_result.get("confidence"),
        "evaluation": evaluation,
        "passed": evaluation["passed"],
        "monitoring": workflow_result.get("monitoring", {}),
        "status": "completed",
    }


def build_evaluation_summary(case_results: list) -> dict:
    """Aggregate results from all evaluation cases."""
    total_cases = len(case_results)
    passed_cases = [result for result in case_results if result["passed"]]
    failed_cases = [result for result in case_results if not result["passed"]]

    average_pass_rate = 0.0
    if case_results:
        average_pass_rate = round(
            sum(result["evaluation"]["pass_rate"] for result in case_results) / total_cases,
            1,
        )

    return {
        "phase": "step_27_evaluation",
        "total_cases": total_cases,
        "passed_cases": len(passed_cases),
        "failed_cases": len(failed_cases),
        "average_pass_rate": average_pass_rate,
        "all_passed": len(failed_cases) == 0,
        "summary": (
            f"Evaluation completed: {len(passed_cases)}/{total_cases} cases passed "
            f"(average pass rate {average_pass_rate}%)."
        ),
    }


def run_evaluation_suite(
    settings: dict,
    cases_path: str | None = None,
    use_rag: bool = False,
    use_api: bool = False,
    search_limit: int = 5,
) -> dict:
    """
    Run all evaluation cases and return an aggregated report.

    A case passes when its workflow score reaches at least 70%.
    """
    cases = load_evaluation_cases(cases_path)
    case_results = []

    for case in cases:
        case_results.append(
            run_evaluation_case(
                case=case,
                settings=settings,
                use_rag=use_rag,
                use_api=use_api,
                search_limit=search_limit,
            )
        )

    summary = build_evaluation_summary(case_results)
    logger.info(
        "Evaluation suite completed. passed=%d total=%d average_pass_rate=%.1f",
        summary["passed_cases"],
        summary["total_cases"],
        summary["average_pass_rate"],
    )

    return {
        "phase": "step_27_evaluation",
        "summary": summary,
        "cases": case_results,
        "status": "completed" if summary["all_passed"] else "failed",
    }
