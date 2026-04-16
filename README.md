# Azure NOAA Weather Pipeline

This repository contains a Python app that:

- Pulls the latest NOAA weather observation for station `KMCO`
- Uses `https://api.weather.gov/stations/KMCO/observations/latest`

- Stores raw JSON payloads in Azure Data Lake Storage Gen2 (ADLS)

- Transforms raw weather data into curated NOAA observation rows

- Loads curated rows into Azure SQL Database for reporting

## What this app does

- Calls the NOAA latest-observation endpoint for Orlando International Airport (`KMCO`)
- Writes raw JSON files into ADLS under a configurable dated directory
- Flattens the NOAA payload into curated observation records
- Inserts new curated rows into an Azure SQL table

## Project structure

- `src2/config.py` — environment and Azure credential helpers
- `src2/ingest.py` — NOAA ingestion and ADLS raw JSON upload
- `src2/transform.py` — raw NOAA payload transformation into curated rows
- `src2/load_sql.py` — Azure SQL connection, table creation, and insert logic
- `azure_noaa_pipeline.py` — interactive entrypoint for ingest, transform, and SQL load
- `sql/create_noaa_observations_table.sql` — SQL definition for the NOAA table
- `data_samples/` — sample input/output JSON files for testing
- `docs/` — documentation and architecture notes

## Infrastructure

The Azure infrastructure has been deployed using Bicep templates in the `azure_weather_infra/` directory:

- **Storage Account**: `stweatherdev2026` (ADLS Gen2 enabled)
  - Containers: `raw`, `processed`, `archive`
  - **Directory Structure**: `weatherapi/2026/04/14` (created for today's date)
- **SQL Server**: `sqlweatherdev2026.database.windows.net`
  - **Database**: `sqldb-weather-dev`
  - **Admin**: `sqladminuser` / `Tesla_Coffee_123!`

## Directory Creation Commands

To create dated directories in ADLS (using storage account key):

```bash
# Get storage account key
KEY=$(az storage account keys list --account-name stweatherdev2026 --query "[0].value" -o tsv)

# Create directories for today's date
az storage fs directory create --file-system raw --name weatherapi/2026/04/14 --account-name stweatherdev2026 --account-key "$KEY"
az storage fs directory create --file-system processed --name weatherapi/2026/04/14 --account-name stweatherdev2026 --account-key "$KEY"
az storage fs directory create --file-system archive --name weatherapi/2026/04/14 --account-name stweatherdev2026 --account-key "$KEY"
```

## Setup

1. Make sure the repo has a `.env` file with the required settings.

2. Install Python dependencies:

```bash
python -m pip install -r requirements.txt
```

## Run

```bash
python azure_noaa_pipeline.py
```

The app prompts for one of these actions:

- `1` ingest the latest NOAA observation
- `2` transform pending raw ADLS files into curated output
- `3` load processed NOAA files into Azure SQL

## Notes

- The app supports Azure authentication using environment-based credentials via `azure-identity`.
- Raw JSON is persisted to ADLS and the transformed summary is loaded into Azure SQL.
- `.gitignore` already excludes `__pycache__`, `.env`, and common local artifacts.

## Git Ignore

The repo now includes a `.gitignore` file configured for Python, VS Code, and Azure local settings.
