import json
import math
from pathlib import Path

import pandas as pd

from src2.ingest import list_adls_files, move_adls_json_file, read_json_from_adls, write_json_to_adls


NUMERIC_COLUMNS = {
    "latitude",
    "longitude",
    "elevation_m",
    "temperature_c",
    "dewpoint_c",
    "wind_direction_degrees",
    "wind_speed_kmh",
    "wind_gust_kmh",
    "barometric_pressure_pa",
    "sea_level_pressure_pa",
    "visibility_m",
    "max_temperature_last_24_hours_c",
    "min_temperature_last_24_hours_c",
    "precipitation_last_3_hours_mm",
    "relative_humidity_pct",
    "wind_chill_c",
    "heat_index_c",
}

STRING_COLUMNS = {
    "observation_id",
    "station_id",
    "station_name",
    "station_url",
    "observation_type",
    "description",
    "icon_url",
    "raw_message",
    "cloud_layers",
}


def read_raw_file(raw_file_path):
    return json.loads(Path(raw_file_path).read_text(encoding="utf-8"))


def flatten_noaa_observation(raw_payload):
    properties = raw_payload.get("properties", {})
    coordinates = raw_payload.get("geometry", {}).get("coordinates", [None, None])
    cloud_layers = properties.get("cloudLayers") or []

    row = {
        "observation_id": raw_payload.get("id"),
        "observation_type": raw_payload.get("type"),
        "station_id": properties.get("stationId"),
        "station_name": properties.get("stationName"),
        "station_url": properties.get("station"),
        "observation_timestamp": properties.get("timestamp"),
        "description": properties.get("textDescription"),
        "icon_url": properties.get("icon"),
        "raw_message": properties.get("rawMessage"),
        "latitude": coordinates[1] if len(coordinates) > 1 else None,
        "longitude": coordinates[0] if coordinates else None,
        "elevation_m": _nested_value(properties.get("elevation")),
        "temperature_c": _nested_value(properties.get("temperature")),
        "dewpoint_c": _nested_value(properties.get("dewpoint")),
        "wind_direction_degrees": _nested_value(properties.get("windDirection")),
        "wind_speed_kmh": _nested_value(properties.get("windSpeed")),
        "wind_gust_kmh": _nested_value(properties.get("windGust")),
        "barometric_pressure_pa": _nested_value(properties.get("barometricPressure")),
        "sea_level_pressure_pa": _nested_value(properties.get("seaLevelPressure")),
        "visibility_m": _nested_value(properties.get("visibility")),
        "max_temperature_last_24_hours_c": _nested_value(properties.get("maxTemperatureLast24Hours")),
        "min_temperature_last_24_hours_c": _nested_value(properties.get("minTemperatureLast24Hours")),
        "precipitation_last_3_hours_mm": _nested_value(properties.get("precipitationLast3Hours")),
        "relative_humidity_pct": _nested_value(properties.get("relativeHumidity")),
        "wind_chill_c": _nested_value(properties.get("windChill")),
        "heat_index_c": _nested_value(properties.get("heatIndex")),
        "cloud_layers": json.dumps(cloud_layers),
    }
    return pd.DataFrame([row])


def standardize_column_names(dataframe):
    dataframe.columns = [column.strip().lower() for column in dataframe.columns]
    return dataframe


def cast_data_types(dataframe):
    if "observation_timestamp" in dataframe.columns:
        timestamp_series = pd.to_datetime(dataframe["observation_timestamp"], errors="coerce", utc=True)
        dataframe["observation_timestamp"] = timestamp_series.dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        dataframe.loc[timestamp_series.isna(), "observation_timestamp"] = None

    for column in NUMERIC_COLUMNS.intersection(dataframe.columns):
        dataframe[column] = pd.to_numeric(dataframe[column], errors="coerce")

    for column in STRING_COLUMNS.intersection(dataframe.columns):
        dataframe[column] = dataframe[column].astype("string")

    return dataframe


def handle_nulls(dataframe):
    return dataframe.where(pd.notnull(dataframe), None)


def remove_duplicates(dataframe):
    dedupe_keys = [key for key in ("station_id", "observation_timestamp") if key in dataframe.columns]
    if dedupe_keys:
        return dataframe.drop_duplicates(subset=dedupe_keys, keep="last")
    return dataframe.drop_duplicates()


def build_curated_filename(raw_file_path, dataframe):
    source_name = Path(raw_file_path).stem.replace("latest_observation", "curated_observation")
    if "observation_timestamp" in dataframe.columns and not dataframe.empty and dataframe.iloc[0]["observation_timestamp"]:
        timestamp = dataframe.iloc[0]["observation_timestamp"].replace("-", "").replace(":", "").replace("T", "T")
        timestamp = timestamp.replace("Z", "Z")
        return f"kmco_curated_observation_{timestamp}.json"
    return f"{source_name}.json"


def write_curated_output_file(dataframe, output_dir, filename):
    output_path = Path(output_dir) / filename
    output_path.parent.mkdir(parents=True, exist_ok=True)
    records = _records_with_python_types(dataframe)
    output_path.write_text(json.dumps(records, indent=2), encoding="utf-8")
    return output_path


def upload_curated_output(account_name, directory, filename, dataframe, filesystem="processed"):
    records = _records_with_python_types(dataframe)
    return write_json_to_adls(account_name, filesystem, directory, filename, records)


def curate_noaa_observation(raw_file_path, account_name, directory, output_dir, filesystem="processed"):
    raw_payload = read_raw_file(raw_file_path)
    curated_df = flatten_noaa_observation(raw_payload)
    curated_df = standardize_column_names(curated_df)
    curated_df = cast_data_types(curated_df)
    curated_df = handle_nulls(curated_df)
    curated_df = remove_duplicates(curated_df)

    curated_filename = build_curated_filename(raw_file_path, curated_df)
    local_output_path = write_curated_output_file(curated_df, output_dir, curated_filename)
    processed_url = upload_curated_output(account_name, directory, curated_filename, curated_df, filesystem=filesystem)

    return curated_df, local_output_path, processed_url


def curate_noaa_observation_payload(raw_payload, source_name, account_name, directory, output_dir, filesystem="processed"):
    curated_df = flatten_noaa_observation(raw_payload)
    curated_df = standardize_column_names(curated_df)
    curated_df = cast_data_types(curated_df)
    curated_df = handle_nulls(curated_df)
    curated_df = remove_duplicates(curated_df)

    curated_filename = build_curated_filename(source_name, curated_df)
    local_output_path = write_curated_output_file(curated_df, output_dir, curated_filename)
    processed_url = upload_curated_output(account_name, directory, curated_filename, curated_df, filesystem=filesystem)

    return curated_df, curated_filename, local_output_path, processed_url


def get_pending_raw_adls_files(account_name, directory, filesystem="raw"):
    return sorted(list_adls_files(account_name, filesystem, directory))


def curate_pending_noaa_observations(output_dir, account_name, directory, raw_filesystem="raw", processed_filesystem="processed", archive_filesystem="archive"):
    pending_raw_files = get_pending_raw_adls_files(account_name, directory, filesystem=raw_filesystem)
    results = []

    for raw_file_path in pending_raw_files:
        raw_payload = read_json_from_adls(account_name, raw_filesystem, raw_file_path)
        raw_row_count = 1
        curated_df, curated_filename, local_output_path, processed_url = curate_noaa_observation_payload(
            raw_payload=raw_payload,
            source_name=Path(raw_file_path).name,
            account_name=account_name,
            directory=directory,
            output_dir=output_dir,
            filesystem=processed_filesystem,
        )
        archive_url = move_adls_json_file(
            account_name=account_name,
            source_filesystem=raw_filesystem,
            source_file_path=raw_file_path,
            target_filesystem=archive_filesystem,
            target_directory=directory,
        )
        results.append(
            {
                "raw_file_path": raw_file_path,
                "curated_filename": curated_filename,
                "local_output_path": local_output_path,
                "processed_url": processed_url,
                "archive_url": archive_url,
                "raw_row_count": raw_row_count,
                "row_count": len(curated_df),
            }
        )

    return results


def _nested_value(value):
    if isinstance(value, dict):
        return value.get("value")
    return value


def _records_with_python_types(dataframe):
    records = dataframe.to_dict(orient="records")
    normalized_records = []
    for record in records:
        normalized_record = {}
        for key, value in record.items():
            if hasattr(value, "item"):
                value = value.item()
            if isinstance(value, float) and math.isnan(value):
                value = None
            normalized_record[key] = value
        normalized_records.append(normalized_record)
    return normalized_records
