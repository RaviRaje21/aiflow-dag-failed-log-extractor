# Finance Reconciliation Pipeline Runbook

## DAG Name

`finance_reconciliation_pipeline`

## Business Purpose

Reconciles daily sales totals between operational systems and finance ledger tables.

## Upstream Dependencies

- `customer_sales_pipeline` curated table `curated.sales_daily`
- Finance ledger export in GCS

## Downstream Dependencies

- Month-end close reporting workflow

## Schedule

- Cron: `0 8 * * *` (08:00 UTC daily)

## SLA

- Completion by 10:00 UTC

## Task Descriptions

| Task ID | Purpose |
|---------|---------|
| `extract_ledger_data` | Loads finance ledger export |
| `extract_sales_totals` | Aggregates sales totals from curated tables |
| `compare_totals` | Compares operational vs ledger totals |
| `publish_reconciliation_report` | Writes report to BigQuery and GCS |

## Common Failure Scenarios

1. Mismatch between sales and ledger totals.
2. Missing ledger export file.
3. Late upstream `customer_sales_pipeline` completion.

## Root Cause Examples

- Upstream DAG delay caused stale sales totals.
- Ledger file delivered with wrong currency format.

## Resolution Steps

1. Confirm `customer_sales_pipeline` succeeded for same business date.
2. Validate ledger file checksum and business date partition.
3. Rerun reconciliation after upstream correction.

## Escalation Matrix

| Condition | Escalate To | Target Response |
|-----------|-------------|-----------------|
| Ledger file missing | Finance Operations | 30 minutes |
| Persistent mismatch | Finance Analytics Lead | 60 minutes |

## Validation Checklist

- [ ] Sales and ledger totals difference below threshold
- [ ] Reconciliation report partition created

## Recovery Procedures

1. Identify mismatch source system.
2. Correct source data or mapping rules.
3. Rerun from failing task and validate report output.
