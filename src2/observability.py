from src2.load_sql import connect_to_sql


CREATE_PIPELINE_EXECUTION_LOG_TABLE_SQL = """
IF OBJECT_ID(N'{table_name}', N'U') IS NULL
BEGIN
    CREATE TABLE {table_name} (
        Id INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
        ActionName NVARCHAR(50) NOT NULL,
        StartTimeUtc DATETIME2(0) NOT NULL,
        EndTimeUtc DATETIME2(0) NOT NULL,
        SourceFileName NVARCHAR(512) NULL,
        RowCountBeforeTransform INT NULL,
        RowCountAfterTransform INT NULL,
        RowsInserted INT NULL,
        ExecutionStatus NVARCHAR(20) NOT NULL,
        ExecutionMessage NVARCHAR(1000) NOT NULL,
        RecordCreatedAtUtc DATETIME2(0) NOT NULL CONSTRAINT DF_PipelineExecutionLog_RecordCreatedAtUtc DEFAULT SYSUTCDATETIME()
    );
END
"""


INSERT_PIPELINE_EXECUTION_LOG_SQL = """
INSERT INTO {table_name} (
    ActionName,
    StartTimeUtc,
    EndTimeUtc,
    SourceFileName,
    RowCountBeforeTransform,
    RowCountAfterTransform,
    RowsInserted,
    ExecutionStatus,
    ExecutionMessage
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
"""


def ensure_pipeline_execution_log_table(cursor, table_name):
    cursor.execute(CREATE_PIPELINE_EXECUTION_LOG_TABLE_SQL.format(table_name=table_name))
    cursor.commit()


def insert_pipeline_execution_log(cursor, table_name, entry):
    cursor.execute(
        INSERT_PIPELINE_EXECUTION_LOG_SQL.format(table_name=table_name),
        entry["action_name"],
        entry["start_time_utc"],
        entry["end_time_utc"],
        entry.get("source_file_name"),
        entry.get("row_count_before_transform"),
        entry.get("row_count_after_transform"),
        entry.get("rows_inserted"),
        entry["execution_status"],
        entry["execution_message"],
    )


def write_pipeline_execution_logs(
    sql_server,
    sql_database,
    sql_username,
    sql_password,
    sql_driver,
    table_name,
    entries,
):
    if not entries:
        return

    conn = connect_to_sql(sql_server, sql_database, sql_username, sql_password, sql_driver)
    cursor = conn.cursor()
    ensure_pipeline_execution_log_table(cursor, table_name)

    for entry in entries:
        insert_pipeline_execution_log(cursor, table_name, entry)

    cursor.commit()
    conn.close()
