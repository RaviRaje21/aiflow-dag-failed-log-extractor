"""End-to-end workflow integration tests (dry-run, no LLM/API)."""

from src.orchestrator.workflow_runner import run_incident_workflow


def test_full_workflow_resolves_403_iam_incident(
    settings,
    seeded_knowledge_base,
    sample_403_incident,
):
    result = run_incident_workflow(
        incident=sample_403_incident,
        settings=settings,
        use_rag=False,
        use_api=False,
        search_limit=5,
    )

    assert result["workflow_status"] == "completed"
    assert result["stopped_early"] is False
    assert result["confidence"] == "high"

    report = result["incident_report"]
    assert report["dag_id"] == "customer_sales_pipeline"
    assert report["task_id"] == "load_to_bigquery"
    assert "IAM" in report["probable_root_cause"] or "permission" in report["probable_root_cause"].lower()
    assert len(report["recommended_steps"]) > 0
    assert report["owner_team"] == "data_engineering"

    root_cause_step = result["step_results"]["root_cause_analysis"]
    assert root_cause_step["agent_result"]["evidence_source"] == "agent_handoff"
    assert root_cause_step["agent_result"]["communication"]["reused_upstream_outputs"] is True

    resolution_step = result["step_results"]["generate_resolution"]
    assert resolution_step["agent_result"]["context_source"] == "agent_handoff"

    assert "validate_input" in report["completed_steps"]
    assert "generate_resolution" in report["completed_steps"]
    assert result["monitoring"]["total_steps"] == 8
    assert result["monitoring"]["workflow_duration_ms"] > 0


def test_workflow_fallback_runs_when_rag_not_used(
    settings,
    seeded_knowledge_base,
    sample_403_incident,
):
    result = run_incident_workflow(
        incident=sample_403_incident,
        settings=settings,
        use_rag=False,
        use_api=False,
    )

    fallback = result["fallback_results"]
    assert fallback["fallback_triggered"] is True
    assert fallback["actions_attempted"] >= 1

    strategies = {action["strategy"] for action in fallback["actions"]}
    assert "rag_supplemental" in strategies
