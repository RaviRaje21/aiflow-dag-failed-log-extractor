from datetime import datetime

from airflow import DAG
from airflow.providers.google.cloud.hooks.gcs import GCSHook
from airflow.providers.standard.operators.python import PythonOperator


SOURCE_BUCKET = "europe-west1-aiflow-dag-che-cc2908e2-bucket"
SOURCE_OBJECT = "gcs-copy-test/source/missing-input.txt"
DEST_BUCKET = "europe-west1-aiflow-dag-che-cc2908e2-bucket"
DEST_OBJECT = "gcs-copy-test/dest/output.txt"


# Copy a file from one GCS path to another; fails when source object is missing
def gcs_copy_task():
    hook = GCSHook()
    hook.copy(
        source_bucket=SOURCE_BUCKET,
        source_object=SOURCE_OBJECT,
        destination_bucket=DEST_BUCKET,
        destination_object=DEST_OBJECT,
    )


default_args = {
    "owner": "airflow",
    "depends_on_past": False,
    "retries": 0,
}

with DAG(
    dag_id="gcs_copy_failure_dag",
    default_args=default_args,
    description="GCS to GCS copy DAG that fails for log testing",
    schedule="*/10 * * * *",
    start_date=datetime(2024, 1, 1),
    catchup=False,
    tags=["sample", "gcs"],
) as dag:
    copy_gcs_file = PythonOperator(
        task_id="gcs_copy_task",
        python_callable=gcs_copy_task,
    )
