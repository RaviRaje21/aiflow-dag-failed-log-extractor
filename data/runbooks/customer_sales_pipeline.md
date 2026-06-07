# Customer Sales Pipeline Runbook

## DAG Name

`customer_sales_pipeline`

## Business Purpose

Loads daily customer sales transactions from GCS, validates data quality, transforms records, and loads curated tables into BigQuery for revenue reporting.

## Upstream Dependencies

- GCS bucket: `gs://raw-sales-data/daily/`
- Upstream DAG: `customer_master_ingestion` (must complete before 06:00 UTC)
- External vendor file delivery by 05:30 UTC

## Downstream Dependencies

- `executive_revenue_dashboard` (Tableau)
- `finance_reconciliation_pipeline`
- `customer_lifetime_value_batch`

## Schedule

- Cron: `30 6 * * *` (06:30 UTC daily)
- Catchup: disabled

## SLA

- Completion by 08:00 UTC
- Data freshness: T-1 (previous day)
- Maximum tolerated delay: 60 minutes

## Task Descriptions

| Task ID | Purpose |
|---------|---------|
| `check_upstream_file` | Verifies source file exists in GCS |
| `ingest_sales_csv` | Loads raw CSV into staging table |
| `validate_schema` | Checks required columns and data types |
| `validate_null_rates` | Ensures null percentage is below threshold |
| `transform_sales_records` | Applies business rules and deduplication |
| `load_to_bigquery` | Writes curated data to `curated.sales_daily` |
| `run_data_quality_checks` | Executes post-load quality rules |
| `notify_success` | Sends success notification to Slack |

## Common Failure Scenarios

1. **Missing upstream file** in GCS before ingestion starts.
2. **Schema drift** when vendor adds or renames columns.
3. **Null-rate threshold breach** in `validate_null_rates`.
4. **BigQuery permission errors** in `load_to_bigquery` (403 Access Denied).
5. **Quota exceeded** during high-concurrency load windows.

## Root Cause Examples

- `403 Access Denied`: Composer worker service account missing `bigquery.dataEditor` on dataset `curated`.
- `null percentage above threshold`: upstream feed missing `customer_id` for partial file.
- `File not found`: vendor delivered file late or to wrong bucket prefix.

## Resolution Steps

### For `load_to_bigquery` 403 Access Denied

1. Identify Composer environment worker service account.
2. Confirm dataset-level IAM on `curated` includes `roles/bigquery.dataEditor`.
3. Wait 2-5 minutes for IAM propagation.
4. Clear failed task and rerun from `load_to_bigquery`.

### For null-rate failure

1. Compare current and previous raw file row counts.
2. Inspect null-heavy columns in staging table.
3. Coordinate with vendor if source feed is incomplete.
4. Rerun after source correction or approved threshold exception.

## Escalation Matrix

| Condition | Escalate To | Target Response |
|-----------|-------------|-----------------|
| IAM fix needed | Cloud IAM team | 30 minutes |
| Vendor feed delay | Sales Data Operations | 45 minutes |
| SLA breach > 60 min | Data Engineering On-Call | Immediate |
| Repeated BigQuery quota failures | Platform Engineering | 60 minutes |

## Validation Checklist

- [ ] Upstream file exists for expected business date
- [ ] Staging row count within expected range (+/- 10%)
- [ ] `curated.sales_daily` partition loaded for business date
- [ ] Data quality checks passed
- [ ] Downstream dashboard refresh confirmed

## Recovery Procedures

1. Pause downstream consumers if bad data risk exists.
2. Fix root cause (IAM, source file, schema, or quality issue).
3. Clear failed tasks from first failing task onward.
4. Rerun DAG and monitor task durations.
5. Validate curated table metrics and notify stakeholders.
