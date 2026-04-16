import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

from src2.config import build_dated_adls_directory, get_env
from src2.ingest import fetch_noaa_observation, upload_noaa_observation
from src2.load_sql import load_processed_files_to_sql
from src2.transform import curate_pending_noaa_observations


def build_output_filename(payload):
    observed_at = payload.get("properties", {}).get("timestamp")
    if observed_at:
        timestamp = datetime.fromisoformat(observed_at.replace("Z", "+00:00"))
    else:
        timestamp = datetime.now(timezone.utc)
    return f"kmco_latest_observation_{timestamp.strftime('%Y%m%dT%H%M%SZ')}.json"


def run_ingest(run_date, output_dir, adls_account, adls_directory, adls_filesystem):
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
        return

    for result in results:
        print(f"Read raw NOAA observation from {result['raw_file_path']}")
        print(f"Wrote curated NOAA observation to {result['local_output_path']}")
        print(f"Uploaded curated NOAA observation to {result['processed_url']}")
        print(f"Archived raw NOAA observation to {result['archive_url']}")
        print(f"Curated row count: {result['row_count']}")

    print(f"Processed {len(results)} raw NOAA file(s).")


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
        return

    for result in results:
        print(f"Loaded processed NOAA file from {result['file_path']}")
        print(f"Records in file: {result['record_count']}")
        print(f"New rows inserted: {result['inserted_count']}")

    print(f"Checked {len(results)} processed NOAA file(s) for SQL load.")


def prompt_for_action():
    print("Choose an action:")
    print("1 - ingest")
    print("2 - transform")
    print("3 - load to sql")
    return input("Enter 1, 2, or 3: ").strip()


def main():
    run_date = date.today().isoformat()
    adls_account = get_env("ADLS_ACCOUNT_NAME", required=True)
    adls_directory = build_dated_adls_directory(get_env("ADLS_DIRECTORY", required=True), run_date)
    adls_filesystem = get_env("ADLS_FILESYSTEM", "raw")
    output_dir = Path(__file__).resolve().parent / "data_samples" / "KMCO"
    output_dir.mkdir(parents=True, exist_ok=True)
    action = prompt_for_action()

    if action == "1":
        run_ingest(run_date, output_dir, adls_account, adls_directory, adls_filesystem)
        return

    if action == "2":
        run_transform(output_dir, adls_account, adls_directory)
        return

    if action == "3":
        run_load_sql(adls_account, adls_directory)
        return

    raise ValueError("Invalid option. Enter 1 for ingest, 2 for transform, or 3 for load to sql.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
