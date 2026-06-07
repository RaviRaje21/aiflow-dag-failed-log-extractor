"""Defines the orchestrator workflow plan for incident resolution."""

from src.logging_setup import get_logger
from src.orchestrator.workflow_steps import get_workflow_step_definitions

logger = get_logger("orchestrator.plan")


def get_planned_workflow_steps() -> list[dict]:
    """
    Return a copy of the planned workflow steps with pending status.

    We return a copy so callers cannot accidentally change the shared template.
    """
    steps = []
    for step in get_workflow_step_definitions():
        step_copy = dict(step)
        step_copy["status"] = "pending"
        steps.append(step_copy)
    return steps


def build_workflow_plan(incident: dict) -> dict:
    """
    Build a workflow plan for one incident.

    The orchestrator uses this plan to know which steps to run and in what order.
    Step 21 executes these steps through run_incident_workflow().

    Args:
        incident: Validated incident dictionary from validate_incident_input.

    Returns:
        A workflow plan dictionary the orchestrator can pass to later agents.
    """
    steps = get_planned_workflow_steps()
    steps[0]["status"] = "completed"

    logger.info(
        "Workflow plan created. dag_id=%s task_id=%s next_step=%s",
        incident["dag_id"],
        incident["task_id"],
        2,
    )

    return {
        "dag_id": incident["dag_id"],
        "task_id": incident["task_id"],
        "steps": steps,
        "current_step": 2,
        "status": "planned",
    }


def create_orchestrator_summary(incident: dict, workflow_plan: dict) -> dict:
    """
    Create a lightweight plan-only summary (used by --plan-only mode).

    Args:
        incident: Validated incident dictionary.
        workflow_plan: Plan produced by build_workflow_plan.

    Returns:
        A summary dictionary with incident details and next actions.
    """
    pending_steps = [
        step["name"]
        for step in workflow_plan["steps"]
        if step["status"] == "pending"
    ]

    logger.debug(
        "Orchestrator summary created. pending_steps=%d",
        len(pending_steps),
    )

    return {
        "orchestrator": "incident_orchestrator",
        "phase": "step_21_agents_connected",
        "incident": incident,
        "workflow_plan": workflow_plan,
        "message": (
            "Incident received and validated. "
            "Workflow plan created. Use --run-workflow to execute all steps."
        ),
        "next_steps": pending_steps,
        "status": "planned",
    }
