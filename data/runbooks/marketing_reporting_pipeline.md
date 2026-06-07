# Marketing Reporting Pipeline Runbook

## DAG Name

`marketing_reporting_pipeline`

## Business Purpose

Builds campaign performance reporting tables for marketing analytics dashboards.

## Upstream Dependencies

- Ad platform ingestion DAGs
- Customer attribution table

## Downstream Dependencies

- Marketing dashboard in Looker

## Schedule

- Cron: `0 9 * * *` (09:00 UTC daily)

## SLA

- Completion by 11:00 UTC

## Task Descriptions

| Task ID | Purpose |
|---------|---------|
| `load_campaign_events` | Loads campaign event staging data |
| `build_attribution_model` | Builds attribution metrics |
| `publish_marketing_mart` | Publishes reporting mart table |

## Common Failure Scenarios

1. Attribution source table missing partition.
2. Campaign event schema changes.

## Root Cause Examples

- Upstream ingestion delay left missing partition for current date.

## Resolution Steps

1. Verify upstream ingestion DAG success.
2. Backfill missing partition if required.
3. Rerun failed task.

## Escalation Matrix

| Condition | Escalate To | Target Response |
|-----------|-------------|-----------------|
| Attribution data missing | Marketing Data Team | 45 minutes |

## Validation Checklist

- [ ] Campaign event partition exists
- [ ] Reporting mart refresh completed

## Recovery Procedures

1. Backfill upstream data.
2. Clear failed tasks and rerun DAG.
