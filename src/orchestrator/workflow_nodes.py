"""
ADK workflow nodes for the incident orchestrator.

Each node is a thin wrapper around a plain Python function.
This keeps business logic testable without running the full ADK runtime.
"""

from google.adk.agents.context import Context
from google.adk.workflow import node
from pydantic import BaseModel
from pydantic import Field

from src.orchestrator.incident_input import validate_incident_input
from src.orchestrator.workflow_plan import build_workflow_plan
from src.orchestrator.workflow_plan import create_orchestrator_summary


class IncidentWorkflowState(BaseModel):
    """
    Shared state passed between workflow nodes.

    ADK requires a Pydantic model here so it can validate state updates.
    This is a framework requirement, not a custom application class.
    """

    dag_id: str = ""
    task_id: str = ""
    error_message: str = ""
    validation_status: str = ""
    workflow_plan: dict = Field(default_factory=dict)
    orchestrator_summary: dict = Field(default_factory=dict)
    status: str = "received"


@node
def receive_incident_node(
    ctx: Context,
    dag_id: str,
    task_id: str,
    error_message: str,
) -> dict:
    """
    First workflow node: record the incoming incident in shared state.

    In later steps, this node can parse ITSM webhook payloads or Pub/Sub messages.
    """
    ctx.state["dag_id"] = dag_id
    ctx.state["task_id"] = task_id
    ctx.state["error_message"] = error_message
    ctx.state["status"] = "received"

    return {
        "status": "received",
        "dag_id": dag_id,
        "task_id": task_id,
    }


@node
def validate_incident_node(
    ctx: Context,
    dag_id: str,
    task_id: str,
    error_message: str,
) -> dict:
    """
    Second workflow node: validate the incident fields.
    """
    incident = validate_incident_input(dag_id, task_id, error_message)

    ctx.state["dag_id"] = incident["dag_id"]
    ctx.state["task_id"] = incident["task_id"]
    ctx.state["error_message"] = incident["error_message"]
    ctx.state["validation_status"] = "valid"
    ctx.state["status"] = "validated"

    return {
        "validation_status": "valid",
        "incident": incident,
    }


@node
def build_plan_node(
    ctx: Context,
    dag_id: str,
    task_id: str,
    error_message: str,
) -> dict:
    """
    Third workflow node: build the multi-step workflow plan.
    """
    incident = {
        "dag_id": dag_id,
        "task_id": task_id,
        "error_message": error_message,
    }
    workflow_plan = build_workflow_plan(incident)

    ctx.state["workflow_plan"] = workflow_plan
    ctx.state["status"] = "planned"

    return {
        "status": "planned",
        "workflow_plan": workflow_plan,
    }


@node
def summarize_node(
    ctx: Context,
    dag_id: str,
    task_id: str,
    error_message: str,
    workflow_plan: dict,
) -> dict:
    """
    Final workflow node: create the orchestrator summary for the support team.
    """
    incident = {
        "dag_id": dag_id,
        "task_id": task_id,
        "error_message": error_message,
    }
    summary = create_orchestrator_summary(incident, workflow_plan)

    ctx.state["orchestrator_summary"] = summary
    ctx.state["status"] = "ready_for_step_2"

    return summary
