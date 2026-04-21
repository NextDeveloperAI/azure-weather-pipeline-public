@description('Azure region')
param location string = 'westus2'

@description('Storage account name. Must be globally unique and lowercase.')
param storageAccountName string

@description('SQL server name. Must be globally unique.')
param sqlServerName string

@description('Bootstrap SQL admin username required by the Azure SQL control plane. This login is disabled after Entra-only auth is enabled.')
param sqlAdminLogin string = 'sqlbootstrapadmin'

@secure()
@description('Bootstrap SQL admin password required by the Azure SQL control plane. This password is not used after Entra-only auth is enabled.')
param sqlAdminPassword string

@description('SQL database name')
param sqlDatabaseName string = 'sqldb-weather-dev'

@description('User principal name of the Microsoft Entra admin for the SQL server.')
param sqlEntraAdminLogin string

@description('Object ID of the Microsoft Entra admin for the SQL server.')
param sqlEntraAdminObjectId string

@description('Tenant ID for the Microsoft Entra admin.')
param sqlEntraAdminTenantId string

@description('Optional object ID of the user to grant resource access to after deployment.')
param deploymentPrincipalObjectId string = ''

@description('Optional principal type for RBAC assignments.')
@allowed([
  'User'
  'Group'
  'ServicePrincipal'
])
param deploymentPrincipalType string = 'User'

@description('Grant Contributor on the resource group to the deployment principal.')
param grantResourceGroupContributor bool = true

@description('Grant User Access Administrator on the resource group to the deployment principal.')
param grantResourceGroupUserAccessAdministrator bool = true

@description('Grant Storage Blob Data Contributor on the storage account to the deployment principal.')
param grantStorageBlobDataContributor bool = true

var contributorRoleDefinitionId = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', 'b24988ac-6180-42a0-ab88-20f7382dd24c')
var userAccessAdministratorRoleDefinitionId = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', 'f1a07417-d97a-45cb-824c-7a7467783830')
var storageBlobDataContributorRoleDefinitionId = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', 'ba92f5b4-2d11-453d-a403-e96b0029c9fe')

resource storageAccount 'Microsoft.Storage/storageAccounts@2023-05-01' = {
  name: storageAccountName
  location: location
  sku: {
    name: 'Standard_LRS'
  }
  kind: 'StorageV2'
  properties: {
    isHnsEnabled: true
    accessTier: 'Hot'
    minimumTlsVersion: 'TLS1_2'
    allowBlobPublicAccess: false
  }
}

resource rawContainer 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-05-01' = {
  name: '${storageAccount.name}/default/raw'
  properties: {
    publicAccess: 'None'
  }
}

resource processedContainer 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-05-01' = {
  name: '${storageAccount.name}/default/processed'
  properties: {
    publicAccess: 'None'
  }
}

resource archiveContainer 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-05-01' = {
  name: '${storageAccount.name}/default/archive'
  properties: {
    publicAccess: 'None'
  }
}

resource sqlServer 'Microsoft.Sql/servers@2023-08-01-preview' = {
  name: sqlServerName
  location: location
  properties: {
    administratorLogin: sqlAdminLogin
    administratorLoginPassword: sqlAdminPassword
    version: '12.0'
    publicNetworkAccess: 'Enabled'
    administrators: {
      administratorType: 'ActiveDirectory'
      azureADOnlyAuthentication: true
      login: sqlEntraAdminLogin
      principalType: 'User'
      sid: sqlEntraAdminObjectId
      tenantId: sqlEntraAdminTenantId
    }
  }
}

resource allowAzureServices 'Microsoft.Sql/servers/firewallRules@2023-08-01-preview' = {
  name: 'AllowAzureServices'
  parent: sqlServer
  properties: {
    startIpAddress: '0.0.0.0'
    endIpAddress: '0.0.0.0'
  }
}

resource sqlDatabase 'Microsoft.Sql/servers/databases@2023-08-01-preview' = {
  name: sqlDatabaseName
  parent: sqlServer
  location: location
  sku: {
    name: 'Basic'
    tier: 'Basic'
  }
  properties: {
    collation: 'SQL_Latin1_General_CP1_CI_AS'
  }
}

resource resourceGroupContributorAssignment 'Microsoft.Authorization/roleAssignments@2022-04-01' = if (grantResourceGroupContributor && !empty(deploymentPrincipalObjectId)) {
  name: guid(resourceGroup().id, deploymentPrincipalObjectId, contributorRoleDefinitionId)
  properties: {
    roleDefinitionId: contributorRoleDefinitionId
    principalId: deploymentPrincipalObjectId
    principalType: deploymentPrincipalType
  }
}

resource resourceGroupUserAccessAdministratorAssignment 'Microsoft.Authorization/roleAssignments@2022-04-01' = if (grantResourceGroupUserAccessAdministrator && !empty(deploymentPrincipalObjectId)) {
  name: guid(resourceGroup().id, deploymentPrincipalObjectId, userAccessAdministratorRoleDefinitionId)
  properties: {
    roleDefinitionId: userAccessAdministratorRoleDefinitionId
    principalId: deploymentPrincipalObjectId
    principalType: deploymentPrincipalType
  }
}

resource storageBlobDataContributorAssignment 'Microsoft.Authorization/roleAssignments@2022-04-01' = if (grantStorageBlobDataContributor && !empty(deploymentPrincipalObjectId)) {
  name: guid(storageAccount.id, deploymentPrincipalObjectId, storageBlobDataContributorRoleDefinitionId)
  scope: storageAccount
  properties: {
    roleDefinitionId: storageBlobDataContributorRoleDefinitionId
    principalId: deploymentPrincipalObjectId
    principalType: deploymentPrincipalType
  }
}

output storageAccountId string = storageAccount.id
output sqlServerFqdn string = sqlServer.properties.fullyQualifiedDomainName
output sqlDatabaseId string = sqlDatabase.id
