IF OBJECT_ID(N'dbo.NoaaPipelineExecutionLog', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.NoaaPipelineExecutionLog (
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
        RecordCreatedAtUtc DATETIME2(0) NOT NULL CONSTRAINT DF_NoaaPipelineExecutionLog_RecordCreatedAtUtc DEFAULT SYSUTCDATETIME()
    );
END
