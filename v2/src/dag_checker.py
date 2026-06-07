from datetime import datetime, timedelta, timezone
from urllib.parse import quote

from croniter import croniter
from dateutil import parser as date_parser

from src.gcp_helpers import airflow_get, fetch_airflow_task_logs, fetch_error_logs


SCHEDULE_PRESETS = {
    "@once": None,
    "@hourly": "0 * * * *",
    "@daily": "0 0 * * *",
    "@weekly": "0 0 * * 0",
    "@monthly": "0 0 1 * *",
    "@yearly": "0 0 1 1 *",
    "@annually": "0 0 1 1 *",
}


# Read schedule string from Airflow DAG metadata (supports old and new API fields)
def extract_schedule_from_dag(dag_data):
    if dag_data.get("is_paused"):
        return "PAUSED", dag_data.get("is_paused")

    schedule = dag_data.get("timetable_summary")
    if schedule is None:
        schedule = dag_data.get("schedule")
    if schedule is None:
        schedule = dag_data.get("schedule_interval")

    if schedule is None:
        timetable = dag_data.get("timetable_description")
        if timetable:
            schedule = timetable

    if schedule is None or schedule == "null" or schedule == "None":
        return None, dag_data.get("is_paused", False)

    if isinstance(schedule, dict):
        if schedule.get("__type") == "CronSchedule":
            return schedule.get("value"), dag_data.get("is_paused", False)
        if schedule.get("__type") == "TimedeltaSchedule":
            seconds = schedule.get("seconds", 0)
            if seconds == 3600:
                return "@hourly", dag_data.get("is_paused", False)
            if seconds == 86400:
                return "@daily", dag_data.get("is_paused", False)
        return str(schedule), dag_data.get("is_paused", False)

    return str(schedule), dag_data.get("is_paused", False)


# From cron/preset schedule and current time, return the latest logical run that should have started
def get_expected_last_run(schedule, current_time):
    if schedule is None:
        return None

    if schedule in SCHEDULE_PRESETS:
        cron_expr = SCHEDULE_PRESETS[schedule]
        if cron_expr is None:
            return None
    else:
        cron_expr = schedule

    try:
        cron = croniter(cron_expr, current_time)
        expected = cron.get_prev(datetime)
        if expected.tzinfo is None:
            expected = expected.replace(tzinfo=timezone.utc)
        return expected
    except (ValueError, KeyError):
        return None


# Pick the DAG run whose logical date matches expected time with small delay tolerance
def find_matching_dag_run(dag_runs, expected_time):
    if not dag_runs or expected_time is None:
        return None

    tolerance = timedelta(minutes=2)
    best_match = None
    best_diff = None

    for dag_run in dag_runs:
        logical_date = dag_run.get("logical_date") or dag_run.get("data_interval_start")
        if not logical_date:
            continue

        run_time = date_parser.isoparse(logical_date)
        if run_time.tzinfo is None:
            run_time = run_time.replace(tzinfo=timezone.utc)

        diff = abs(run_time - expected_time)
        if diff <= tolerance and (best_diff is None or diff < best_diff):
            best_match = dag_run
            best_diff = diff

    return best_match


# Map run and task data to NOT_RUN, RUNNING, SUCCESS, FAILED, or QUEUED
def resolve_run_status(dag_run, failed_tasks):
    if dag_run is None:
        return "NOT_RUN"

    state = (dag_run.get("state") or "").lower()

    if failed_tasks:
        return "FAILED"

    if state in ("success",):
        return "SUCCESS"

    if state in ("failed",):
        return "FAILED"

    if state in ("running", "restarting"):
        return "RUNNING"

    if state in ("queued", "scheduled", "deferred", "up_for_retry", "up_for_reschedule"):
        return "QUEUED"

    if state:
        return state.upper()

    return "UNKNOWN"


# Full pipeline for one DAG: metadata, expected run, status, and error logs if failed
def check_dag(dag_name, airflow_url, token, settings):
    credentials = settings["credentials"]
    project = settings["project_id"]
    env_name = settings["env_name"]
    region = settings["region"]

    result = {
        "dag_name": dag_name,
        "schedule": None,
        "expected_run": None,
        "status": "UNKNOWN",
        "failed_task": None,
        "error_lines": [],
    }

    dag_path = f"/api/v2/dags/{dag_name}"
    dag_data = airflow_get(airflow_url, token, dag_path)

    schedule, is_paused = extract_schedule_from_dag(dag_data)
    result["schedule"] = schedule

    if is_paused:
        result["status"] = "PAUSED"
        return result

    if schedule == "PAUSED":
        result["status"] = "PAUSED"
        return result

    if schedule is None:
        result["status"] = "MANUAL_ONLY"
        return result

    current_time = datetime.now(timezone.utc)
    grace_minutes = settings.get("schedule_grace_minutes", 5)
    expected_time = get_expected_last_run(
        schedule,
        current_time - timedelta(minutes=grace_minutes),
    )
    result["expected_run"] = expected_time

    runs_path = f"/api/v2/dags/{dag_name}/dagRuns"
    runs_data = airflow_get(
        airflow_url,
        token,
        runs_path,
        params={"limit": 50},
    )
    dag_runs = runs_data.get("dag_runs", [])
    dag_run = find_matching_dag_run(dag_runs, expected_time)

    if dag_run is None and dag_runs:
        latest_run = None
        latest_run_time = None
        for run in dag_runs:
            logical_date = run.get("logical_date") or run.get("data_interval_start")
            if not logical_date:
                continue
            run_time = date_parser.isoparse(logical_date)
            if run_time.tzinfo is None:
                run_time = run_time.replace(tzinfo=timezone.utc)
            if run_time <= current_time and (latest_run_time is None or run_time > latest_run_time):
                latest_run = run
                latest_run_time = run_time
        dag_run = latest_run

    failed_tasks = []
    if dag_run:
        dag_run_id = dag_run.get("dag_run_id")
        encoded_run_id = quote(dag_run_id, safe="")
        tasks_path = f"/api/v2/dags/{dag_name}/dagRuns/{encoded_run_id}/taskInstances"
        tasks_data = airflow_get(
            airflow_url,
            token,
            tasks_path,
            params={"state": "failed"},
        )
        failed_tasks = tasks_data.get("task_instances", [])

    result["status"] = resolve_run_status(dag_run, failed_tasks)

    if result["status"] != "FAILED":
        return result

    if not failed_tasks:
        return result

    failed_task = failed_tasks[0]
    task_name = failed_task.get("task_id")
    try_number = failed_task.get("try_number", 1)
    result["failed_task"] = task_name

    run_start = dag_run.get("start_date") or dag_run.get("logical_date")
    if run_start:
        run_start = date_parser.isoparse(run_start)
    else:
        run_start = expected_time

    error_lines = fetch_error_logs(
        project,
        env_name,
        region,
        dag_name,
        task_name,
        run_start,
        credentials,
    )

    if not error_lines:
        dag_run_id = dag_run.get("dag_run_id")
        error_lines = fetch_airflow_task_logs(
            airflow_url,
            token,
            dag_name,
            dag_run_id,
            task_name,
            try_number,
        )

    result["error_lines"] = error_lines
    return result
