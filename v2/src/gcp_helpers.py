import json
from urllib.parse import quote

import requests
import yaml
from google.auth.transport.requests import Request
from google.cloud import logging as cloud_logging
from google.cloud.orchestration.airflow import service_v1
from google.oauth2 import service_account


# Load YAML config and service account path into a settings dict
def load_settings(config_path, credentials_path, env_name, region):
    settings = {
        "project_id": None,
        "env_name": env_name,
        "region": region or "europe-west1",
        "credentials_path": credentials_path or "credentials/gcs-access.json",
    }

    if config_path:
        with open(config_path, "r", encoding="utf-8") as config_file:
            config_data = yaml.safe_load(config_file) or {}
        settings["project_id"] = config_data.get("project_id")
        settings["env_name"] = env_name or config_data.get("env_name")
        settings["region"] = region or config_data.get("region", "europe-west1")
        settings["credentials_path"] = (
            credentials_path or config_data.get("credentials_path", "credentials/gcs-access.json")
        )

    if not settings["project_id"]:
        with open(settings["credentials_path"], "r", encoding="utf-8") as cred_file:
            cred_data = json.load(cred_file)
        settings["project_id"] = cred_data.get("project_id")

    if not settings["env_name"]:
        raise ValueError("Composer environment name is required. Use --env-name or config.yaml.")

    settings["llm"] = {}
    if config_path:
        settings["llm"] = config_data.get("llm", {})

    return settings


# Create google-auth credentials from the service account key file
def build_credentials(credentials_path):
    scopes = [
        "https://www.googleapis.com/auth/cloud-platform",
    ]
    return service_account.Credentials.from_service_account_file(
        credentials_path,
        scopes=scopes,
    )


# Call Composer API and return the Airflow web server base URL
def get_airflow_web_url(project, region, env_name, credentials):
    client = service_v1.EnvironmentsClient(credentials=credentials)
    name = f"projects/{project}/locations/{region}/environments/{env_name}"
    environment = client.get_environment(name=name)
    airflow_uri = environment.config.airflow_uri
    return airflow_uri.rstrip("/")


# Get Bearer token for Airflow REST API requests using OAuth access token
def get_access_token(credentials):
    credentials.refresh(Request())
    return credentials.token


# Generic GET helper for Airflow REST API and return parsed JSON
def airflow_get(url, token, path, params=None):
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
    }
    full_url = f"{url}{path}"
    response = requests.get(full_url, headers=headers, params=params, timeout=60)
    if response.status_code >= 400:
        raise RuntimeError(
            f"Airflow API error {response.status_code} for {path}: {response.text}"
        )
    if not response.text:
        return {}
    return response.json()


# Query Cloud Logging for ERROR entries and return error text lines
def fetch_error_logs(project, env_name, region, dag_name, task_name, run_start, credentials):
    client = cloud_logging.Client(project=project, credentials=credentials)

    run_start_text = run_start
    if hasattr(run_start, "isoformat"):
        run_start_text = run_start.isoformat()

    filters = [
        'resource.type="cloud_composer_environment"',
        f'resource.labels.environment_name="{env_name}"',
        f'resource.labels.location="{region}"',
        f'labels.dag_id="{dag_name}"',
        f'labels.task_id="{task_name}"',
        "severity>=ERROR",
        f'timestamp>="{run_start_text}"',
    ]
    log_filter = " AND ".join(filters)

    error_lines = []
    for entry in client.list_entries(filter_=log_filter, order_by="timestamp desc", max_results=20):
        payload = entry.payload
        if isinstance(payload, dict):
            message = payload.get("message") or payload.get("exception") or str(payload)
        else:
            message = str(payload)
        if message and message not in error_lines:
            error_lines.append(message)

    if not error_lines:
        fallback_filters = [
            'resource.type="cloud_composer_environment"',
            f'resource.labels.environment_name="{env_name}"',
            f'resource.labels.location="{region}"',
            f'jsonPayload.dag_id="{dag_name}"',
            f'jsonPayload.task_id="{task_name}"',
            "severity>=ERROR",
            f'timestamp>="{run_start_text}"',
        ]
        fallback_filter = " AND ".join(fallback_filters)
        for entry in client.list_entries(filter_=fallback_filter, order_by="timestamp desc", max_results=20):
            payload = entry.payload
            if isinstance(payload, dict):
                message = payload.get("message") or payload.get("exception") or str(payload)
            else:
                message = str(payload)
            if message and message not in error_lines:
                error_lines.append(message)

    return error_lines


# Fetch task log text from Airflow REST API as fallback when Cloud Logging has no results
def fetch_airflow_task_logs(airflow_url, token, dag_name, dag_run_id, task_name, try_number):
    encoded_run_id = quote(dag_run_id, safe="")
    path = (
        f"/api/v2/dags/{dag_name}/dagRuns/{encoded_run_id}/"
        f"taskInstances/{task_name}/logs/{try_number}"
    )
    data = airflow_get(airflow_url, token, path)
    content = data.get("content", "")
    if not content:
        return []

    lines = []
    if isinstance(content, list):
        for item in content:
            if isinstance(item, dict):
                event = item.get("event")
                if event:
                    lines.append(str(event).strip())
            elif item:
                lines.append(str(item).strip())
    else:
        for line in str(content).splitlines():
            stripped = line.strip()
            if stripped:
                lines.append(stripped)

    return lines[-30:]
