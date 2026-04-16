# Azure Infrastructure

This folder contains the infrastructure assets for the Azure NOAA weather pipeline.

## Files

- `main.bicep` — declarative infrastructure template for the Azure resources
- `main.parameters.json` — parameter values for the Bicep deployment
- `azure-pipelines.yml` — Azure DevOps pipeline that creates the same resources without calling the Bicep file
- `cleanup.sh` — deletes the target resource group, which removes all resources inside it

## Resources Created

The pipeline and Bicep define the same core resources:

- Resource group: `rg-weather-dev`
- Storage account: `stweatherdev2026`
- ADLS Gen2 containers:
  - `raw`
  - `processed`
  - `archive`
- SQL server: `sqlweatherdev2026`
- SQL database: `sqldb-weather-dev`
- SQL firewall rule: `AllowAzureServices`

## Azure DevOps Pipeline

File:

- `azure-pipelines.yml`

This pipeline creates the infrastructure directly with Azure CLI tasks. It does not reference `main.bicep`.

### Required Azure DevOps Setup

You need:

- An Azure service connection named `AzureServiceConnection`
- A secret pipeline variable named `sqlAdminPassword`

### Default Variables

The pipeline currently uses these defaults:

- `resourceGroupName=rg-weather-dev`
- `location=westus2`
- `storageAccountName=stweatherdev2026`
- `sqlServerName=sqlweatherdev2026`
- `sqlAdminLogin=sqladminuser`
- `sqlDatabaseName=sqldb-weather-dev`

You can change those values in `azure-pipelines.yml` if needed.

## Deploy With Bicep

From this folder, you can still deploy with Bicep if you prefer:

```bash
az group create \
  --name rg-weather-dev \
  --location westus2

az deployment group create \
  --resource-group rg-weather-dev \
  --template-file main.bicep \
  --parameters @main.parameters.json
```

## Cleanup

To delete the current resource group and everything inside it:

```bash
./cleanup.sh
```

To delete a different resource group:

```bash
./cleanup.sh some-other-resource-group
```

The script asks for confirmation before submitting the delete request.
