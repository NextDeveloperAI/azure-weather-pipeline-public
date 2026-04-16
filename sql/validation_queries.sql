-- Validation queries for dbo.NoaaObservationsCurated

-- Row count
SELECT COUNT(*) AS TotalRows
FROM dbo.NoaaObservationsCurated;


-- Duplicate ObservationId values
SELECT
    ObservationId,
    COUNT(*) AS DuplicateCount
FROM dbo.NoaaObservationsCurated
GROUP BY ObservationId
HAVING COUNT(*) > 1
ORDER BY DuplicateCount DESC, ObservationId;


-- Nulls in required columns
SELECT *
FROM dbo.NoaaObservationsCurated
WHERE ObservationId IS NULL
   OR ObservationTimestamp IS NULL;


-- Latest ingestion timestamp
SELECT MAX(RecordCreatedAtUtc) AS LatestIngestionTimestampUtc
FROM dbo.NoaaObservationsCurated;
