#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
ENV_FILE="${REPO_ROOT}/.env"

if [[ -f "${ENV_FILE}" ]]; then
    set -a
    # shellcheck disable=SC1090
    source "${ENV_FILE}"
    set +a
fi

RESOURCE_GROUP="${1:-rg-weather-dev}"
SUBSCRIPTION_ID="${SUBSCRIPTION_ID:-$(az account show --query id --output tsv)}"
STORAGE_ACCOUNT_NAME="${STORAGE_ACCOUNT_NAME:-}"
SQL_SERVER_NAME="${SQL_SERVER_NAME:-}"
SQL_DATABASE_NAME="${SQL_DATABASE_NAME:-}"
DEPLOYMENT_PRINCIPAL_OBJECT_ID="${DEPLOYMENT_PRINCIPAL_OBJECT_ID:-}"
FORCE_DELETE="${FORCE_DELETE:-false}"

RESOURCE_GROUP_SCOPE="/subscriptions/${SUBSCRIPTION_ID}/resourceGroups/${RESOURCE_GROUP}"
STORAGE_SCOPE="${RESOURCE_GROUP_SCOPE}/providers/Microsoft.Storage/storageAccounts/${STORAGE_ACCOUNT_NAME}"

delete_role_assignment_if_present() {
    local role_name="$1"
    local scope="$2"

    if [[ -z "${DEPLOYMENT_PRINCIPAL_OBJECT_ID}" ]]; then
        return
    fi

    if az role assignment list \
        --assignee-object-id "${DEPLOYMENT_PRINCIPAL_OBJECT_ID}" \
        --role "${role_name}" \
        --scope "${scope}" \
        --query "[0].id" \
        --output tsv | grep -q .; then
        az role assignment delete \
            --assignee-object-id "${DEPLOYMENT_PRINCIPAL_OBJECT_ID}" \
            --role "${role_name}" \
            --scope "${scope}"
        echo "Deleted role assignment '${role_name}' on ${scope}"
    fi
}

delete_resource_if_present() {
    local resource_id="$1"
    local label="$2"

    if az resource show --ids "${resource_id}" --output none >/dev/null 2>&1; then
        az resource delete --ids "${resource_id}"
        echo "Deleted ${label}"
    fi
}

if ! command -v az >/dev/null 2>&1; then
    echo "Azure CLI (az) is required but was not found on PATH."
    exit 1
fi

if [[ -z "${STORAGE_ACCOUNT_NAME}" || -z "${SQL_SERVER_NAME}" || -z "${SQL_DATABASE_NAME}" ]]; then
    echo "Missing required infrastructure names."
    echo "Set STORAGE_ACCOUNT_NAME, SQL_SERVER_NAME, and SQL_DATABASE_NAME in .env or your environment."
    exit 1
fi

echo "This will delete the Azure resources created by main.bicep in resource group: ${RESOURCE_GROUP}"
echo "- Storage account: ${STORAGE_ACCOUNT_NAME}"
echo "- SQL server: ${SQL_SERVER_NAME}"
echo "- SQL database: ${SQL_DATABASE_NAME}"
if [[ -n "${DEPLOYMENT_PRINCIPAL_OBJECT_ID}" ]]; then
    echo "- Role assignments for principal: ${DEPLOYMENT_PRINCIPAL_OBJECT_ID}"
else
    echo "- Role assignments: skipped unless DEPLOYMENT_PRINCIPAL_OBJECT_ID is set"
fi

if [[ "${FORCE_DELETE}" != "true" ]]; then
    read -r -p "Type DELETE to continue: " confirmation
    if [[ "${confirmation}" != "DELETE" ]]; then
        echo "Cleanup cancelled."
        exit 1
    fi
fi

delete_role_assignment_if_present "Storage Blob Data Contributor" "${STORAGE_SCOPE}"
delete_role_assignment_if_present "User Access Administrator" "${RESOURCE_GROUP_SCOPE}"
delete_role_assignment_if_present "Contributor" "${RESOURCE_GROUP_SCOPE}"

delete_resource_if_present \
    "${RESOURCE_GROUP_SCOPE}/providers/Microsoft.Sql/servers/${SQL_SERVER_NAME}/databases/${SQL_DATABASE_NAME}" \
    "SQL database ${SQL_DATABASE_NAME}"

delete_resource_if_present \
    "${RESOURCE_GROUP_SCOPE}/providers/Microsoft.Sql/servers/${SQL_SERVER_NAME}/firewallRules/AllowAzureServices" \
    "SQL firewall rule AllowAzureServices"

delete_resource_if_present \
    "${RESOURCE_GROUP_SCOPE}/providers/Microsoft.Sql/servers/${SQL_SERVER_NAME}" \
    "SQL server ${SQL_SERVER_NAME}"

delete_resource_if_present \
    "${RESOURCE_GROUP_SCOPE}/providers/Microsoft.Storage/storageAccounts/${STORAGE_ACCOUNT_NAME}" \
    "storage account ${STORAGE_ACCOUNT_NAME}"

echo "Cleanup completed for Bicep-managed resources in ${RESOURCE_GROUP}"
