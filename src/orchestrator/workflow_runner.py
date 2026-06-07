"""Sequential workflow runner for the incident resolution orchestrator."""

from src.logging_setup import get_logger
from src.monitoring.metrics import begin_step_metric
from src.monitoring.metrics import build_workflow_metrics_summary
from src.monitoring.metrics import create_workflow_monitor
from src.monitoring.metrics import finalize_workflow_monitor
from src.monitoring.metrics import finish_step_metric
from src.monitoring.metrics import log_workflow_metrics
from src.monitoring.metrics import record_fallback_duration
from src.monitoring.timing import start_perf_timer
from src.orchestrator.step_executors import get_step_executor
from src.orchestrator.agent_communication import build_communication_summary
from src.orchestrator.fallback_logic import apply_workflow_fallbacks
from src.orchestrator.incident_report import build_incident_report
from src.orchestrator.workflow_context import create_workflow_context
from src.orchestrator.workflow_context import mark_workflow_status
from src.orchestrator.workflow_context import record_step_result
from src.orchestrator.workflow_steps import find_workflow_step
from src.orchestrator.workflow_steps import get_workflow_step_names

logger = get_logger("orchestrator.runner")


def resolve_step_status(step_result: dict) -> str:
    """Map a step result status to workflow step status."""
    result_status = step_result.get("status", "failed")

    if result_status == "completed":
        return "completed"
    if result_status == "pending_agent_connection":
        return "pending_agent_connection"
    return "failed"


def should_stop_workflow(step_definition: dict, step_status: str) -> bool:
    """Return True when a critical step failed and the workflow must stop."""
    if not step_definition.get("critical"):
        return False
    return step_status == "failed"


def run_incident_workflow(
    incident: dict,
    settings: dict,
    use_llm: bool = False,
    use_rag: bool = False,
    use_api: bool = False,
    search_limit: int = 5,
) -> dict:
    """
    Execute the full incident resolution workflow step by step.

    Step 26 runs the full workflow with monitoring, confidence, and fallback logic.

    Args:
        incident: Normalized incident dictionary.
        settings: Application settings.
        use_llm: Pass-through option for future agent execution.
        use_rag: Pass-through option for future RAG-enabled agents.
        use_api: Pass-through option for API embeddings in RAG.
        search_limit: Knowledge base search limit for future agent steps.

    Returns:
        Workflow result with per-step outputs and final incident report.
    """
    context = create_workflow_context(
        incident=incident,
        settings=settings,
        use_llm=use_llm,
        use_rag=use_rag,
        use_api=use_api,
        search_limit=search_limit,
    )

    logger.info(
        "Starting incident workflow. dag_id=%s task_id=%s steps=%d",
        incident["dag_id"],
        incident["task_id"],
        len(get_workflow_step_names()),
    )

    monitor = create_workflow_monitor(incident)
    context["monitor"] = monitor

    mark_workflow_status(context, "running")
    stopped_early = False
    stop_reason = ""

    for step_name in get_workflow_step_names():
        step_definition = find_workflow_step(step_name)
        executor = get_step_executor(step_name)

        if executor is None or step_definition is None:
            logger.error("No executor found for workflow step: %s", step_name)
            begin_step_metric(
                monitor=monitor,
                step_name=step_name,
                step_number=step_definition["step"] if step_definition else 0,
            )
            finish_step_metric(
                monitor=monitor,
                status="failed",
                error="No executor registered for this step.",
            )
            record_step_result(
                context=context,
                step_name=step_name,
                result={
                    "step": step_name,
                    "status": "failed",
                    "error": "No executor registered for this step.",
                },
                status="failed",
            )
            stopped_early = True
            stop_reason = f"Missing executor for step '{step_name}'."
            break

        context["current_step"] = step_definition["step"]
        begin_step_metric(
            monitor=monitor,
            step_name=step_name,
            step_number=step_definition["step"],
        )
        logger.info(
            "Running workflow step %d: %s",
            step_definition["step"],
            step_name,
        )

        step_error = ""
        try:
            step_result = executor(context)
        except Exception as error:
            logger.exception("Workflow step failed with exception. step=%s", step_name)
            step_error = str(error)
            step_result = {
                "step": step_name,
                "status": "failed",
                "error": step_error,
            }

        step_status = resolve_step_status(step_result)
        finish_step_metric(
            monitor=monitor,
            status=step_status,
            error=step_error or step_result.get("error", ""),
        )
        record_step_result(
            context=context,
            step_name=step_name,
            result=step_result,
            status=step_status,
        )

        logger.info(
            "Workflow step finished. step=%s status=%s",
            step_name,
            step_status,
        )

        if should_stop_workflow(step_definition, step_status):
            stopped_early = True
            stop_reason = f"Critical step '{step_name}' failed."
            mark_workflow_status(context, "failed")
            break

    if not stopped_early:
        mark_workflow_status(context, "completed")

    fallback_start = start_perf_timer()
    fallback_summary = apply_workflow_fallbacks(context)
    record_fallback_duration(monitor, fallback_start)

    finalize_workflow_monitor(monitor)

    incident_report = build_incident_report(context)
    incident_report["workflow_status"] = context["status"]
    incident_report["completed_steps"] = [
        step["name"]
        for step in context["steps"]
        if step.get("status") == "completed"
    ]
    incident_report["fallback_results"] = fallback_summary

    if context.get("step_results", {}).get("produce_output"):
        context["step_results"]["produce_output"]["incident_report"] = incident_report

    result = {
        "orchestrator": "incident_orchestrator",
        "phase": "step_26_monitoring",
        "workflow_status": context["status"],
        "stopped_early": stopped_early,
        "stop_reason": stop_reason,
        "current_step": context["current_step"],
        "incident": context["incident"],
        "options": context["options"],
        "steps": context["steps"],
        "step_results": context["step_results"],
        "agent_handoffs": context.get("agent_handoffs", []),
        "communication_summary": build_communication_summary(context),
        "workflow_confidence": incident_report.get("workflow_confidence", {}),
        "confidence": incident_report.get("confidence", "low"),
        "fallback_results": fallback_summary,
        "incident_report": incident_report,
        "message": incident_report.get("message", "Workflow finished."),
        "status": context["status"],
    }

    metrics_summary = build_workflow_metrics_summary(monitor, result)
    log_workflow_metrics(metrics_summary)
    result["monitoring"] = metrics_summary
    incident_report["monitoring"] = metrics_summary
    result["incident_report"] = incident_report

    if incident.get("incident_id"):
        result["incident_id"] = incident["incident_id"]
    if incident.get("source"):
        result["ingestion"] = {
            "source": incident.get("source"),
            "ingested_at": incident.get("ingested_at"),
            "metadata": incident.get("metadata", {}),
        }

    logger.info(
        "Incident workflow completed. status=%s stopped_early=%s",
        context["status"],
        stopped_early,
    )

    return result
