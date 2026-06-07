"""Workflow metrics collection and reporting."""

from src.logging_setup import get_logger
from src.monitoring.timing import elapsed_milliseconds
from src.monitoring.timing import start_perf_timer
from src.monitoring.timing import utc_timestamp

logger = get_logger("monitoring.metrics")


def create_workflow_monitor(incident: dict) -> dict:
    """
    Create a monitor object for one workflow run.

    The monitor stores per-step timings and overall workflow duration.
    """
    return {
        "dag_id": incident.get("dag_id", ""),
        "task_id": incident.get("task_id", ""),
        "incident_id": incident.get("incident_id", ""),
        "started_at": utc_timestamp(),
        "finished_at": "",
        "workflow_duration_ms": 0.0,
        "fallback_duration_ms": 0.0,
        "step_metrics": [],
        "active_step": None,
        "workflow_start_perf": start_perf_timer(),
    }


def begin_step_metric(monitor: dict, step_name: str, step_number: int) -> dict:
    """Record the start of one workflow step."""
    monitor["active_step"] = {
        "step_name": step_name,
        "step_number": step_number,
        "started_at": utc_timestamp(),
        "start_perf": start_perf_timer(),
    }
    return monitor


def finish_step_metric(
    monitor: dict,
    status: str,
    error: str = "",
) -> dict:
    """Record the completion of the active workflow step."""
    active_step = monitor.get("active_step")
    if not active_step:
        return monitor

    duration_ms = elapsed_milliseconds(active_step["start_perf"])
    monitor["step_metrics"].append(
        {
            "step_name": active_step["step_name"],
            "step_number": active_step["step_number"],
            "status": status,
            "duration_ms": duration_ms,
            "started_at": active_step["started_at"],
            "finished_at": utc_timestamp(),
            "error": error,
        }
    )
    monitor["active_step"] = None
    return monitor


def finalize_workflow_monitor(monitor: dict) -> dict:
    """Finalize overall workflow timing on the monitor object."""
    monitor["finished_at"] = utc_timestamp()
    monitor["workflow_duration_ms"] = elapsed_milliseconds(
        monitor["workflow_start_perf"]
    )
    return monitor


def record_fallback_duration(monitor: dict, start_perf: float) -> dict:
    """Record how long the fallback phase took."""
    monitor["fallback_duration_ms"] = elapsed_milliseconds(start_perf)
    return monitor


def find_slowest_step(step_metrics: list) -> dict | None:
    """Return the slowest workflow step metric, if any exist."""
    if not step_metrics:
        return None
    return max(step_metrics, key=lambda metric: metric["duration_ms"])


def build_workflow_metrics_summary(
    monitor: dict,
    workflow_result: dict,
) -> dict:
    """
    Build a structured monitoring summary for one workflow run.

    This summary is included in workflow output and incident reports.
    """
    step_metrics = monitor.get("step_metrics", [])
    completed_steps = [
        metric for metric in step_metrics if metric["status"] == "completed"
    ]
    failed_steps = [
        metric for metric in step_metrics if metric["status"] == "failed"
    ]
    slowest_step = find_slowest_step(step_metrics)

    fallback_results = workflow_result.get("fallback_results", {})
    confidence = workflow_result.get("confidence", "low")

    summary_text = (
        f"Workflow completed in {monitor['workflow_duration_ms']}ms "
        f"across {len(step_metrics)} steps "
        f"({len(completed_steps)} completed, {len(failed_steps)} failed). "
        f"Confidence: {confidence}."
    )
    if slowest_step:
        summary_text += (
            f" Slowest step: {slowest_step['step_name']} "
            f"({slowest_step['duration_ms']}ms)."
        )

    return {
        "phase": "step_26_monitoring",
        "dag_id": monitor.get("dag_id", ""),
        "task_id": monitor.get("task_id", ""),
        "incident_id": monitor.get("incident_id", ""),
        "started_at": monitor.get("started_at", ""),
        "finished_at": monitor.get("finished_at", ""),
        "workflow_duration_ms": monitor.get("workflow_duration_ms", 0.0),
        "fallback_duration_ms": monitor.get("fallback_duration_ms", 0.0),
        "total_steps": len(step_metrics),
        "completed_step_count": len(completed_steps),
        "failed_step_count": len(failed_steps),
        "workflow_status": workflow_result.get("workflow_status", "unknown"),
        "confidence": confidence,
        "fallback_triggered": fallback_results.get("fallback_triggered", False),
        "slowest_step": slowest_step,
        "step_timings": step_metrics,
        "summary": summary_text,
    }


def log_workflow_metrics(metrics_summary: dict) -> None:
    """Write workflow metrics to the application log."""
    logger.info(
        "Workflow metrics recorded. duration_ms=%.2f steps=%d confidence=%s status=%s",
        metrics_summary.get("workflow_duration_ms", 0.0),
        metrics_summary.get("total_steps", 0),
        metrics_summary.get("confidence", "unknown"),
        metrics_summary.get("workflow_status", "unknown"),
    )

    for step_metric in metrics_summary.get("step_timings", []):
        logger.info(
            "Step metric. step=%s duration_ms=%.2f status=%s",
            step_metric.get("step_name"),
            step_metric.get("duration_ms", 0.0),
            step_metric.get("status"),
        )

    slowest_step = metrics_summary.get("slowest_step")
    if slowest_step:
        logger.info(
            "Slowest step. step=%s duration_ms=%.2f",
            slowest_step.get("step_name"),
            slowest_step.get("duration_ms", 0.0),
        )
