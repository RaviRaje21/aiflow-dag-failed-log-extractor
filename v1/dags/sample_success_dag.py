from datetime import datetime

from airflow import DAG
from airflow.providers.standard.operators.python import PythonOperator


def success_task():
    print("Sample success task completed.")
    return "ok"


default_args = {
    "owner": "airflow",
    "depends_on_past": False,
    "retries": 0,
}

with DAG(
    dag_id="sample_success_dag",
    default_args=default_args,
    description="Sample DAG that always succeeds",
    schedule="*/10 * * * *",
    start_date=datetime(2024, 1, 1),
    catchup=False,
    tags=["sample"],
) as dag:
    run_success = PythonOperator(
        task_id="success_task",
        python_callable=success_task,
    )
