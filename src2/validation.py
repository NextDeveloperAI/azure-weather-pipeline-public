def run_validation_checks(cursor, table_name):
    metrics = {
        "table_name": table_name,
        "total_rows": _fetch_scalar(cursor, f"SELECT COUNT(*) FROM {table_name}"),
        "duplicate_observation_ids": _fetch_scalar(
            cursor,
            f"""
SELECT COUNT(*)
FROM (
    SELECT ObservationId
    FROM {table_name}
    GROUP BY ObservationId
    HAVING COUNT(*) > 1
) AS duplicates
""",
        ),
        "null_required_rows": _fetch_scalar(
            cursor,
            f"""
SELECT COUNT(*)
FROM {table_name}
WHERE ObservationId IS NULL
   OR ObservationTimestamp IS NULL
""",
        ),
        "latest_ingestion_timestamp_utc": _fetch_scalar(
            cursor,
            f"SELECT MAX(RecordCreatedAtUtc) FROM {table_name}",
        ),
    }
    return metrics


def _fetch_scalar(cursor, query):
    cursor.execute(query)
    row = cursor.fetchone()
    if row is None:
        return None
    return row[0]
