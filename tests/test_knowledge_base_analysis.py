"""Tests for knowledge base query building."""

from src.agents.knowledge_base_agent.analysis import build_knowledge_search_query


def test_build_knowledge_search_query_uses_error_signature():
    query = build_knowledge_search_query(
        error_message="403 Access Denied: User does not have permission",
        dag_id="customer_sales_pipeline",
        task_id="load_to_bigquery",
    )

    assert query == "403 Access Denied"


def test_build_knowledge_search_query_falls_back_to_task_context():
    query = build_knowledge_search_query(
        error_message="Unknown custom failure in worker pod",
        dag_id="customer_sales_pipeline",
        task_id="load_to_bigquery",
    )

    assert "load_to_bigquery" in query
    assert "Unknown custom failure" in query
