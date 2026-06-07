"""Schema constants for normalized incident payloads."""

REQUIRED_INCIDENT_FIELDS = [
    "dag_id",
    "task_id",
    "error_message",
]

# Different systems use different field names. These aliases map to our standard names.
FIELD_ALIASES = {
    "dag_id": ["dag_id", "dagId", "dag", "dag_name"],
    "task_id": ["task_id", "taskId", "task", "failed_task_id"],
    "error_message": [
        "error_message",
        "errorMessage",
        "error",
        "message",
        "failure_reason",
    ],
}

OPTIONAL_METADATA_FIELDS = [
    "ticket_id",
    "composer_environment",
    "project_id",
    "region",
    "run_id",
    "execution_date",
    "log_url",
]
