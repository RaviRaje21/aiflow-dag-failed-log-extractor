"""Sample marketing reporting DAG source for learning and testing."""

from datetime import datetime

from airflow import DAG
from airflow.providers.standard.operators.python import PythonOperator


def load_campaign_events():
    print("Loading campaign events")


def build_attribution_model():
    print("Building attribution model")


def publish_marketing_mart():
    print("Publishing marketing mart")


with DAG(
    dag_id="marketing_reporting_pipeline",
    description="Daily marketing reporting pipeline",
    schedule="0 9 * * *",
    start_date=datetime(2024, 1, 1),
    catchup=False,
    tags=["marketing", "p2"],
) as dag:
    load_campaign_events_task = PythonOperator(
        task_id="load_campaign_events",
        python_callable=load_campaign_events,
    )
    build_attribution_model_task = PythonOperator(
        task_id="build_attribution_model",
        python_callable=build_attribution_model,
    )
    publish_marketing_mart_task = PythonOperator(
        task_id="publish_marketing_mart",
        python_callable=publish_marketing_mart,
    )

    (
        load_campaign_events_task
        >> build_attribution_model_task
        >> publish_marketing_mart_task
    )
