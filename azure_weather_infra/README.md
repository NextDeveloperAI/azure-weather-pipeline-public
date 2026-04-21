# Azure Infrastructure

This folder contains the Bicep and deployment assets for the Azure NOAA weather pipeline.

## What the deployment creates

- Resource group: `rg-weather-dev`
- Storage account: `stweatherdev2026`
- ADLS Gen2 containers:
  - `raw`
  - `processed`
  - `archive`
- Azure SQL logical server: `sqlweatherdev2026`
- Azure SQL database: `sqldb-weather-dev`
- SQL firewall rule: `AllowAzureServices`

## Authentication model

The project now uses Microsoft Entra ID for Azure SQL and Azure Storage access.

- Azure SQL is configured with a Microsoft Entra admin during deployment.
- Azure SQL is configured for Entra-only authentication.
- The Python app connects to Azure SQL with an Entra access token from `DefaultAzureCredential`.
- The deployment can grant RBAC to a target principal on the resource group and storage account if the deploying identity is already allowed to create role assignments.

Azure still requires a bootstrap SQL admin username and password at server creation time. The deploy script generates a temporary value for that control-plane requirement, then enables Entra-only authentication so SQL username/password logins are not used by the app.

## Required manual access setup

Code cannot self-grant subscription-level deployment rights if the current identity does not already have them.

Before running `deploy.sh`, a subscription administrator must do one of these:

- Grant your account `Contributor` or `Owner` on the Azure subscription
- Or pre-create `rg-weather-dev` and grant your account `Contributor` on that resource group

If the deployment should also create RBAC assignments inside the resource group, the deploying identity also needs one of these:

- `Owner`
- `User Access Administrator`

### Portal path for the admin

1. Open Azure portal.
2. Go to `Subscriptions`.
3. Open subscription `74784723-bc4f-45db-8bc6-01cd47ddf40b`.
4. Open `Access control (IAM)`.
5. Select `Add` -> `Add role assignment`.
6. Assign:
   - `Contributor` at subscription scope so you can create the resource group and deploy resources
   - `User Access Administrator` at subscription or resource-group scope if you want the deployment to create RBAC assignments too
7. Select your user `nextdeveloperai@alves1204gmail.onmicrosoft.com`.

## Local deployment

Sign in with the correct tenant:

```bash
az logout
az account clear
az login --tenant alves1204gmail.onmicrosoft.com --use-device-code
az account set --subscription 74784723-bc4f-45db-8bc6-01cd47ddf40b
```

Deploy:

```bash
./azure_weather_infra/deploy.sh
```

The script automatically:

- uses the signed-in Entra user as the Azure SQL Entra admin
- assigns the signed-in principal as the default RBAC target
- creates the storage and SQL resources from `main.bicep`

### Optional environment overrides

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

The pipeline calls `deploy.sh` and expects these variables when it cannot infer a signed-in user:

- `sqlEntraAdminLogin`
- `sqlEntraAdminObjectId`
- `sqlEntraAdminTenantId`
- `deploymentPrincipalObjectId`

## Notes

- `main.parameters.json` intentionally no longer stores a SQL password.
- The deployment grants `Storage Blob Data Contributor` on the storage account to the target principal when permissions allow it.
- The deployment can also grant `Contributor` and `User Access Administrator` on the resource group to the target principal when the deploying identity has the right to create role assignments.
