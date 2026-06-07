"""Sample finance reconciliation DAG source for learning and testing."""

from datetime import datetime

from airflow import DAG
from airflow.providers.standard.operators.python import PythonOperator


def extract_ledger_data():
    print("Extracting finance ledger data")


def extract_sales_totals():
    print("Extracting sales totals from curated tables")


def compare_totals():
    print("Comparing operational and ledger totals")


def publish_reconciliation_report():
    print("Publishing reconciliation report")


with DAG(
    dag_id="finance_reconciliation_pipeline",
    description="Daily finance reconciliation pipeline",
    schedule="0 8 * * *",
    start_date=datetime(2024, 1, 1),
    catchup=False,
    tags=["finance", "p1"],
) as dag:
    extract_ledger_data_task = PythonOperator(
        task_id="extract_ledger_data",
        python_callable=extract_ledger_data,
    )
    extract_sales_totals_task = PythonOperator(
        task_id="extract_sales_totals",
        python_callable=extract_sales_totals,
    )
    compare_totals_task = PythonOperator(
        task_id="compare_totals",
        python_callable=compare_totals,
    )
    publish_reconciliation_report_task = PythonOperator(
        task_id="publish_reconciliation_report",
        python_callable=publish_reconciliation_report,
    )

    (
        extract_ledger_data_task
        >> extract_sales_totals_task
        >> compare_totals_task
        >> publish_reconciliation_report_task
    )
