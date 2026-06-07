"""Tests for orchestrator fallback logic."""

from src.orchestrator.fallback_logic import determine_fallback_strategies
from src.orchestrator.fallback_logic import evaluate_fallback_triggers
from src.orchestrator.fallback_logic import should_run_fallbacks


def test_evaluate_fallback_triggers_detects_missing_kb_pattern():
    context = {
        "options": {"use_rag": False},
        "steps": [],
        "step_results": {
            "search_knowledge_base": {
                "agent_result": {
                    "analysis": {"sqlite_analysis": {}},
                }
            }
        },
    }
    workflow_confidence = {
        "workflow_confidence": "high",
        "confidence_percentage": 90.0,
    }

    triggers = evaluate_fallback_triggers(context, workflow_confidence)
    trigger_names = {trigger["trigger"] for trigger in triggers}

    assert "kb_pattern_missing" in trigger_names
    assert "rag_not_used" in trigger_names


def test_determine_fallback_strategies_includes_escalation_for_low_confidence():
    triggers = [
        {"trigger": "low_workflow_confidence", "detail": "low confidence"},
        {"trigger": "kb_pattern_missing", "detail": "no pattern"},
    ]

    strategies = determine_fallback_strategies(triggers, context={})

    assert "broader_kb_search" in strategies
    assert "manual_escalation" in strategies


def test_should_run_fallbacks_returns_false_without_triggers():
    assert should_run_fallbacks([]) is False
