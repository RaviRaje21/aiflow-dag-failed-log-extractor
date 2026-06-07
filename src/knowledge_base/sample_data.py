"""Sample knowledge base records for learning and local testing."""

SAMPLE_KNOWLEDGE_ARTICLES = [
    {
        "title": "Airflow Task Timeout Troubleshooting",
        "category": "airflow_failure",
        "content": (
            "When an Airflow task times out, check task execution_timeout, "
            "worker queue depth, and whether upstream extract steps are slow."
        ),
        "tags": "airflow,timeout,task_failure",
    },
    {
        "title": "Composer Environment Maintenance Windows",
        "category": "composer_failure",
        "content": (
            "Composer maintenance can restart Airflow components. "
            "Check GCP status and Composer release notes before rerunning DAGs."
        ),
        "tags": "composer,maintenance,scheduler",
    },
    {
        "title": "BigQuery Quota and Rate Limit Handling",
        "category": "bigquery_failure",
        "content": (
            "BigQuery load jobs can fail when project quotas are exceeded. "
            "Review slot usage, job concurrency, and table write limits."
        ),
        "tags": "bigquery,quota,load_job",
    },
    {
        "title": "IAM Permissions for Composer Workloads",
        "category": "iam_permission",
        "content": (
            "Composer tasks often use a worker service account. "
            "Verify roles like bigquery.dataEditor and storage.objectViewer."
        ),
        "tags": "iam,service_account,permissions",
    },
    {
        "title": "Network Connectivity for Composer to GCP Services",
        "category": "network_issue",
        "content": (
            "Private IP Composer environments need VPC routes and firewall "
            "rules for BigQuery, GCS, and Secret Manager endpoints."
        ),
        "tags": "network,vpc,firewall",
    },
    {
        "title": "Data Quality Null Threshold Failures",
        "category": "data_quality_issue",
        "content": (
            "Null-rate checks fail when upstream ingestion sends incomplete rows. "
            "Compare source row counts and schema drift before rerunning."
        ),
        "tags": "data_quality,null_check,validation",
    },
    {
        "title": "Upstream DAG Dependency Failures",
        "category": "dependency_failure",
        "content": (
            "Downstream DAGs fail when ExternalTaskSensor times out. "
            "Confirm upstream DAG schedule and latest successful run."
        ),
        "tags": "dependency,external_task_sensor,upstream_dag",
    },
]

SAMPLE_INCIDENT_PATTERNS = [
    {
        "pattern_name": "airflow_task_timeout",
        "category": "airflow_failure",
        "error_signature": "AirflowTaskTimeout",
        "typical_root_cause": "Task ran longer than execution_timeout or worker was overloaded.",
        "severity": "medium",
    },
    {
        "pattern_name": "composer_scheduler_unavailable",
        "category": "composer_failure",
        "error_signature": "scheduler heartbeat unavailable",
        "typical_root_cause": "Composer control plane or scheduler component was restarting.",
        "severity": "high",
    },
    {
        "pattern_name": "bigquery_quota_exceeded",
        "category": "bigquery_failure",
        "error_signature": "Exceeded rate limits",
        "typical_root_cause": "Too many concurrent BigQuery jobs for the project quota.",
        "severity": "medium",
    },
    {
        "pattern_name": "iam_permission_denied",
        "category": "iam_permission",
        "error_signature": "403 Access Denied",
        "typical_root_cause": "Composer worker service account lacks required IAM role.",
        "severity": "high",
    },
    {
        "pattern_name": "network_connection_timeout",
        "category": "network_issue",
        "error_signature": "Connection timed out",
        "typical_root_cause": "VPC route, DNS, or firewall blocked service endpoint access.",
        "severity": "high",
    },
    {
        "pattern_name": "data_quality_null_threshold",
        "category": "data_quality_issue",
        "error_signature": "null percentage above threshold",
        "typical_root_cause": "Upstream source delivered incomplete records or schema changed.",
        "severity": "medium",
    },
    {
        "pattern_name": "upstream_dag_failed",
        "category": "dependency_failure",
        "error_signature": "ExternalTaskSensor timed out",
        "typical_root_cause": "Upstream DAG did not complete before sensor timeout.",
        "severity": "medium",
    },
]

SAMPLE_RESOLUTION_EXAMPLES = [
    {
        "pattern_name": "airflow_task_timeout",
        "title": "Increase timeout after validating runtime",
        "resolution_steps": (
            "1. Check task duration in previous successful runs.\n"
            "2. Increase execution_timeout only if runtime trend supports it.\n"
            "3. Optimize SQL or split task if runtime is consistently high."
        ),
        "validation_steps": (
            "Rerun DAG and confirm task duration is below timeout."
        ),
        "escalation_hint": "Escalate to data engineering if runtime doubled suddenly.",
    },
    {
        "pattern_name": "composer_scheduler_unavailable",
        "title": "Recover from Composer scheduler interruption",
        "resolution_steps": (
            "1. Check Composer environment health in GCP console.\n"
            "2. Wait for scheduler heartbeat to recover.\n"
            "3. Clear failed task and rerun once environment is healthy."
        ),
        "validation_steps": (
            "Verify scheduler uptime and successful task rerun."
        ),
        "escalation_hint": "Escalate to platform team if outage exceeds SLA.",
    },
    {
        "pattern_name": "bigquery_quota_exceeded",
        "title": "Reduce BigQuery job concurrency",
        "resolution_steps": (
            "1. Pause lower-priority DAGs temporarily.\n"
            "2. Retry load task during off-peak window.\n"
            "3. Request quota increase if this is recurring."
        ),
        "validation_steps": (
            "Confirm BigQuery job completes and table row count is expected."
        ),
        "escalation_hint": "Escalate to cloud admin for quota review.",
    },
    {
        "pattern_name": "iam_permission_denied",
        "title": "Grant missing BigQuery IAM role",
        "resolution_steps": (
            "1. Identify Composer worker service account.\n"
            "2. Grant roles/bigquery.dataEditor on target dataset.\n"
            "3. Wait 2-5 minutes for IAM propagation.\n"
            "4. Clear failed task and rerun."
        ),
        "validation_steps": (
            "Rerun task and confirm BigQuery load succeeds without 403."
        ),
        "escalation_hint": "Escalate to security/IAM team if role request is denied.",
    },
    {
        "pattern_name": "network_connection_timeout",
        "title": "Validate VPC egress to GCP APIs",
        "resolution_steps": (
            "1. Confirm Private Google Access or NAT is configured.\n"
            "2. Test DNS resolution for required endpoints.\n"
            "3. Update firewall rules if egress is blocked."
        ),
        "validation_steps": (
            "Run connectivity test from Composer network and rerun task."
        ),
        "escalation_hint": "Escalate to network engineering for VPC changes.",
    },
    {
        "pattern_name": "data_quality_null_threshold",
        "title": "Investigate upstream null spike",
        "resolution_steps": (
            "1. Compare source file row counts for current vs prior run.\n"
            "2. Check for schema changes in upstream ingestion.\n"
            "3. Fix source feed or temporarily relax threshold with approval."
        ),
        "validation_steps": (
            "Confirm null percentage is below threshold after rerun."
        ),
        "escalation_hint": "Escalate to source system owner if feed is broken.",
    },
    {
        "pattern_name": "upstream_dag_failed",
        "title": "Resolve upstream DAG before rerun",
        "resolution_steps": (
            "1. Open upstream DAG in Airflow UI.\n"
            "2. Fix upstream failure root cause.\n"
            "3. Mark upstream success or wait for scheduled completion.\n"
            "4. Clear downstream sensor and rerun."
        ),
        "validation_steps": (
            "ExternalTaskSensor passes and downstream task succeeds."
        ),
        "escalation_hint": "Escalate to upstream DAG owner if SLA is missed.",
    },
]
