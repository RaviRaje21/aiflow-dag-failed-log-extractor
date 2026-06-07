# Composer DAG Status Checker

Check the latest scheduled Airflow DAG run on Google Cloud Composer and print failure errors from Cloud Logging.

## Prerequisites

1. **Composer environment** in `europe-west1` (Composer 3, Airflow 3.x).
2. **Enable APIs** on your GCP project:
   - Composer API (`composer.googleapis.com`)
   - Cloud Logging API (`logging.googleapis.com`)
3. **IAM roles** on service account `gcs-access@skilled-clover-476607-r7.iam.gserviceaccount.com`:
   - `roles/composer.user`
   - `roles/composer.environmentAndStorageObjectViewer`
   - `roles/logging.viewer`
4. **Billing** enabled on the project (Composer incurs ongoing cost).

## Setup

```bash
cd v1
python -m venv ..\.venv
..\.venv\Scripts\activate        # Windows
pip install -r requirements.txt
```

Copy config and place your service account key:

```bash
copy config\config.example.yaml config\config.yaml
copy your-key.json credentials\gcs-access.json
```

Edit `config/config.yaml` and set `env_name` to your Composer environment name.

## Project structure

```
aiflow-dag-failed-log-extractor/v1/
├── config/
│   ├── config.example.yaml
│   └── config.yaml
├── credentials/
│   └── gcs-access.json
├── dags/
│   ├── sample_success_dag.py
│   ├── sample_failure_dag.py
│   └── gcs_copy_failure_dag.py
├── src/
│   ├── dag_checker.py
│   ├── gcp_helpers.py
│   └── llm_explainer.py
├── main.py
├── requirements.txt
└── README.md
```

## Upload sample DAGs

After creating Composer, find the environment GCS bucket in the GCP Console (Composer → your env → Environment configuration → Dag GCS prefix).

Upload the sample DAGs:

```bash
gsutil cp dags/sample_success_dag.py gs://YOUR_COMPOSER_BUCKET/dags/
gsutil cp dags/sample_failure_dag.py gs://YOUR_COMPOSER_BUCKET/dags/
```

Wait 1–3 minutes for DAGs to appear in the Airflow UI, then **unpause** both DAGs (new DAGs are paused by default).

Wait at least one `*/10` schedule cycle (~10 minutes) before testing failure log extraction.

## Usage

```bash
python main.py --config config/config.yaml --dags sample_success_dag sample_failure_dag
```

With explicit config:

```bash
python main.py --config config/config.yaml --credentials credentials/gcs-access.json --env-name my-composer-env --region europe-west1 --dags sample_success_dag
```

## Example output

```
sample_success_dag
  schedule: */10 * * * *
  expected_run: 2026-06-05T14:10:00+00:00
  status: SUCCESS

sample_failure_dag
  schedule: */10 * * * *
  expected_run: 2026-06-05T14:10:00+00:00
  status: FAILED
  failed_task: fail_task
  error:
    RuntimeError: Intentional failure for log testing
```

## Status values

| Status | Meaning |
|--------|---------|
| `PAUSED` | DAG is paused in Airflow |
| `MANUAL_ONLY` | DAG has no schedule (manual trigger only) |
| `NOT_RUN` | Expected scheduled run has not started yet |
| `RUNNING` | Run exists but not finished |
| `QUEUED` | Run is queued |
| `SUCCESS` | Latest expected run completed successfully |
| `FAILED` | Run or task failed; error fetched from Cloud Logging or Airflow logs |

## Troubleshooting

**403 on Airflow API** — Ensure `roles/composer.user` is granted. If IAP is enabled on the Airflow UI, grant the service account access or disable IAP for dev.

**Empty error logs** — The tool falls back to Airflow task log API. Verify `roles/logging.viewer` and that the failed run completed recently.

**NOT_RUN always** — Unpause the DAG in Airflow UI and wait for the next scheduled interval.

## Security

Do not commit `gcs-access.json`. It is listed in `.gitignore`. Rotate the key if it was shared or exposed.

## Tear down

Delete the Composer environment when finished testing to avoid ongoing charges.

## Test checklist

1. Create Composer in `europe-west1` and grant IAM roles to the service account.
2. Upload `dags/*.py` to the Composer GCS `dags/` folder.
3. Unpause both DAGs in Airflow UI.
4. Wait for at least one schedule cycle (~10 min).
5. Run `python main.py --dags sample_success_dag` — expect `SUCCESS`.
6. Run `python main.py --dags sample_failure_dag` — expect `FAILED` with error text.
7. Run immediately after a new interval starts — verify `NOT_RUN` or `RUNNING` as appropriate.
