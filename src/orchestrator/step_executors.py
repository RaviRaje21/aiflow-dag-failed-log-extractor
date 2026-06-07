"""Step executor functions for the incident resolution workflow."""

from src.agents.dag_context_agent.runner import run_dag_context_agent
from src.agents.knowledge_base_agent.runner import run_knowledge_base_agent
from src.agents.resolution_agent.runner import run_resolution_agent
from src.agents.root_cause_agent.runner import run_root_cause_agent
from src.dag_context import retrieve_dag_context
from src.logging_setup import get_logger
from src.orchestrator.agent_communication import prepare_resolution_handoff
from src.orchestrator.agent_communication import prepare_root_cause_handoff
from src.orchestrator.incident_input import validate_incident_input
from src.orchestrator.incident_report import build_incident_report
from src.runbooks import lookup_runbook_by_dag_id

logger = get_logger("orchestrator.executors")


def get_workflow_options(context: dict) -> dict:
    """Return workflow options with safe defaults."""
    options = context.get("options", {})
    return {
        "use_llm": options.get("use_llm", False),
        "use_rag": options.get("use_rag", False),
        "use_api": options.get("use_api", False),
        "search_limit": options.get("search_limit", 5),
    }


def build_agent_step_result(
    step_name: str,
    agent_name: str,
    agent_result: dict,
) -> dict:
    """Wrap a specialist agent result as a completed workflow step output."""
    return {
        "step": step_name,
        "status": agent_result.get("status", "completed"),
        "agent": agent_name,
        "mode": agent_result.get("mode", "dry_run"),
        "agent_result": agent_result,
    }


def execute_validate_input_step(context: dict) -> dict:
    """Step 1: validate and normalize incident fields."""
    incident = context["incident"]
    validated = validate_incident_input(
        dag_id=incident["dag_id"],
        task_id=incident["task_id"],
        error_message=incident["error_message"],
    )
    context["incident"].update(validated)

    return {
        "step": "validate_input",
        "status": "completed",
        "incident": validated,
    }


def execute_lookup_runbook_step(context: dict) -> dict:
    """Step 2: find the runbook mapped to the failed DAG."""
    settings = context["settings"]
    dag_id = context["incident"]["dag_id"]

    runbook_result = lookup_runbook_by_dag_id(
        settings=settings,
        dag_id=dag_id,
        include_full_content=False,
    )

    if not runbook_result.get("found"):
        logger.warning("Runbook lookup failed. dag_id=%s", dag_id)
        return {
            "step": "lookup_runbook",
            "status": "failed",
            "dag_id": dag_id,
            "error": runbook_result.get("message", "Runbook not found."),
            "runbook_result": runbook_result,
        }

    return {
        "step": "lookup_runbook",
        "status": "completed",
        "dag_id": dag_id,
        "runbook_result": runbook_result,
    }


def execute_retrieve_dag_context_step(context: dict) -> dict:
    """Step 3: load DAG source context for the failed task."""
    settings = context["settings"]
    incident = context["incident"]

    dag_context_result = retrieve_dag_context(
        settings=settings,
        dag_id=incident["dag_id"],
        task_id=incident["task_id"],
        include_full_source=False,
    )

    if not dag_context_result.get("found"):
        logger.warning(
            "DAG context retrieval failed. dag_id=%s",
            incident["dag_id"],
        )
        return {
            "step": "retrieve_dag_context",
            "status": "failed",
            "dag_id": incident["dag_id"],
            "task_id": incident["task_id"],
            "error": dag_context_result.get("message", "DAG source not found."),
            "dag_context_result": dag_context_result,
        }

    return {
        "step": "retrieve_dag_context",
        "status": "completed",
        "dag_id": incident["dag_id"],
        "task_id": incident["task_id"],
        "dag_context_result": dag_context_result,
    }


def execute_analyze_dag_context_step(context: dict) -> dict:
    """Step 4: run the DAG Context Agent."""
    incident = context["incident"]
    settings = context["settings"]
    options = get_workflow_options(context)

    agent_result = run_dag_context_agent(
        dag_id=incident["dag_id"],
        task_id=incident["task_id"],
        settings=settings,
        use_llm=options["use_llm"],
    )

    return build_agent_step_result(
        step_name="analyze_dag_context",
        agent_name="dag_context_agent",
        agent_result=agent_result,
    )


def execute_search_knowledge_base_step(context: dict) -> dict:
    """Step 5: run the Knowledge Base Agent."""
    incident = context["incident"]
    settings = context["settings"]
    options = get_workflow_options(context)

    agent_result = run_knowledge_base_agent(
        error_message=incident["error_message"],
        dag_id=incident["dag_id"],
        task_id=incident["task_id"],
        settings=settings,
        use_llm=options["use_llm"],
        search_limit=options["search_limit"],
        use_rag=options["use_rag"],
        use_api=options["use_api"],
    )

    return build_agent_step_result(
        step_name="search_knowledge_base",
        agent_name="knowledge_base_agent",
        agent_result=agent_result,
    )


def execute_root_cause_analysis_step(context: dict) -> dict:
    """Step 6: run the Root Cause Analysis Agent with upstream handoff."""
    incident = context["incident"]
    settings = context["settings"]
    options = get_workflow_options(context)
    agent_handoff = prepare_root_cause_handoff(context)

    agent_result = run_root_cause_agent(
        dag_id=incident["dag_id"],
        task_id=incident["task_id"],
        error_message=incident["error_message"],
        settings=settings,
        use_llm=options["use_llm"],
        search_limit=options["search_limit"],
        use_rag=options["use_rag"],
        use_api=options["use_api"],
        agent_handoff=agent_handoff,
    )

    step_result = build_agent_step_result(
        step_name="root_cause_analysis",
        agent_name="root_cause_agent",
        agent_result=agent_result,
    )
    step_result["agent_handoff"] = agent_handoff
    return step_result


def execute_generate_resolution_step(context: dict) -> dict:
    """Step 7: run the Resolution Agent with Root Cause Agent handoff."""
    incident = context["incident"]
    settings = context["settings"]
    options = get_workflow_options(context)
    agent_handoff = prepare_resolution_handoff(context)

    agent_result = run_resolution_agent(
        dag_id=incident["dag_id"],
        task_id=incident["task_id"],
        error_message=incident["error_message"],
        settings=settings,
        use_llm=options["use_llm"],
        search_limit=options["search_limit"],
        use_rag=options["use_rag"],
        use_api=options["use_api"],
        agent_handoff=agent_handoff,
    )

    step_result = build_agent_step_result(
        step_name="generate_resolution",
        agent_name="resolution_agent",
        agent_result=agent_result,
    )
    step_result["agent_handoff"] = agent_handoff
    return step_result


def execute_produce_output_step(context: dict) -> dict:
    """Step 8: build the support-team-ready incident report."""
    report = build_incident_report(context)

    return {
        "step": "produce_output",
        "status": "completed",
        "incident_report": report,
    }


STEP_EXECUTOR_MAP = {
    "validate_input": execute_validate_input_step,
    "lookup_runbook": execute_lookup_runbook_step,
    "retrieve_dag_context": execute_retrieve_dag_context_step,
    "analyze_dag_context": execute_analyze_dag_context_step,
    "search_knowledge_base": execute_search_knowledge_base_step,
    "root_cause_analysis": execute_root_cause_analysis_step,
    "generate_resolution": execute_generate_resolution_step,
    "produce_output": execute_produce_output_step,
}


def get_step_executor(step_name: str):
    """Return the executor function for a workflow step name."""
    return STEP_EXECUTOR_MAP.get(step_name)
