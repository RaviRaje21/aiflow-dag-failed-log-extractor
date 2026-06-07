"""Score workflow outputs against expected evaluation criteria."""

CONFIDENCE_RANK = {
    "low": 0,
    "medium": 1,
    "high": 2,
}


def normalize_text(value: str) -> str:
    """Lowercase text for keyword comparisons."""
    return value.strip().lower()


def confidence_meets_minimum(actual: str, minimum: str) -> bool:
    """Return True when actual confidence is at or above the minimum level."""
    actual_rank = CONFIDENCE_RANK.get(normalize_text(actual), 0)
    minimum_rank = CONFIDENCE_RANK.get(normalize_text(minimum), 0)
    return actual_rank >= minimum_rank


def text_contains_keywords(text: str, keywords: list) -> bool:
    """Return True when all keywords appear in the text."""
    normalized_text = normalize_text(text)
    return all(normalize_text(keyword) in normalized_text for keyword in keywords)


def text_contains_any_keyword(text: str, keywords: list) -> bool:
    """Return True when at least one keyword appears in the text."""
    normalized_text = normalize_text(text)
    return any(normalize_text(keyword) in normalized_text for keyword in keywords)


def build_check_result(
    name: str,
    passed: bool,
    expected,
    actual,
    weight: int,
    detail: str,
) -> dict:
    """Create one evaluation check result."""
    return {
        "name": name,
        "passed": passed,
        "expected": expected,
        "actual": actual,
        "weight": weight,
        "points_awarded": weight if passed else 0,
        "detail": detail,
    }


def extract_pattern_name_from_workflow(workflow_result: dict) -> str:
    """Read the matched KB pattern name from workflow output."""
    report = workflow_result.get("incident_report", {})
    kb_output = report.get("agent_outputs", {}).get("knowledge_base", {})
    sqlite_analysis = kb_output.get("sqlite_analysis", {})
    top_pattern = sqlite_analysis.get("top_incident_pattern") or {}
    if top_pattern.get("pattern_name"):
        return top_pattern["pattern_name"]

    kb_step = workflow_result.get("step_results", {}).get("search_knowledge_base", {})
    tool_result = kb_step.get("agent_result", {}).get("tool_result", {})
    patterns = tool_result.get("incident_patterns", [])
    if patterns:
        return patterns[0].get("pattern_name", "")
    return ""


def score_workflow_result(workflow_result: dict, expected: dict) -> dict:
    """
    Score one workflow result against expected evaluation criteria.

    Returns a structured score with per-check details and pass rate.
    """
    report = workflow_result.get("incident_report", {})
    checks = []

    actual_status = workflow_result.get("workflow_status", "unknown")
    checks.append(
        build_check_result(
            name="workflow_status",
            passed=actual_status == expected.get("workflow_status", "completed"),
            expected=expected.get("workflow_status", "completed"),
            actual=actual_status,
            weight=15,
            detail="Workflow should complete successfully.",
        )
    )

    actual_confidence = workflow_result.get("confidence", "low")
    minimum_confidence = expected.get("min_confidence", "low")
    checks.append(
        build_check_result(
            name="confidence_threshold",
            passed=confidence_meets_minimum(actual_confidence, minimum_confidence),
            expected=minimum_confidence,
            actual=actual_confidence,
            weight=15,
            detail="Workflow confidence should meet the minimum threshold.",
        )
    )

    expected_pattern = expected.get("pattern_name", "")
    actual_pattern = extract_pattern_name_from_workflow(workflow_result)
    checks.append(
        build_check_result(
            name="incident_pattern",
            passed=actual_pattern == expected_pattern,
            expected=expected_pattern,
            actual=actual_pattern,
            weight=20,
            detail="Knowledge base should match the expected incident pattern.",
        )
    )

    expected_owner = expected.get("owner_team", "")
    actual_owner = report.get("owner_team", "")
    checks.append(
        build_check_result(
            name="owner_team",
            passed=actual_owner == expected_owner,
            expected=expected_owner,
            actual=actual_owner,
            weight=10,
            detail="Owner team should match the DAG runbook mapping.",
        )
    )

    expected_task_group = expected.get("task_group", "")
    actual_task_group = report.get("task_group", "")
    checks.append(
        build_check_result(
            name="task_group",
            passed=actual_task_group == expected_task_group,
            expected=expected_task_group,
            actual=actual_task_group,
            weight=10,
            detail="Failed task should be mapped to the expected task group.",
        )
    )

    root_cause_text = report.get("probable_root_cause", "")
    root_cause_keywords = expected.get("root_cause_keywords", [])
    checks.append(
        build_check_result(
            name="root_cause_keywords",
            passed=text_contains_any_keyword(root_cause_text, root_cause_keywords),
            expected=root_cause_keywords,
            actual=root_cause_text,
            weight=15,
            detail="Probable root cause should mention expected diagnostic keywords.",
        )
    )

    recommended_steps = report.get("recommended_steps", [])
    resolution_text = " ".join(recommended_steps)
    resolution_keywords = expected.get("resolution_keywords", [])
    checks.append(
        build_check_result(
            name="resolution_keywords",
            passed=text_contains_any_keyword(resolution_text, resolution_keywords),
            expected=resolution_keywords,
            actual=recommended_steps,
            weight=10,
            detail="Recommended steps should mention expected remediation keywords.",
        )
    )

    min_steps = expected.get("min_recommended_steps", 1)
    actual_step_count = len(recommended_steps)
    checks.append(
        build_check_result(
            name="recommended_step_count",
            passed=actual_step_count >= min_steps,
            expected=min_steps,
            actual=actual_step_count,
            weight=5,
            detail="Resolution agent should produce enough actionable steps.",
        )
    )

    total_points = sum(check["weight"] for check in checks)
    earned_points = sum(check["points_awarded"] for check in checks)
    passed_checks = [check for check in checks if check["passed"]]
    failed_checks = [check for check in checks if not check["passed"]]
    pass_rate = round((earned_points / total_points) * 100, 1) if total_points else 0.0

    return {
        "phase": "step_27_evaluation",
        "score": earned_points,
        "max_score": total_points,
        "pass_rate": pass_rate,
        "passed": pass_rate >= 70.0,
        "checks_passed": len(passed_checks),
        "checks_failed": len(failed_checks),
        "checks_total": len(checks),
        "checks": checks,
        "failed_checks": failed_checks,
        "summary": (
            f"Evaluation score {earned_points}/{total_points} "
            f"({pass_rate}% pass rate)."
        ),
    }
