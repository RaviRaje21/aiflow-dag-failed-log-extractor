"""Tests for agent-to-agent handoff helpers."""

from src.agents.shared.agent_handoff import handoff_evidence_is_complete


def test_handoff_evidence_is_complete_requires_core_fields():
    complete_handoff = {
        "evidence": {
            "dag_context": {"found": True, "dag_id": "customer_sales_pipeline"},
            "runbook": {"found": True, "dag_id": "customer_sales_pipeline"},
            "knowledge_base": {"total_matches": 2},
        }
    }
    incomplete_handoff = {
        "evidence": {
            "dag_context": {"found": True},
            "runbook": {"found": False},
            "knowledge_base": {},
        }
    }

    assert handoff_evidence_is_complete(complete_handoff) is True
    assert handoff_evidence_is_complete(incomplete_handoff) is False


def test_handoff_evidence_is_complete_rejects_empty_payload():
    assert handoff_evidence_is_complete({}) is False
    assert handoff_evidence_is_complete({"evidence": {}}) is False
