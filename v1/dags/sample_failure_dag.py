from datetime import datetime

from airflow import DAG
from airflow.providers.standard.operators.python import PythonOperator


def fail_task():
    raise RuntimeError("Intentional failure for log testing")


default_args = {
    "owner": "airflow",
    "depends_on_past": False,
    "retries": 0,
}

with DAG(
    dag_id="sample_failure_dag",
    default_args=default_args,
    description="Sample DAG that fails intentionally",
    schedule="*/10 * * * *",
    start_date=datetime(2024, 1, 1),
    catchup=False,
    tags=["sample"],
) as dag:
    run_fail = PythonOperator(
        task_id="fail_task",
        python_callable=fail_task,
    )
