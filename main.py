import sys
from datetime import date, datetime, timezone
from pathlib import Path

from azure_noaa_pipeline import persist_execution_logs, run_ingest, run_load_sql, run_transform
from src2.config import build_dated_adls_directory, get_env
from src2.load_sql import connect_to_sql
from src2.validation import run_validation_checks


def prompt_to_start():
    print("NOAA pipeline orchestration")
    return input("Press Enter to run ingest -> transform -> load_sql -> validation, or type 'q' to quit: ").strip().lower()


def main():
    if prompt_to_start() == "q":
        print("Pipeline run cancelled.")
        return

    run_date = date.today().isoformat()
    adls_account = get_env("ADLS_ACCOUNT_NAME", required=True)
    adls_directory = build_dated_adls_directory(get_env("ADLS_DIRECTORY", required=True), run_date)
    adls_filesystem = get_env("ADLS_FILESYSTEM", "raw")
    output_dir = Path(__file__).resolve().parent / "data_samples" / "KMCO"
    output_dir.mkdir(parents=True, exist_ok=True)

    run_step(
        "ingest",
        lambda: run_ingest(output_dir, adls_account, adls_directory, adls_filesystem),
    )
    run_step(
        "transform",
        lambda: run_transform(output_dir, adls_account, adls_directory),
    )
    run_step(
        "load_sql",
        lambda: run_load_sql(adls_account, adls_directory),
    )
    run_step(
        "validation",
        run_validation_step,
    )

    print("Pipeline completed successfully.")


def run_step(action_name, action_callable):
    start_time = datetime.now(timezone.utc)
    print(f"Starting {action_name} at {start_time.strftime('%Y-%m-%d %H:%M:%S')} UTC")

    try:
        log_entries = action_callable()
        end_time = datetime.now(timezone.utc)
        persist_execution_logs(action_name, start_time, end_time, log_entries, "SUCCESS")
        print(f"Completed {action_name} at {end_time.strftime('%Y-%m-%d %H:%M:%S')} UTC")
        return log_entries
    except Exception as exc:
        end_time = datetime.now(timezone.utc)
        persist_failure_log(action_name, start_time, end_time, str(exc))
        print(f"{action_name} failed: {exc}", file=sys.stderr)
        raise


def run_validation_step():
    sql_server = get_env("SQL_SERVER", required=True)
    sql_database = get_env("SQL_DATABASE", required=True)
    sql_username = get_env("SQL_USERNAME", required=True)
    sql_password = get_env("SQL_PASSWORD", required=True)
    sql_driver = get_env("SQL_DRIVER", "ODBC Driver 18 for SQL Server")
    sql_table = get_env("SQL_NOAA_TABLE", "dbo.NoaaObservationsCurated")

    conn = connect_to_sql(sql_server, sql_database, sql_username, sql_password, sql_driver)
    cursor = conn.cursor()
    metrics = run_validation_checks(cursor, sql_table)
    conn.close()

    print(f"Validation total rows: {metrics['total_rows']}")
    print(f"Validation duplicate ObservationId groups: {metrics['duplicate_observation_ids']}")
    print(f"Validation rows with null required columns: {metrics['null_required_rows']}")
    print(f"Validation latest ingestion timestamp: {metrics['latest_ingestion_timestamp_utc']}")

    validation_message = (
        f"Validation completed for {metrics['table_name']}. "
        f"TotalRows={metrics['total_rows']}, "
        f"DuplicateObservationIds={metrics['duplicate_observation_ids']}, "
        f"NullRequiredRows={metrics['null_required_rows']}, "
        f"LatestIngestionTimestampUtc={metrics['latest_ingestion_timestamp_utc']}."
    )

    return [
        {
            "source_file_name": metrics["table_name"],
            "row_count_before_transform": None,
            "row_count_after_transform": metrics["total_rows"],
            "rows_inserted": None,
            "execution_message": validation_message,
        }
    ]


def persist_failure_log(action_name, start_time, end_time, error_message):
    try:
        persist_execution_logs(
            action_name,
            start_time,
            end_time,
            [
                {
                    "source_file_name": None,
                    "row_count_before_transform": None,
                    "row_count_after_transform": None,
                    "rows_inserted": None,
                    "execution_message": error_message,
                }
            ],
            "FAILED",
        )
    except Exception:
        pass


if __name__ == "__main__":
    try:
        main()
    except Exception:
        sys.exit(1)
