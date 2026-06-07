"""Shared workflow context passed between orchestrator steps."""

from src.orchestrator.workflow_steps import get_workflow_step_definitions


def create_workflow_context(
    incident: dict,
    settings: dict,
    use_llm: bool = False,
    use_rag: bool = False,
    use_api: bool = False,
    search_limit: int = 5,
) -> dict:
    """
    Create the shared context object for one workflow run.

    The context stores incident input, settings, options, and per-step results.
    """
    return {
        "phase": "step_26_monitoring",
        "incident": incident,
        "settings": settings,
        "options": {
            "use_llm": use_llm,
            "use_rag": use_rag,
            "use_api": use_api,
            "search_limit": search_limit,
        },
        "step_results": {},
        "agent_handoffs": [],
        "steps": [dict(step) for step in get_workflow_step_definitions()],
        "current_step": 1,
        "status": "initialized",
    }


def record_step_result(
    context: dict,
    step_name: str,
    result: dict,
    status: str,
) -> dict:
    """Store one step result and update step status in the workflow context."""
    context["step_results"][step_name] = result

    for step in context["steps"]:
        if step["name"] == step_name:
            step["status"] = status
            break

    return context


def get_step_result(context: dict, step_name: str) -> dict | None:
    """Return the result dictionary for one completed step."""
    return context["step_results"].get(step_name)


def mark_workflow_status(context: dict, status: str) -> dict:
    """Update the overall workflow status."""
    context["status"] = status
    return context
