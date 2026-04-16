#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RESOURCE_GROUP="${1:-rg-weather-dev}"
LOCATION="${LOCATION:-westus2}"
TEMPLATE_FILE="${SCRIPT_DIR}/main.bicep"
PARAMETERS_FILE="${SCRIPT_DIR}/main.parameters.json"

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

echo "Creating or updating resource group: ${RESOURCE_GROUP}"
az group create \
    --name "${RESOURCE_GROUP}" \
    --location "${LOCATION}" \
    --output table

echo "Deploying Azure infrastructure from ${TEMPLATE_FILE}"
az deployment group create \
    --resource-group "${RESOURCE_GROUP}" \
    --template-file "${TEMPLATE_FILE}" \
    --parameters @"${PARAMETERS_FILE}" \
    --output table

STORAGE_ACCOUNT_NAME="$(
    az deployment group show \
        --resource-group "${RESOURCE_GROUP}" \
        --name main \
        --query "properties.parameters.storageAccountName.value" \
        --output tsv
)"

SIGNED_IN_USER_ID="$(
    az ad signed-in-user show \
        --query id \
        --output tsv
)"

STORAGE_SCOPE="/subscriptions/$(az account show --query id --output tsv)/resourceGroups/${RESOURCE_GROUP}/providers/Microsoft.Storage/storageAccounts/${STORAGE_ACCOUNT_NAME}"

echo "Granting Storage Blob Data Contributor to signed-in user on ${STORAGE_ACCOUNT_NAME}"
az role assignment create \
    --assignee-object-id "${SIGNED_IN_USER_ID}" \
    --assignee-principal-type User \
    --role "Storage Blob Data Contributor" \
    --scope "${STORAGE_SCOPE}" \
    --output table
