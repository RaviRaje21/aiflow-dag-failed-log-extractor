"""Tests for the evaluation framework."""

import pytest

from src.evaluation.cases import load_evaluation_cases
from src.evaluation.runner import run_evaluation_suite
from src.evaluation.scoring import confidence_meets_minimum
from src.evaluation.scoring import score_workflow_result
from src.evaluation.scoring import text_contains_any_keyword


def test_confidence_meets_minimum_compares_levels():
    assert confidence_meets_minimum("high", "medium") is True
    assert confidence_meets_minimum("medium", "medium") is True
    assert confidence_meets_minimum("low", "medium") is False


def test_text_contains_any_keyword_matches_case_insensitive():
    assert text_contains_any_keyword(
        "Composer worker service account lacks IAM role",
        ["iam", "service account"],
    ) is True
    assert text_contains_any_keyword("No useful text", ["iam"]) is False


def test_load_evaluation_cases_reads_bundled_file():
    cases = load_evaluation_cases()
    assert len(cases) >= 2
    assert cases[0]["case_id"] == "403_iam_customer_sales"


def test_score_workflow_result_marks_complete_high_confidence_output():
    workflow_result = {
        "workflow_status": "completed",
        "confidence": "high",
        "incident_report": {
            "owner_team": "data_engineering",
            "task_group": "bigquery_load",
            "probable_root_cause": "Composer worker service account lacks IAM role.",
            "recommended_steps": [
                "Grant roles/bigquery.dataEditor on target dataset.",
                "Clear failed task and rerun.",
            ],
            "agent_outputs": {
                "knowledge_base": {
                    "sqlite_analysis": {
                        "top_incident_pattern": {
                            "pattern_name": "iam_permission_denied",
                        }
                    }
                }
            },
        },
        "step_results": {},
    }
    expected = {
        "workflow_status": "completed",
        "min_confidence": "medium",
        "pattern_name": "iam_permission_denied",
        "owner_team": "data_engineering",
        "task_group": "bigquery_load",
        "root_cause_keywords": ["iam", "service account"],
        "resolution_keywords": ["bigquery", "rerun"],
        "min_recommended_steps": 2,
    }

    evaluation = score_workflow_result(workflow_result, expected)

    assert evaluation["passed"] is True
    assert evaluation["pass_rate"] >= 70.0
    assert evaluation["checks_failed"] == 0


def test_run_evaluation_suite_executes_bundled_cases(
    settings,
    seeded_knowledge_base,
):
    result = run_evaluation_suite(
        settings=settings,
        use_rag=False,
        use_api=False,
    )

    assert result["phase"] == "step_27_evaluation"
    assert result["summary"]["total_cases"] >= 2
    assert result["summary"]["average_pass_rate"] >= 70.0
    assert result["summary"]["all_passed"] is True
