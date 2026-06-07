"""Tests for incident input validation."""

import pytest

from src.orchestrator.incident_input import validate_incident_input


def test_validate_incident_input_accepts_valid_fields():
    result = validate_incident_input(
        dag_id=" customer_sales_pipeline ",
        task_id=" load_to_bigquery ",
        error_message=" 403 Access Denied ",
    )

    assert result["dag_id"] == "customer_sales_pipeline"
    assert result["task_id"] == "load_to_bigquery"
    assert result["error_message"] == "403 Access Denied"


def test_validate_incident_input_rejects_missing_dag_id():
    with pytest.raises(ValueError, match="dag_id"):
        validate_incident_input(
            dag_id="",
            task_id="load_to_bigquery",
            error_message="403 Access Denied",
        )


def test_validate_incident_input_rejects_missing_task_id():
    with pytest.raises(ValueError, match="task_id"):
        validate_incident_input(
            dag_id="customer_sales_pipeline",
            task_id="",
            error_message="403 Access Denied",
        )


def test_validate_incident_input_rejects_missing_error_message():
    with pytest.raises(ValueError, match="error_message"):
        validate_incident_input(
            dag_id="customer_sales_pipeline",
            task_id="load_to_bigquery",
            error_message="",
        )
