"""Tests for incident ingestion and field alias normalization."""

from src.ingestion.normalize import extract_required_fields


def test_extract_required_fields_maps_itsm_aliases(sample_incident_payload):
    result = extract_required_fields(sample_incident_payload)

    assert result["dag_id"] == "customer_sales_pipeline"
    assert result["task_id"] == "load_to_bigquery"
    assert "403 Access Denied" in result["error_message"]
