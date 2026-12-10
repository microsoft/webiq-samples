// Copyright (c) Microsoft Corporation.
// Licensed under the MIT License.

param location string
param appServiceName string
param appServicePlanName string
param tags object
param llmEndpoint string = ''
param llmModel string = ''
param foundryProjectEndpoint string = ''
param foundryAgent string = ''
@secure()
param liveAccessCode string = ''
@secure()
param webiqApiKey string = ''

resource plan 'Microsoft.Web/serverfarms@2026-08-01' = {
  name: appServicePlanName
  location: location
  tags: tags
  kind: 'linux'
  sku: {
    name: 'F1'
    tier: 'Free'
  }
  properties: {
    reserved: true
  }
}

resource app 'Microsoft.Web/sites@2026-08-01' = {
  name: appServiceName
  location: location
  tags: tags
  kind: 'app,linux'
  // Managed identity for Entra ID tokens: the Case 0 model (Cognitive Services OpenAI User) and the Case 6 agent (Foundry User).
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    serverFarmId: plan.id
    httpsOnly: true
    publicNetworkAccess: 'Enabled'
    clientAffinityEnabled: false
    siteConfig: {
      linuxFxVersion: 'NODE|22-lts'
      // The ZIP package already contains the built dist/ folder; no npm install or node_modules needed.
      appCommandLine: 'node server/index.mjs'
      alwaysOn: false
      ftpsState: 'Disabled'
      minTlsVersion: '1.2'
      scmMinTlsVersion: '1.2'
      http20Enabled: true
      remoteDebuggingEnabled: false
    }
  }
}

resource settings 'Microsoft.Web/sites/config@2026-08-01' = {
  parent: app
  name: 'appsettings'
  // This resource replaces ALL app settings: pass liveAccessCode and webiqApiKey on every deployment or they are removed.
  properties: union({
    HOST: '0.0.0.0'
    PORT: '8080'
    NODE_ENV: 'production'
    // Azure may assign a hostname with a regional suffix, so its shape is not assumed.
    WEBIQ_ALLOWED_HOSTS: app.properties.defaultHostName
    SCM_DO_BUILD_DURING_DEPLOYMENT: 'false'
    ENABLE_ORYX_BUILD: 'false'
    WEBSITE_WARMUP_PATH: '/api/status'
    WEBSITE_WARMUP_STATUSES: '200'
    // App Service front ends pass the visitor IP in X-Forwarded-For (per-IP limits).
    TRUST_PROXY: '1'
    LIVE_PER_MINUTE: '6'
    LIVE_DAILY_LIMIT: '200'
    LIVE_MAX_CONCURRENT: '4'
    WEBIQ_PROXY_PER_MINUTE: '8'
    WEBIQ_PROXY_DAILY_LIMIT: '200'
    WEBIQ_PROXY_MAX_CONCURRENT: '8'
    FOUNDRY_PER_MINUTE: '2'
    FOUNDRY_DAILY_LIMIT: '60'
    FOUNDRY_MAX_CONCURRENT: '2'
  },
  empty(llmEndpoint) ? {} : { LLM_ENDPOINT: llmEndpoint, LLM_MODEL: llmModel },
  empty(foundryProjectEndpoint) ? {} : { FOUNDRY_PROJECT_ENDPOINT: foundryProjectEndpoint },
  empty(foundryAgent) ? {} : { FOUNDRY_AGENT: foundryAgent },
  empty(liveAccessCode) ? {} : { LIVE_ACCESS_CODE: liveAccessCode },
  empty(webiqApiKey) ? {} : { WEBIQ_API_KEY: webiqApiKey })
}

resource scmAuth 'Microsoft.Web/sites/basicPublishingCredentialsPolicies@2026-08-01' = {
  parent: app
  name: 'scm'
  properties: {
    allow: false
  }
}

resource ftpAuth 'Microsoft.Web/sites/basicPublishingCredentialsPolicies@2026-08-01' = {
  parent: app
  name: 'ftp'
  properties: {
    allow: false
  }
}

output appServiceId string = app.id
output appServicePlanId string = plan.id
output appUrl string = 'https://${app.properties.defaultHostName}'
output principalId string = app.identity.principalId
