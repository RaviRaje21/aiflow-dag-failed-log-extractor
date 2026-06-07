"""Workflow-level agent-to-agent communication helpers."""

from src.agents.shared.agent_handoff import build_handoff_for_resolution
from src.agents.shared.agent_handoff import build_handoff_for_root_cause
from src.agents.shared.agent_handoff import build_handoff_record
from src.logging_setup import get_logger

logger = get_logger("orchestrator.communication")


def initialize_agent_handoffs(context: dict) -> dict:
    """Ensure the workflow context has a communication log list."""
    if "agent_handoffs" not in context:
        context["agent_handoffs"] = []
    return context


def record_agent_handoff(context: dict, handoff_record: dict) -> dict:
    """Append one agent communication record to the workflow context."""
    initialize_agent_handoffs(context)
    context["agent_handoffs"].append(handoff_record)
    logger.info(
        "Agent handoff recorded. from=%s to=%s step=%s",
        handoff_record.get("from_agent"),
        handoff_record.get("to_agent"),
        handoff_record.get("from_step"),
    )
    return context


def prepare_root_cause_handoff(context: dict) -> dict:
    """Build and log the handoff payload for the Root Cause Agent."""
    handoff = build_handoff_for_root_cause(context)
    record_agent_handoff(
        context=context,
        handoff_record=build_handoff_record(
            from_agent="knowledge_base_agent",
            to_agent="root_cause_agent",
            from_step="search_knowledge_base",
            payload_keys=["evidence", "prior_analyses"],
            reused_sources=True,
        ),
    )
    context["pending_handoff"] = handoff
    return handoff


def prepare_resolution_handoff(context: dict) -> dict:
    """Build and log the handoff payload for the Resolution Agent."""
    handoff = build_handoff_for_resolution(context)
    record_agent_handoff(
        context=context,
        handoff_record=build_handoff_record(
            from_agent="root_cause_agent",
            to_agent="resolution_agent",
            from_step="root_cause_analysis",
            payload_keys=["evidence", "root_cause_analysis"],
            reused_sources=True,
        ),
    )
    context["pending_handoff"] = handoff
    return handoff


def build_communication_summary(context: dict) -> dict:
    """Summarize all agent-to-agent handoffs for the final report."""
    handoffs = context.get("agent_handoffs", [])
    return {
        "handoff_count": len(handoffs),
        "handoffs": handoffs,
        "communication_mode": "structured_handoff",
        "description": (
            "Downstream agents reuse upstream workflow outputs instead of "
            "re-fetching DAG context, runbooks, knowledge base, and RAG results."
        ),
    }
