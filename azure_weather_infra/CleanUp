#!/usr/bin/env bash

set -euo pipefail

RESOURCE_GROUP="${1:-rg-weather-dev}"
FORCE_DELETE="${FORCE_DELETE:-false}"

echo "This will delete the Azure resource group: ${RESOURCE_GROUP}"
echo "All resources inside that group will be removed."

if [[ "${FORCE_DELETE}" != "true" ]]; then
    read -r -p "Type DELETE to continue: " confirmation
    if [[ "${confirmation}" != "DELETE" ]]; then
        echo "Cleanup cancelled."
        exit 1
    fi
fi

az group delete \
    --name "${RESOURCE_GROUP}" \
    --yes \
    --no-wait

echo "Delete request submitted for resource group: ${RESOURCE_GROUP}"
