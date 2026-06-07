"""
Customer Sales Pipeline DAG

Business purpose:
    Load daily customer sales transactions, validate quality, transform records,
    and publish curated sales tables to BigQuery.

Learning notes:
    - This file is sample DAG source code for the incident agent learning project.
    - It is not deployed to Composer in this repository.
    - Task groups mirror the operational runbook structure.
"""

from datetime import datetime

from airflow import DAG
from airflow.providers.standard.operators.empty import EmptyOperator
from airflow.providers.standard.operators.python import PythonOperator
from airflow.utils.task_group import TaskGroup


# -----------------------------------------------------------------------------
# Python callable functions used by tasks
# Each function simulates one step in the production pipeline.
# -----------------------------------------------------------------------------


def check_upstream_file():
    """Verify the expected sales CSV exists in the raw GCS bucket."""
    print("Checking upstream file in gs://raw-sales-data/daily/")


def ingest_sales_csv():
    """Load the raw CSV file into a staging table."""
    print("Ingesting sales CSV into staging.sales_raw")


def archive_raw_file():
    """Move processed raw file to archive prefix for auditability."""
    print("Archiving raw file to gs://raw-sales-data/archive/")


def validate_schema():
    """Validate required columns and data types in staging data."""
    print("Validating schema for staging.sales_raw")


def validate_null_rates():
    """Ensure null percentage is below configured threshold."""
    print("Validating null rates for customer_id and order_id")


def validate_duplicate_keys():
    """Check duplicate business keys before transformation."""
    print("Validating duplicate order_id values")


def transform_sales_records():
    """Apply business rules, currency normalization, and deduplication."""
    print("Transforming sales records")


def enrich_customer_attributes():
    """Join customer attributes needed for downstream reporting."""
    print("Enriching customer attributes")


def prepare_bigquery_load():
    """Build final curated dataframe/table structure for BigQuery load."""
    print("Preparing curated sales table structure")


def load_to_bigquery():
    """
    Load curated records into BigQuery table curated.sales_daily.

    Common failure:
        403 Access Denied when worker service account lacks dataset IAM role.
    """
    # Simulated failure path for learning and testing.
    raise PermissionError(
        "403 Access Denied: User does not have bigquery.tables.create permission"
    )


def run_data_quality_checks():
    """Execute post-load checks such as row count and metric thresholds."""
    print("Running post-load data quality checks")


def publish_lineage_metadata():
    """Publish lineage metadata for governance and audit dashboards."""
    print("Publishing lineage metadata")


def notify_success():
    """Send Slack notification when the DAG completes successfully."""
    print("Sending success notification to #data-ops-alerts")


def notify_on_failure(context):
    """Failure callback to open an ITSM ticket and alert on-call."""
    task_instance = context.get("task_instance")
    print(
        "Failure callback triggered for task: "
        f"{task_instance.task_id if task_instance else 'unknown'}"
    )


# -----------------------------------------------------------------------------
# DAG definition
# -----------------------------------------------------------------------------

default_args = {
    "owner": "data-engineering",
    "depends_on_past": False,
    "retries": 1,
    "on_failure_callback": notify_on_failure,
}


with DAG(
    dag_id="customer_sales_pipeline",
    default_args=default_args,
    description="Daily customer sales ingestion and BigQuery publishing pipeline",
    schedule="30 6 * * *",
    start_date=datetime(2024, 1, 1),
    catchup=False,
    tags=["sales", "bigquery", "p1"],
) as dag:
    start_pipeline = EmptyOperator(task_id="start_pipeline")

    # Task Group 1: ingestion
    with TaskGroup(group_id="ingestion") as ingestion_group:
        check_upstream_file_task = PythonOperator(
            task_id="check_upstream_file",
            python_callable=check_upstream_file,
        )
        ingest_sales_csv_task = PythonOperator(
            task_id="ingest_sales_csv",
            python_callable=ingest_sales_csv,
        )
        archive_raw_file_task = PythonOperator(
            task_id="archive_raw_file",
            python_callable=archive_raw_file,
        )
        check_upstream_file_task >> ingest_sales_csv_task >> archive_raw_file_task

    # Task Group 2: validation
    with TaskGroup(group_id="validation") as validation_group:
        validate_schema_task = PythonOperator(
            task_id="validate_schema",
            python_callable=validate_schema,
        )
        validate_null_rates_task = PythonOperator(
            task_id="validate_null_rates",
            python_callable=validate_null_rates,
        )
        validate_duplicate_keys_task = PythonOperator(
            task_id="validate_duplicate_keys",
            python_callable=validate_duplicate_keys,
        )
        validate_schema_task >> validate_null_rates_task >> validate_duplicate_keys_task

    # Task Group 3: transformation
    with TaskGroup(group_id="transformation") as transformation_group:
        transform_sales_records_task = PythonOperator(
            task_id="transform_sales_records",
            python_callable=transform_sales_records,
        )
        enrich_customer_attributes_task = PythonOperator(
            task_id="enrich_customer_attributes",
            python_callable=enrich_customer_attributes,
        )
        transform_sales_records_task >> enrich_customer_attributes_task

    # Task Group 4: BigQuery publishing
    with TaskGroup(group_id="bigquery_load") as bigquery_group:
        prepare_bigquery_load_task = PythonOperator(
            task_id="prepare_bigquery_load",
            python_callable=prepare_bigquery_load,
        )
        load_to_bigquery_task = PythonOperator(
            task_id="load_to_bigquery",
            python_callable=load_to_bigquery,
        )
        run_data_quality_checks_task = PythonOperator(
            task_id="run_data_quality_checks",
            python_callable=run_data_quality_checks,
        )
        publish_lineage_metadata_task = PythonOperator(
            task_id="publish_lineage_metadata",
            python_callable=publish_lineage_metadata,
        )
        (
            prepare_bigquery_load_task
            >> load_to_bigquery_task
            >> run_data_quality_checks_task
            >> publish_lineage_metadata_task
        )

    # Task Group 5: notifications
    with TaskGroup(group_id="notifications") as notification_group:
        notify_success_task = PythonOperator(
            task_id="notify_success",
            python_callable=notify_success,
        )

    end_pipeline = EmptyOperator(task_id="end_pipeline")

    # Cross-group dependencies
    start_pipeline >> ingestion_group
    ingestion_group >> validation_group
    validation_group >> transformation_group
    transformation_group >> bigquery_group
    bigquery_group >> notification_group
    notification_group >> end_pipeline
