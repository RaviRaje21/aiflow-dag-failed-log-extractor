"""
ADK entry point for the incident orchestrator.

The ADK CLI looks for a variable named root_agent in this file.
You can inspect this agent later with:
    adk web agents
"""

from google.adk import Workflow

from src.orchestrator.workflow_nodes import build_plan_node
from src.orchestrator.workflow_nodes import IncidentWorkflowState
from src.orchestrator.workflow_nodes import receive_incident_node
from src.orchestrator.workflow_nodes import summarize_node
from src.orchestrator.workflow_nodes import validate_incident_node

# The orchestrator is a Workflow: a deterministic graph of steps.
# Step 1 uses only function nodes (plain Python). LLM agents come in Phase 2.
root_agent = Workflow(
    name="incident_orchestrator",
    description=(
        "Coordinates the Airflow incident resolution pipeline. "
        "Receives a failed DAG incident, validates it, executes workflow steps, "
        "and produces a support-team-ready incident report."
    ),
    state_schema=IncidentWorkflowState,
    edges=[
        (
            "START",
            receive_incident_node,
            validate_incident_node,
            build_plan_node,
            summarize_node,
        ),
    ],
)
