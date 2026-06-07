"""Tests for orchestrator-level confidence scoring."""

from src.orchestrator.confidence_scoring import build_workflow_confidence
from src.orchestrator.confidence_scoring import calculate_workflow_confidence
from src.orchestrator.confidence_scoring import collect_confidence_signals
from src.orchestrator.confidence_scoring import confidence_label_from_percentage


def test_confidence_label_from_percentage_maps_thresholds():
    assert confidence_label_from_percentage(85.0) == "high"
    assert confidence_label_from_percentage(55.0) == "medium"
    assert confidence_label_from_percentage(25.0) == "low"


def test_calculate_workflow_confidence_sums_positive_signals():
    signals = [
        {"name": "runbook_found", "met": True, "weight": 10, "points_awarded": 10, "detail": ""},
        {"name": "dag_context_found", "met": True, "weight": 10, "points_awarded": 10, "detail": ""},
        {"name": "kb_pattern_matched", "met": False, "weight": 20, "points_awarded": 0, "detail": ""},
    ]

    result = calculate_workflow_confidence(signals)

    assert result["positive_points"] == 20
    assert result["workflow_confidence"] in {"low", "medium", "high"}


def test_build_workflow_confidence_uses_completed_workflow_context(
    settings,
    seeded_knowledge_base,
    sample_403_incident,
):
    from src.orchestrator.workflow_runner import run_incident_workflow

    workflow_result = run_incident_workflow(
        incident=sample_403_incident,
        settings=settings,
        use_rag=False,
        use_api=False,
    )

    context = {
        "incident": workflow_result["incident"],
        "options": workflow_result["options"],
        "steps": workflow_result["steps"],
        "step_results": workflow_result["step_results"],
        "agent_handoffs": workflow_result.get("agent_handoffs", []),
        "status": workflow_result["workflow_status"],
    }

    confidence = build_workflow_confidence(context)

    assert confidence["workflow_confidence"] == "high"
    assert confidence["confidence_percentage"] >= 70.0
    assert len(collect_confidence_signals(context)) >= 5
