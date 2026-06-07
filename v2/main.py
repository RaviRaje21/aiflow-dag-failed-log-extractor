import argparse
import sys

from src.dag_checker import check_dag
from src.gcp_helpers import (
    build_credentials,
    get_airflow_web_url,
    get_access_token,
    load_settings,
)
from src.llm_explainer import explain_failure


# Read CLI flags for DAG names, config path, credentials, env name, and region
def parse_arguments():
    parser = argparse.ArgumentParser(
        description="Check latest scheduled Composer DAG run status and print failure errors."
    )
    parser.add_argument(
        "--dags",
        nargs="+",
        required=True,
        help="One or more DAG IDs to check.",
    )
    parser.add_argument(
        "--config",
        default=None,
        help="Path to config YAML file (optional).",
    )
    parser.add_argument(
        "--credentials",
        default=None,
        help="Path to GCP service account JSON key.",
    )
    parser.add_argument(
        "--env-name",
        default=None,
        help="Composer environment name.",
    )
    parser.add_argument(
        "--region",
        default=None,
        help="Composer region (default: europe-west1).",
    )
    return parser.parse_args()


# Print schedule, expected run, status, and error block for one DAG result
def print_dag_report(result):
    print(result["dag_name"])
    print(f"  schedule: {result['schedule']}")
    if result["expected_run"]:
        print(f"  expected_run: {result['expected_run'].isoformat()}")
    print(f"  status: {result['status']}")

    if result["status"] == "FAILED":
        if result["failed_task"]:
            print(f"  failed_task: {result['failed_task']}")
        if result["error_lines"]:
            print("  error:")
            for line in result["error_lines"]:
                print(f"    {line}")
        else:
            print("  error: (no error details found in logs)")

        if result.get("llm_fix"):
            print("  llm_fix:")
            for line in result["llm_fix"].splitlines():
                print(f"    {line}")

    print()


# Load settings, connect to Airflow, loop DAG names, check each, and print results
def main():
    args = parse_arguments()

    try:
        settings = load_settings(
            args.config,
            args.credentials,
            args.env_name,
            args.region,
        )
        credentials = build_credentials(settings["credentials_path"])
        settings["credentials"] = credentials

        airflow_url = get_airflow_web_url(
            settings["project_id"],
            settings["region"],
            settings["env_name"],
            credentials,
        )
        token = get_access_token(credentials)

        for dag_name in args.dags:
            result = check_dag(dag_name, airflow_url, token, settings)
            if result["status"] == "FAILED":
                try:
                    result["llm_fix"] = explain_failure(result, settings)
                except Exception as llm_error:
                    result["llm_fix"] = f"LLM call failed: {llm_error}"
            print_dag_report(result)

    except Exception as error:
        print(f"Error: {error}", file=sys.stderr)
        sys.exit(1)


main()
