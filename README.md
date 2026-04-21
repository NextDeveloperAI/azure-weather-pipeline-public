# Azure NOAA Weather Pipeline

This repository contains a Python pipeline that:

- pulls the latest NOAA weather observation for station `KMCO`
- stores raw JSON payloads in Azure Data Lake Storage Gen2
- transforms raw weather data into curated rows
- loads curated rows into Azure SQL Database
- logs pipeline execution details into Azure SQL

## Authentication

The project uses Microsoft Entra ID for Azure access.

- Azure Storage access uses Azure SDK credentials from `DefaultAzureCredential`
- Azure SQL access uses Microsoft Entra access tokens with ODBC Driver 18
- Local development works best with Azure CLI sign-in

Sign in locally with:

```bash
az logout
az account clear
az login --tenant alves1204gmail.onmicrosoft.com --use-device-code
az account set --subscription 74784723-bc4f-45db-8bc6-01cd47ddf40b
```

## Project structure

- `src2/config.py` - environment loading and Azure credential helpers
- `src2/ingest.py` - NOAA ingestion and ADLS raw JSON upload
- `src2/transform.py` - raw NOAA payload transformation into curated rows
- `src2/load_sql.py` - Azure SQL token-based connection, table creation, and inserts
- `src2/observability.py` - Azure SQL execution log writes
- `azure_noaa_pipeline.py` - interactive entrypoint for ingest, transform, and SQL load
- `main.py` - end-to-end local orchestration entrypoint
- `azure_weather_infra/` - Bicep, deployment script, and Azure DevOps pipeline

## Infrastructure

Infrastructure deployment lives in `azure_weather_infra/`.

The deployment configures:

- ADLS Gen2 storage account `stweatherdev2026`
- Azure SQL logical server `sqlweatherdev2026.database.windows.net`
- Azure SQL database `sqldb-weather-dev`
- Microsoft Entra admin for Azure SQL
- Entra-only authentication for Azure SQL

Read `azure_weather_infra/README.md` for the required RBAC bootstrap step in the Azure subscription before deployment.

## Environment variables

Required for the app:

- `ADLS_ACCOUNT_NAME`
- `ADLS_DIRECTORY`
- `SQL_SERVER`
- `SQL_DATABASE`

Optional:

- `ADLS_FILESYSTEM`
- `SQL_DRIVER`
- `SQL_NOAA_TABLE`
- `SQL_PIPELINE_LOG_TABLE`
- `AZURE_CLIENT_ID`
- `AZURE_CLIENT_SECRET`
- `AZURE_TENANT_ID`

When `AZURE_CLIENT_ID`, `AZURE_CLIENT_SECRET`, and `AZURE_TENANT_ID` are not set, the app falls back to `DefaultAzureCredential`, which works with your Azure CLI sign-in during local development.

## Setup

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

Create a `.env` file with values similar to:

```dotenv
NOAA_WEATHER_ORLANDO_API_URL=https://api.weather.gov/stations/KMCO/observations/latest
ADLS_ACCOUNT_NAME=stweatherdev2026
ADLS_DIRECTORY=weatherapi
ADLS_FILESYSTEM=raw
SQL_SERVER=sqlweatherdev2026.database.windows.net
SQL_DATABASE=sqldb-weather-dev
SQL_DRIVER=ODBC Driver 18 for SQL Server
SQL_NOAA_TABLE=dbo.NoaaObservationsCurated
SQL_PIPELINE_LOG_TABLE=dbo.NoaaPipelineExecutionLog
```

Do not set `SQL_USERNAME` or `SQL_PASSWORD`. The app now authenticates to Azure SQL with Microsoft Entra ID.

## Run

Interactive pipeline:

```bash
python azure_noaa_pipeline.py
```

End-to-end local orchestration:

```bash
python main.py
```
