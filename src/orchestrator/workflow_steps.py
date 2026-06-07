"""Workflow step definitions for the incident resolution pipeline."""

WORKFLOW_STEP_DEFINITIONS = [
    {
        "step": 1,
        "name": "validate_input",
        "description": "Confirm dag_id, task_id, and error_message are present.",
        "executor_type": "validation",
        "agent": None,
        "critical": True,
    },
    {
        "step": 2,
        "name": "lookup_runbook",
        "description": "Find the runbook mapped to this DAG.",
        "executor_type": "tool",
        "agent": None,
        "critical": False,
    },
    {
        "step": 3,
        "name": "retrieve_dag_context",
        "description": "Load DAG source code and task definitions.",
        "executor_type": "tool",
        "agent": None,
        "critical": False,
    },
    {
        "step": 4,
        "name": "analyze_dag_context",
        "description": "Understand what the DAG and failed task are doing.",
        "executor_type": "agent",
        "agent": "dag_context_agent",
        "critical": False,
    },
    {
        "step": 5,
        "name": "search_knowledge_base",
        "description": "Search knowledge base for similar incidents.",
        "executor_type": "agent",
        "agent": "knowledge_base_agent",
        "critical": False,
    },
    {
        "step": 6,
        "name": "root_cause_analysis",
        "description": "Generate the most likely root cause.",
        "executor_type": "agent",
        "agent": "root_cause_agent",
        "critical": False,
    },
    {
        "step": 7,
        "name": "generate_resolution",
        "description": "Recommend concrete fix steps for the support team.",
        "executor_type": "agent",
        "agent": "resolution_agent",
        "critical": False,
    },
    {
        "step": 8,
        "name": "produce_output",
        "description": "Format a support-team-ready incident report.",
        "executor_type": "output",
        "agent": None,
        "critical": True,
    },
]


def get_workflow_step_definitions() -> list[dict]:
    """Return a copy of workflow step definitions."""
    return [dict(step) for step in WORKFLOW_STEP_DEFINITIONS]


def get_workflow_step_names() -> list[str]:
    """Return ordered step names for the workflow runner."""
    return [step["name"] for step in WORKFLOW_STEP_DEFINITIONS]


def find_workflow_step(step_name: str) -> dict | None:
    """Find one workflow step definition by name."""
    for step in WORKFLOW_STEP_DEFINITIONS:
        if step["name"] == step_name:
            return dict(step)
    return None
