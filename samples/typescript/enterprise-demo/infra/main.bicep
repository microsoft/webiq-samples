// Copyright (c) Microsoft Corporation.
// Licensed under the MIT License.

targetScope = 'subscription'

@description('Azure region for the demo resources. Defaults to the deployment location.')
param location string = deployment().location

@description('Name of the resource group to create in the selected subscription.')
param resourceGroupName string
@description('Globally unique name for the Azure Web App.')
param appServiceName string
@description('Name of the App Service plan.')
param appServicePlanName string
param environmentName string = 'demo'
param deployedBy string
param createdAt string = utcNow()

@description('OpenAI v1 endpoint of the model that plans and writes the Case 0 answer. Empty: Case 0 searches the question as typed.')
param llmEndpoint string = ''
@description('Model deployment name. Required when llmEndpoint is set; the server refuses to start without it.')
param llmModel string = ''
@description('Foundry project endpoint that enables the Case 6 agent. Empty: the live agent stays disabled.')
param foundryProjectEndpoint string = ''
@description('Name of the Case 6 Foundry agent.')
param foundryAgent string = 'supplier-contract-reviewer'

@secure()
@description('Access code the web app asks for before running live calls. Empty: the setting is removed and live mode stays open.')
param liveAccessCode string = ''

@secure()
@description('Web IQ API key. Empty: the setting is removed and live mode stays disabled.')
param webiqApiKey string = ''

var tags = {
  'created-at': createdAt
  environment: environmentName
  'deployed-by': deployedBy
  application: 'webiq-enterprise-demo'
}

resource resourceGroup 'Microsoft.Resources/resourceGroups@2023-07-01' = {
  name: resourceGroupName
  location: location
  tags: tags
}

module app './app.bicep' = {
  name: 'webiq-app'
  scope: resourceGroup
  params: {
    location: location
    appServiceName: appServiceName
    appServicePlanName: appServicePlanName
    tags: tags
    llmEndpoint: llmEndpoint
    llmModel: llmModel
    foundryProjectEndpoint: foundryProjectEndpoint
    foundryAgent: foundryAgent
    liveAccessCode: liveAccessCode
    webiqApiKey: webiqApiKey
  }
}

output resourceGroupId string = resourceGroup.id
output appServiceId string = app.outputs.appServiceId
output appServicePlanId string = app.outputs.appServicePlanId
output appUrl string = app.outputs.appUrl
output principalId string = app.outputs.principalId
