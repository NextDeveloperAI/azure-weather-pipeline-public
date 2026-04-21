# Azure Infrastructure

This folder contains the Bicep and deployment assets for the Azure NOAA weather pipeline.

## What the deployment creates

The deployment creates resources named by these `.env` values:

- `RESOURCE_GROUP_NAME`
- `STORAGE_ACCOUNT_NAME`
- `SQL_SERVER_NAME`
- `SQL_DATABASE_NAME`

It also creates:

- ADLS Gen2 containers `raw`, `processed`, and `archive`
- SQL firewall rule `AllowAzureServices`

## Authentication model

The project uses Microsoft Entra ID for Azure SQL and Azure Storage access.

- Azure SQL is configured with a Microsoft Entra admin during deployment.
- Azure SQL is configured for Entra-only authentication.
- The Python app connects to Azure SQL with an Entra access token from `DefaultAzureCredential`.
- The deployment can grant RBAC to a target principal on the resource group and storage account if the deploying identity is already allowed to create role assignments.

Azure still requires a bootstrap SQL admin username and password at server creation time. The deploy script generates a temporary value for that control-plane requirement, then enables Entra-only authentication so SQL username/password logins are not used by the app.

## Required manual access setup

Code cannot self-grant subscription-level deployment rights if the current identity does not already have them.

Before running `deploy.sh`, a subscription administrator must grant either:

- `Contributor` or `Owner` on the Azure subscription
- Or `Contributor` on the target resource group if it already exists

If the deployment should also create RBAC assignments inside the resource group, the deploying identity also needs one of these:

- `Owner`
- `User Access Administrator`

Use values from `.env` when assigning access:

- `AZURE_SUBSCRIPTION_ID`
- `RESOURCE_GROUP_NAME`
- `SQL_ENTRA_ADMIN_LOGIN`

## Local deployment

Sign in with values from `.env`:

```bash
az logout
az account clear
az login --tenant "$AZURE_TENANT_DOMAIN" --use-device-code
az account set --subscription "$AZURE_SUBSCRIPTION_ID"
```

Deploy:

```bash
./azure_weather_infra/deploy.sh "$RESOURCE_GROUP_NAME"
```

The script automatically:

- reads infrastructure names from `.env`
- uses the signed-in Entra user as the Azure SQL Entra admin unless you override it
- assigns the signed-in principal as the default RBAC target
- creates the storage and SQL resources from `main.bicep`

## Optional environment overrides

Use these when you want to deploy for a different admin principal or from a service principal in CI:

- `LOCATION`
- `SQL_ENTRA_ADMIN_LOGIN`
- `SQL_ENTRA_ADMIN_OBJECT_ID`
- `SQL_ENTRA_ADMIN_TENANT_ID`
- `DEPLOYMENT_PRINCIPAL_OBJECT_ID`
- `DEPLOYMENT_PRINCIPAL_TYPE`
- `SQL_BOOTSTRAP_ADMIN_LOGIN`

## Azure DevOps pipeline

File:

- `azure-pipelines.yml`

The pipeline expects environment-specific values to come from pipeline variables or variable groups, not from tracked defaults.

## Notes

- `main.parameters.json` intentionally contains placeholders only.
- `deploy.sh` and `cleanup.sh` read resource names from `.env`.
- `.env` is gitignored and should remain local-only.
