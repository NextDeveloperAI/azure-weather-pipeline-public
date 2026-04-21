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

Sign in locally with values from `.env`:

```bash
az logout
az account clear
az login --tenant "$AZURE_TENANT_DOMAIN" --use-device-code
az account set --subscription "$AZURE_SUBSCRIPTION_ID"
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

The deployment configures resources named by these `.env` values:

- `STORAGE_ACCOUNT_NAME`
- `SQL_SERVER_NAME`
- `SQL_DATABASE_NAME`
- `RESOURCE_GROUP_NAME`

Read `azure_weather_infra/README.md` for the required RBAC bootstrap step in the Azure subscription before deployment.

## Environment variables

Copy `.env.example` to `.env` and fill in your environment-specific values.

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

Your `.env` should define values similar to:

```dotenv
AZURE_TENANT_DOMAIN=<your-tenant-domain>
AZURE_SUBSCRIPTION_ID=<your-subscription-id>
RESOURCE_GROUP_NAME=<your-resource-group-name>
STORAGE_ACCOUNT_NAME=<your-storage-account-name>
SQL_SERVER_NAME=<your-sql-server-name>
SQL_DATABASE_NAME=<your-sql-database-name>
ADLS_ACCOUNT_NAME=<your-storage-account-name>
ADLS_DIRECTORY=<your-adls-directory>
SQL_SERVER=<your-sql-server-fqdn>
SQL_DATABASE=<your-sql-database-name>
```

Do not commit `.env`.

## Run

Interactive pipeline:

```bash
python azure_noaa_pipeline.py
```

End-to-end local orchestration:

```bash
python main.py
```
