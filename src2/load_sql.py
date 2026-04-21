import struct

from src2.config import get_azure_credential
from src2.ingest import list_adls_files, read_json_from_adls


SQL_ACCESS_TOKEN_SCOPE = "https://database.windows.net/.default"
SQL_COPT_SS_ACCESS_TOKEN = 1256


def _build_sql_access_token():
    token = get_azure_credential().get_token(SQL_ACCESS_TOKEN_SCOPE).token
    encoded_token = token.encode("utf-16-le")
    return struct.pack(f"<I{len(encoded_token)}s", len(encoded_token), encoded_token)


def connect_to_sql(server, database, driver):
    if not all([server, database, driver]):
        raise ValueError("SQL connection settings are incomplete.")

    import pyodbc

    conn_str = (
        f"DRIVER={{{driver}}};"
        f"SERVER={server};"
        f"DATABASE={database};"
        "Encrypt=yes;"
        "TrustServerCertificate=no;"
    )
    return pyodbc.connect(
        conn_str,
        attrs_before={SQL_COPT_SS_ACCESS_TOKEN: _build_sql_access_token()},
        autocommit=False,
    )


CREATE_TABLE_SQL = """
IF OBJECT_ID(N'{table_name}', N'U') IS NULL
BEGIN
    CREATE TABLE {table_name} (
        Id INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
        ObservationId NVARCHAR(300) NOT NULL,
        ObservationType NVARCHAR(50) NULL,
        StationId NVARCHAR(50) NULL,
        StationName NVARCHAR(200) NULL,
        StationUrl NVARCHAR(300) NULL,
        ObservationTimestamp DATETIME2(0) NOT NULL,
        Description NVARCHAR(200) NULL,
        IconUrl NVARCHAR(300) NULL,
        RawMessage NVARCHAR(MAX) NULL,
        Latitude FLOAT NULL,
        Longitude FLOAT NULL,
        ElevationM FLOAT NULL,
        TemperatureC FLOAT NULL,
        DewpointC FLOAT NULL,
        WindDirectionDegrees FLOAT NULL,
        WindSpeedKmh FLOAT NULL,
        WindGustKmh FLOAT NULL,
        BarometricPressurePa FLOAT NULL,
        SeaLevelPressurePa FLOAT NULL,
        VisibilityM FLOAT NULL,
        MaxTemperatureLast24HoursC FLOAT NULL,
        MinTemperatureLast24HoursC FLOAT NULL,
        PrecipitationLast3HoursMm FLOAT NULL,
        RelativeHumidityPct FLOAT NULL,
        WindChillC FLOAT NULL,
        HeatIndexC FLOAT NULL,
        CloudLayers NVARCHAR(MAX) NULL,
        RecordCreatedAtUtc DATETIME2(0) NOT NULL CONSTRAINT DF_{constraint_suffix}_RecordCreatedAtUtc DEFAULT SYSUTCDATETIME(),
        CONSTRAINT UQ_{constraint_suffix}_ObservationId UNIQUE (ObservationId)
    );
END
"""


INSERT_SQL = """
INSERT INTO {table_name} (
    ObservationId,
    ObservationType,
    StationId,
    StationName,
    StationUrl,
    ObservationTimestamp,
    Description,
    IconUrl,
    RawMessage,
    Latitude,
    Longitude,
    ElevationM,
    TemperatureC,
    DewpointC,
    WindDirectionDegrees,
    WindSpeedKmh,
    WindGustKmh,
    BarometricPressurePa,
    SeaLevelPressurePa,
    VisibilityM,
    MaxTemperatureLast24HoursC,
    MinTemperatureLast24HoursC,
    PrecipitationLast3HoursMm,
    RelativeHumidityPct,
    WindChillC,
    HeatIndexC,
    CloudLayers
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
"""


def ensure_noaa_sql_table(cursor, table_name):
    constraint_suffix = table_name.replace(".", "_").replace("[", "").replace("]", "")
    cursor.execute(CREATE_TABLE_SQL.format(table_name=table_name, constraint_suffix=constraint_suffix))
    cursor.commit()


def list_processed_files(account_name, directory, filesystem="processed"):
    return sorted(list_adls_files(account_name, filesystem, directory))


def record_exists(cursor, table_name, observation_id):
    cursor.execute(f"SELECT 1 FROM {table_name} WHERE ObservationId = ?", observation_id)
    return cursor.fetchone() is not None


def insert_noaa_record(cursor, table_name, record):
    cursor.execute(
        INSERT_SQL.format(table_name=table_name),
        record["observation_id"],
        record.get("observation_type"),
        record.get("station_id"),
        record.get("station_name"),
        record.get("station_url"),
        record.get("observation_timestamp"),
        record.get("description"),
        record.get("icon_url"),
        record.get("raw_message"),
        record.get("latitude"),
        record.get("longitude"),
        record.get("elevation_m"),
        record.get("temperature_c"),
        record.get("dewpoint_c"),
        record.get("wind_direction_degrees"),
        record.get("wind_speed_kmh"),
        record.get("wind_gust_kmh"),
        record.get("barometric_pressure_pa"),
        record.get("sea_level_pressure_pa"),
        record.get("visibility_m"),
        record.get("max_temperature_last_24_hours_c"),
        record.get("min_temperature_last_24_hours_c"),
        record.get("precipitation_last_3_hours_mm"),
        record.get("relative_humidity_pct"),
        record.get("wind_chill_c"),
        record.get("heat_index_c"),
        record.get("cloud_layers"),
    )


def load_processed_file(cursor, table_name, account_name, filesystem, file_path):
    payload = read_json_from_adls(account_name, filesystem, file_path)
    records = payload if isinstance(payload, list) else [payload]

    inserted_count = 0
    for record in records:
        if record_exists(cursor, table_name, record["observation_id"]):
            continue
        insert_noaa_record(cursor, table_name, record)
        inserted_count += 1

    cursor.commit()
    return inserted_count, len(records)


def load_processed_files_to_sql(
    account_name,
    directory,
    sql_server,
    sql_database,
    sql_driver,
    table_name,
    filesystem="processed",
):
    processed_files = list_processed_files(account_name, directory, filesystem=filesystem)
    conn = connect_to_sql(sql_server, sql_database, sql_driver)
    cursor = conn.cursor()
    ensure_noaa_sql_table(cursor, table_name)

    results = []
    for file_path in processed_files:
        inserted_count, record_count = load_processed_file(cursor, table_name, account_name, filesystem, file_path)
        results.append(
            {
                "file_path": file_path,
                "record_count": record_count,
                "inserted_count": inserted_count,
            }
        )

    conn.close()
    return results
