#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
ENV_FILE="${REPO_ROOT}/.env"
RESOURCE_GROUP="${1:-rg-weather-dev}"
LOCATION="${LOCATION:-westus2}"
TEMPLATE_FILE="${SCRIPT_DIR}/main.bicep"
PARAMETERS_FILE="${SCRIPT_DIR}/main.parameters.json"
SQL_BOOTSTRAP_ADMIN_LOGIN="${SQL_BOOTSTRAP_ADMIN_LOGIN:-sqlbootstrapadmin}"

if ! command -v az >/dev/null 2>&1; then
    echo "Azure CLI (az) is required but was not found on PATH."
    exit 1
fi

if [[ ! -f "${TEMPLATE_FILE}" ]]; then
    echo "Template file not found: ${TEMPLATE_FILE}"
    exit 1
fi

if [[ ! -f "${PARAMETERS_FILE}" ]]; then
    echo "Parameters file not found: ${PARAMETERS_FILE}"
    exit 1
fi

if [[ -f "${ENV_FILE}" ]]; then
    set -a
    # shellcheck disable=SC1090
    source "${ENV_FILE}"
    set +a
fi

STORAGE_ACCOUNT_NAME="${STORAGE_ACCOUNT_NAME:-}"
SQL_SERVER_NAME="${SQL_SERVER_NAME:-}"
SQL_DATABASE_NAME="${SQL_DATABASE_NAME:-}"

generate_sql_bootstrap_password() {
    printf 'A9!%s' "$(LC_ALL=C tr -dc 'A-Za-z0-9' </dev/urandom | head -c 24)"
}

SIGNED_IN_USER_ID=""
SIGNED_IN_USER_LOGIN=""
if az ad signed-in-user show --output none >/dev/null 2>&1; then
    SIGNED_IN_USER_ID="$(
        az ad signed-in-user show \
            --query id \
            --output tsv
    )"

    SIGNED_IN_USER_LOGIN="$(
        az ad signed-in-user show \
            --query userPrincipalName \
            --output tsv
    )"
fi

SIGNED_IN_TENANT_ID="$(
    az account show \
        --query tenantId \
        --output tsv
)"

DEPLOYMENT_PRINCIPAL_OBJECT_ID="${DEPLOYMENT_PRINCIPAL_OBJECT_ID:-${SIGNED_IN_USER_ID}}"
DEPLOYMENT_PRINCIPAL_TYPE="${DEPLOYMENT_PRINCIPAL_TYPE:-User}"
SQL_ENTRA_ADMIN_OBJECT_ID="${SQL_ENTRA_ADMIN_OBJECT_ID:-${SIGNED_IN_USER_ID}}"
SQL_ENTRA_ADMIN_LOGIN="${SQL_ENTRA_ADMIN_LOGIN:-${SIGNED_IN_USER_LOGIN}}"
SQL_ENTRA_ADMIN_TENANT_ID="${SQL_ENTRA_ADMIN_TENANT_ID:-${SIGNED_IN_TENANT_ID}}"
SQL_BOOTSTRAP_ADMIN_PASSWORD="${SQL_BOOTSTRAP_ADMIN_PASSWORD:-$(generate_sql_bootstrap_password)}"

if [[ -z "${SQL_ENTRA_ADMIN_LOGIN}" || -z "${SQL_ENTRA_ADMIN_OBJECT_ID}" || -z "${SQL_ENTRA_ADMIN_TENANT_ID}" ]]; then
    echo "Unable to resolve the Microsoft Entra SQL admin details for this deployment."
    echo "Set SQL_ENTRA_ADMIN_LOGIN, SQL_ENTRA_ADMIN_OBJECT_ID, and SQL_ENTRA_ADMIN_TENANT_ID explicitly if needed."
    exit 1
fi

if [[ -z "${STORAGE_ACCOUNT_NAME}" || -z "${SQL_SERVER_NAME}" || -z "${SQL_DATABASE_NAME}" ]]; then
    echo "Missing required infrastructure names."
    echo "Set STORAGE_ACCOUNT_NAME, SQL_SERVER_NAME, and SQL_DATABASE_NAME in .env or your environment."
    exit 1
fi

echo "Using existing resource group: ${RESOURCE_GROUP}"

echo "Deploying Azure infrastructure from ${TEMPLATE_FILE}"
az deployment group create \
    --resource-group "${RESOURCE_GROUP}" \
    --template-file "${TEMPLATE_FILE}" \
    --parameters @"${PARAMETERS_FILE}" \
    --parameters \
        location="${LOCATION}" \
        storageAccountName="${STORAGE_ACCOUNT_NAME}" \
        sqlServerName="${SQL_SERVER_NAME}" \
        sqlDatabaseName="${SQL_DATABASE_NAME}" \
        sqlAdminLogin="${SQL_BOOTSTRAP_ADMIN_LOGIN}" \
        sqlAdminPassword="${SQL_BOOTSTRAP_ADMIN_PASSWORD}" \
        sqlEntraAdminLogin="${SQL_ENTRA_ADMIN_LOGIN}" \
        sqlEntraAdminObjectId="${SQL_ENTRA_ADMIN_OBJECT_ID}" \
        sqlEntraAdminTenantId="${SQL_ENTRA_ADMIN_TENANT_ID}" \
        deploymentPrincipalObjectId="${DEPLOYMENT_PRINCIPAL_OBJECT_ID}" \
        deploymentPrincipalType="${DEPLOYMENT_PRINCIPAL_TYPE}" \
    --output table

echo "Deployment completed."
echo "Microsoft Entra SQL admin: ${SQL_ENTRA_ADMIN_LOGIN}"
echo "Deployment principal with resource access: ${DEPLOYMENT_PRINCIPAL_OBJECT_ID}"
