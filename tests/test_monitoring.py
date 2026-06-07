"""Tests for workflow monitoring and timing metrics."""

from src.monitoring.metrics import begin_step_metric
from src.monitoring.metrics import build_workflow_metrics_summary
from src.monitoring.metrics import create_workflow_monitor
from src.monitoring.metrics import finalize_workflow_monitor
from src.monitoring.metrics import finish_step_metric
from src.monitoring.timing import elapsed_milliseconds
from src.monitoring.timing import start_perf_timer


def test_create_and_finalize_workflow_monitor_tracks_duration():
    monitor = create_workflow_monitor(
        {
            "dag_id": "customer_sales_pipeline",
            "task_id": "load_to_bigquery",
        }
    )

    finalize_workflow_monitor(monitor)

    assert monitor["workflow_duration_ms"] >= 0.0
    assert monitor["finished_at"] != ""


def test_step_metrics_record_status_and_duration():
    monitor = create_workflow_monitor(
        {"dag_id": "test_dag", "task_id": "test_task"}
    )

    begin_step_metric(monitor, "validate_input", 1)
    finish_step_metric(monitor, status="completed")

    assert len(monitor["step_metrics"]) == 1
    assert monitor["step_metrics"][0]["step_name"] == "validate_input"
    assert monitor["step_metrics"][0]["status"] == "completed"
    assert monitor["step_metrics"][0]["duration_ms"] >= 0.0


def test_elapsed_milliseconds_returns_non_negative_value():
    start_perf = start_perf_timer()
    duration = elapsed_milliseconds(start_perf)
    assert duration >= 0.0


def test_build_workflow_metrics_summary_includes_step_timings():
    monitor = create_workflow_monitor(
        {"dag_id": "test_dag", "task_id": "test_task"}
    )
    begin_step_metric(monitor, "lookup_runbook", 2)
    finish_step_metric(monitor, status="completed")
    finalize_workflow_monitor(monitor)

    workflow_result = {
        "workflow_status": "completed",
        "confidence": "high",
        "fallback_results": {"fallback_triggered": False},
    }
    summary = build_workflow_metrics_summary(monitor, workflow_result)

    assert summary["phase"] == "step_26_monitoring"
    assert summary["total_steps"] == 1
    assert summary["confidence"] == "high"
    assert summary["slowest_step"]["step_name"] == "lookup_runbook"
    assert "ms" in summary["summary"]


def test_workflow_result_includes_monitoring_block(
    settings,
    seeded_knowledge_base,
    sample_403_incident,
):
    from src.orchestrator.workflow_runner import run_incident_workflow

    result = run_incident_workflow(
        incident=sample_403_incident,
        settings=settings,
        use_rag=False,
    )

    monitoring = result["monitoring"]
    assert monitoring["phase"] == "step_26_monitoring"
    assert monitoring["total_steps"] == 8
    assert monitoring["workflow_duration_ms"] > 0
    assert len(monitoring["step_timings"]) == 8
    assert result["incident_report"]["monitoring"]["total_steps"] == 8
