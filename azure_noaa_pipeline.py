import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

from src2.config import build_dated_adls_directory, get_env
from src2.ingest import fetch_noaa_observation, upload_noaa_observation
from src2.load_sql import load_processed_files_to_sql
from src2.observability import write_pipeline_execution_logs
from src2.transform import curate_pending_noaa_observations


def build_output_filename(payload):
    observed_at = payload.get("properties", {}).get("timestamp")
    if observed_at:
        timestamp = datetime.fromisoformat(observed_at.replace("Z", "+00:00"))
    else:
        timestamp = datetime.now(timezone.utc)
    return f"kmco_latest_observation_{timestamp.strftime('%Y%m%dT%H%M%SZ')}.json"


def run_ingest(output_dir, adls_account, adls_directory, adls_filesystem):
    api_url = get_env("NOAA_WEATHER_ORLANDO_API_URL", required=True)
    payload = fetch_noaa_observation(api_url)
    filename = build_output_filename(payload)
    raw_url = upload_noaa_observation(
        account_name=adls_account,
        directory=adls_directory,
        filename=filename,
        payload=payload,
        filesystem=adls_filesystem,
    )

    output_path = output_dir / filename
    output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    print(f"Saved NOAA observation to {output_path}")
    print(f"Uploaded NOAA observation to {raw_url}")

    return [
        {
            "source_file_name": filename,
            "row_count_before_transform": None,
            "row_count_after_transform": None,
            "rows_inserted": None,
            "execution_message": f"Successfully ingested NOAA observation file {filename}.",
        }
    ]


def run_transform(output_dir, adls_account, adls_directory):
    results = curate_pending_noaa_observations(
        output_dir=output_dir,
        account_name=adls_account,
        directory=adls_directory,
        raw_filesystem="raw",
        processed_filesystem="processed",
        archive_filesystem="archive",
    )

    if not results:
        print(f"No raw NOAA files found to process in raw/{adls_directory}")
        return [
            {
                "source_file_name": None,
                "row_count_before_transform": 0,
                "row_count_after_transform": 0,
                "rows_inserted": None,
                "execution_message": f"No raw NOAA files found to process in raw/{adls_directory}.",
            }
        ]

    log_entries = []
    for result in results:
        print(f"Read raw NOAA observation from {result['raw_file_path']}")
        print(f"Wrote curated NOAA observation to {result['local_output_path']}")
        print(f"Uploaded curated NOAA observation to {result['processed_url']}")
        print(f"Archived raw NOAA observation to {result['archive_url']}")
        print(f"Raw row count: {result['raw_row_count']}")
        print(f"Curated row count: {result['row_count']}")
        log_entries.append(
            {
                "source_file_name": result["raw_file_path"],
                "row_count_before_transform": result["raw_row_count"],
                "row_count_after_transform": result["row_count"],
                "rows_inserted": None,
                "execution_message": f"Successfully transformed raw NOAA file {result['raw_file_path']}.",
            }
        )

    print(f"Processed {len(results)} raw NOAA file(s).")
    return log_entries


def run_load_sql(adls_account, adls_directory):
    sql_server = get_env("SQL_SERVER", required=True)
    sql_database = get_env("SQL_DATABASE", required=True)
    sql_username = get_env("SQL_USERNAME", required=True)
    sql_password = get_env("SQL_PASSWORD", required=True)
    sql_driver = get_env("SQL_DRIVER", "ODBC Driver 18 for SQL Server")
    sql_table = get_env("SQL_NOAA_TABLE", "dbo.NoaaObservationsCurated")

    results = load_processed_files_to_sql(
        account_name=adls_account,
        directory=adls_directory,
        sql_server=sql_server,
        sql_database=sql_database,
        sql_username=sql_username,
        sql_password=sql_password,
        sql_driver=sql_driver,
        table_name=sql_table,
        filesystem="processed",
    )

    if not results:
        print(f"No processed NOAA files found to load in processed/{adls_directory}")
        return [
            {
                "source_file_name": None,
                "row_count_before_transform": None,
                "row_count_after_transform": None,
                "rows_inserted": 0,
                "execution_message": f"No processed NOAA files found to load in processed/{adls_directory}.",
            }
        ]

    log_entries = []
    for result in results:
        print(f"Loaded processed NOAA file from {result['file_path']}")
        print(f"Records in file: {result['record_count']}")
        print(f"New rows inserted: {result['inserted_count']}")
        log_entries.append(
            {
                "source_file_name": result["file_path"],
                "row_count_before_transform": None,
                "row_count_after_transform": result["record_count"],
                "rows_inserted": result["inserted_count"],
                "execution_message": f"Successfully loaded processed NOAA file {result['file_path']} into SQL.",
            }
        )

    print(f"Checked {len(results)} processed NOAA file(s) for SQL load.")
    return log_entries


def prompt_for_action():
    print("Choose an action:")
    print("1 - ingest")
    print("2 - transform")
    print("3 - load to sql")
    return input("Enter 1, 2, or 3: ").strip()


def get_sql_logging_settings():
    return {
        "sql_server": get_env("SQL_SERVER", required=True),
        "sql_database": get_env("SQL_DATABASE", required=True),
        "sql_username": get_env("SQL_USERNAME", required=True),
        "sql_password": get_env("SQL_PASSWORD", required=True),
        "sql_driver": get_env("SQL_DRIVER", "ODBC Driver 18 for SQL Server"),
        "table_name": get_env("SQL_PIPELINE_LOG_TABLE", "dbo.NoaaPipelineExecutionLog"),
    }


def persist_execution_logs(action_name, start_time, end_time, entries, execution_status):
    sql_logging_settings = get_sql_logging_settings()
    normalized_entries = []
    for entry in entries:
        normalized_entries.append(
            {
                "action_name": action_name,
                "start_time_utc": start_time.strftime("%Y-%m-%d %H:%M:%S"),
                "end_time_utc": end_time.strftime("%Y-%m-%d %H:%M:%S"),
                "source_file_name": entry.get("source_file_name"),
                "row_count_before_transform": entry.get("row_count_before_transform"),
                "row_count_after_transform": entry.get("row_count_after_transform"),
                "rows_inserted": entry.get("rows_inserted"),
                "execution_status": execution_status,
                "execution_message": entry["execution_message"],
            }
        )

    write_pipeline_execution_logs(
        sql_server=sql_logging_settings["sql_server"],
        sql_database=sql_logging_settings["sql_database"],
        sql_username=sql_logging_settings["sql_username"],
        sql_password=sql_logging_settings["sql_password"],
        sql_driver=sql_logging_settings["sql_driver"],
        table_name=sql_logging_settings["table_name"],
        entries=normalized_entries,
    )


def main():
    run_date = date.today().isoformat()
    adls_account = get_env("ADLS_ACCOUNT_NAME", required=True)
    adls_directory = build_dated_adls_directory(get_env("ADLS_DIRECTORY", required=True), run_date)
    adls_filesystem = get_env("ADLS_FILESYSTEM", "raw")
    output_dir = Path(__file__).resolve().parent / "data_samples" / "KMCO"
    output_dir.mkdir(parents=True, exist_ok=True)
    action = prompt_for_action()
    start_time = datetime.now(timezone.utc)
    action_name = None

    try:
        if action == "1":
            action_name = "ingest"
            log_entries = run_ingest(output_dir, adls_account, adls_directory, adls_filesystem)
            end_time = datetime.now(timezone.utc)
            persist_execution_logs(action_name, start_time, end_time, log_entries, "SUCCESS")
            return

        if action == "2":
            action_name = "transform"
            log_entries = run_transform(output_dir, adls_account, adls_directory)
            end_time = datetime.now(timezone.utc)
            persist_execution_logs(action_name, start_time, end_time, log_entries, "SUCCESS")
            return

        if action == "3":
            action_name = "load_sql"
            log_entries = run_load_sql(adls_account, adls_directory)
            end_time = datetime.now(timezone.utc)
            persist_execution_logs(action_name, start_time, end_time, log_entries, "SUCCESS")
            return

        raise ValueError("Invalid option. Enter 1 for ingest, 2 for transform, or 3 for load to sql.")
    except Exception:
        end_time = datetime.now(timezone.utc)
        failure_action_name = action_name or "unknown"
        failure_message = str(sys.exc_info()[1])
        try:
            persist_execution_logs(
                failure_action_name,
                start_time,
                end_time,
                [
                    {
                        "source_file_name": None,
                        "row_count_before_transform": None,
                        "row_count_after_transform": None,
                        "rows_inserted": None,
                        "execution_message": failure_message,
                    }
                ],
                "FAILED",
            )
        except Exception:
            pass
        raise


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
