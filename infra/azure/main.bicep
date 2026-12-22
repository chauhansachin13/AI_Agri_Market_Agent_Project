// Agri-Market on Azure: the AI service and the web app on Container Apps, the
// price history in Azure Database for PostgreSQL, and the daily load and the
// weekly retrain as scheduled Container Apps jobs.
//
// deploy.sh runs it twice: first with deployApps=false (registry, database,
// environment), then, once both images are in the registry, with
// deployApps=true (apps and jobs).

targetScope = 'resourceGroup'

@description('Region for every resource.')
param location string = resourceGroup().location

@description('False on the first pass, before the images exist in the registry.')
param deployApps bool = true

@description('Tag of both images in the registry.')
param imageTag string = 'latest'

@description('PostgreSQL administrator login.')
param dbAdmin string = 'agriadmin'

@secure()
@description('PostgreSQL administrator password. Letters and digits only: it goes into a URL.')
param dbPassword string

@secure()
@description('Signs the web app\'s login tokens. Changing it signs everyone out.')
param jwtSecret string

@secure()
@description('data.gov.in key: live mandi prices and the daily load. Empty means bundled data, and the daily load stops with "no key".')
param agmarknetKey string = ''

@secure()
@description('Gemini key for the agentic mode. Empty means the deterministic pipeline.')
param geminiKey string = ''

@description('Keep one small replica of each app running, so the site never waits for a cold start (about $10 a month at UAE North prices). False: both apps scale to zero when idle, and the first visit after about 5 idle minutes waits about 30 s.')
param alwaysOn bool = false

@description('Custom domains bound to the web app, as Azure lists them: { name, bindingType, certificateId }. deploy.sh passes the ones already bound, so a redeploy keeps them.')
param webCustomDomains array = []

@description('When the daily load runs, in UTC. 16:30 UTC is 22:00 in India.')
param dailyLoadCron string = '30 16 * * *'

@description('When the weekly retrain runs, in UTC. Sundays, 23:00 in India.')
param weeklyRetrainCron string = '30 17 * * 0'

var suffix = take(uniqueString(resourceGroup().id), 6)
var tags = {
  project: 'agri-market'
}
var acrPull = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '7f951dda-4ed3-4680-a7ca-43fe172d538d')

resource registry 'Microsoft.ContainerRegistry/registries@2023-07-01' = {
  name: 'agrimarket${suffix}'
  location: location
  tags: tags
  sku: {
    name: 'Basic'
  }
  properties: {
    adminUserEnabled: false
  }
}

// The apps and jobs pull their images with this identity, so no registry
// password exists anywhere.
resource pullIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: 'agri-market-pull'
  location: location
  tags: tags
}

resource pullRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(registry.id, pullIdentity.id, acrPull)
  scope: registry
  properties: {
    roleDefinitionId: acrPull
    principalId: pullIdentity.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

resource logs 'Microsoft.OperationalInsights/workspaces@2023-09-01' = {
  name: 'agri-market-logs'
  location: location
  tags: tags
  properties: {
    sku: {
      name: 'PerGB2018'
    }
    retentionInDays: 30
  }
}

// Workload-profiles mode, running everything on the pay-per-use Consumption
// profile. Set explicitly: left out, new environments come up in Express mode,
// which runs neither jobs nor plain-HTTP internal calls.
resource appEnvironment 'Microsoft.App/managedEnvironments@2026-07-01' = {
  name: 'agri-market-env'
  location: location
  tags: tags
  properties: {
    environmentMode: 'WorkloadProfiles'
    workloadProfiles: [
      {
        name: 'Consumption'
        workloadProfileType: 'Consumption'
      }
    ]
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: logs.properties.customerId
        sharedKey: logs.listKeys().primarySharedKey
      }
    }
  }
}

resource database 'Microsoft.DBforPostgreSQL/flexibleServers@2022-12-01' = {
  name: 'agri-market-db-${suffix}'
  location: location
  tags: tags
  sku: {
    name: 'Standard_B1ms'
    tier: 'Burstable'
  }
  properties: {
    version: '16'
    administratorLogin: dbAdmin
    administratorLoginPassword: dbPassword
    storage: {
      storageSizeGB: 32
    }
    backup: {
      backupRetentionDays: 7
      geoRedundantBackup: 'Disabled'
    }
    highAvailability: {
      mode: 'Disabled'
    }
  }
}

// Open to clients hosted in Azure (the apps and jobs among them); every other
// address is refused. The password and TLS do the rest.
resource databaseFirewall 'Microsoft.DBforPostgreSQL/flexibleServers/firewallRules@2022-12-01' = {
  parent: database
  name: 'AllowAllAzureServicesAndResourcesWithinAzureIps'
  properties: {
    startIpAddress: '0.0.0.0'
    endIpAddress: '0.0.0.0'
  }
}

resource agriDatabase 'Microsoft.DBforPostgreSQL/flexibleServers/databases@2022-12-01' = {
  parent: database
  name: 'agri'
  properties: {
    charset: 'UTF8'
    collation: 'en_US.utf8'
  }
  // One change to the server at a time.
  dependsOn: [
    databaseFirewall
  ]
}

var registries = [
  {
    server: registry.properties.loginServer
    identity: pullIdentity.id
  }
]
var pullWith = {
  type: 'UserAssigned'
  userAssignedIdentities: {
    '${pullIdentity.id}': {}
  }
}
var aiImage = '${registry.properties.loginServer}/agri-ai-service:${imageTag}'
var webImage = '${registry.properties.loginServer}/agri-web:${imageTag}'
var databaseUrl = 'postgresql://${dbAdmin}:${dbPassword}@${database.properties.fullyQualifiedDomainName}:5432/agri?sslmode=require'

// Peak memory measured on Azure: 223 MB for the web app, 179 MB for the AI
// service. Always-on replicas use the smallest size, since they are billed
// around the clock; scale-to-zero replicas get more CPU to start faster.
var appSize = alwaysOn ? { cpu: '0.25', memory: '0.5Gi' } : { cpu: '0.5', memory: '1Gi' }
var appScale = {
  minReplicas: alwaysOn ? 1 : 0
  maxReplicas: 1
}

var databaseSecrets = [
  { name: 'database-url', value: databaseUrl }
]
var databaseEnv = [
  { name: 'DATABASE_URL', secretRef: 'database-url' }
]
var keySecrets = concat(
  empty(agmarknetKey) ? [] : [{ name: 'agmarknet-key', value: agmarknetKey }],
  empty(geminiKey) ? [] : [{ name: 'gemini-key', value: geminiKey }]
)
var keyEnv = concat(
  empty(agmarknetKey) ? [] : [{ name: 'AGMARKNET_API_KEY', secretRef: 'agmarknet-key' }],
  empty(geminiKey) ? [] : [{ name: 'GEMINI_API_KEY', secretRef: 'gemini-key' }]
)

// The AI service. Internal only: the web app calls it as http://agri-ai inside
// the environment. Scales to zero when idle.
resource aiService 'Microsoft.App/containerApps@2024-03-01' = if (deployApps) {
  name: 'agri-ai'
  location: location
  tags: tags
  identity: pullWith
  properties: {
    managedEnvironmentId: appEnvironment.id
    workloadProfileName: 'Consumption'
    configuration: {
      activeRevisionsMode: 'Single'
      ingress: {
        external: false
        targetPort: 8000
        transport: 'auto'
        allowInsecure: true
      }
      registries: registries
      secrets: concat(databaseSecrets, keySecrets)
    }
    template: {
      containers: [
        {
          name: 'ai-service'
          image: aiImage
          resources: {
            cpu: json(appSize.cpu)
            memory: appSize.memory
          }
          env: concat(databaseEnv, keyEnv)
        }
      ]
      scale: appScale
    }
  }
  dependsOn: [
    pullRole
    agriDatabase
  ]
}

// The gateway, serving the web app and the API on one public HTTPS address.
resource webApp 'Microsoft.App/containerApps@2024-03-01' = if (deployApps) {
  name: 'agri-web'
  location: location
  tags: tags
  identity: pullWith
  properties: {
    managedEnvironmentId: appEnvironment.id
    workloadProfileName: 'Consumption'
    configuration: {
      activeRevisionsMode: 'Single'
      ingress: {
        external: true
        targetPort: 4000
        transport: 'auto'
        allowInsecure: false
        customDomains: webCustomDomains
      }
      registries: registries
      secrets: [
        { name: 'jwt-secret', value: jwtSecret }
      ]
    }
    template: {
      containers: [
        {
          name: 'web'
          image: webImage
          resources: {
            cpu: json(appSize.cpu)
            memory: appSize.memory
          }
          env: [
            { name: 'NODE_ENV', value: 'production' }
            { name: 'JWT_SECRET', secretRef: 'jwt-secret' }
            { name: 'AI_SERVICE_URL', value: 'http://agri-ai' }
            // A scaled-to-zero AI service took 26.6 s to answer its first
            // request; the browser gives up at 40 s, the gateway's default is 30 s.
            { name: 'AI_SERVICE_TIMEOUT_MS', value: '38000' }
          ]
        }
      ]
      scale: appScale
    }
  }
  dependsOn: [
    pullRole
  ]
}

// Scheduled jobs on the AI service image. Only the daily load needs the
// data.gov.in key; the retrain reads the database alone.
var jobs = [
  {
    name: 'agri-daily-load'
    cron: dailyLoadCron
    module: 'app.jobs.ingest_prices'
    keys: true
  }
  {
    name: 'agri-weekly-retrain'
    cron: weeklyRetrainCron
    module: 'app.jobs.retrain_forecasts'
    keys: false
  }
]

resource scheduledJobs 'Microsoft.App/jobs@2024-03-01' = [for item in jobs: if (deployApps) {
  name: item.name
  location: location
  tags: tags
  identity: pullWith
  properties: {
    environmentId: appEnvironment.id
    workloadProfileName: 'Consumption'
    configuration: {
      triggerType: 'Schedule'
      scheduleTriggerConfig: {
        cronExpression: item.cron
        parallelism: 1
        replicaCompletionCount: 1
      }
      replicaTimeout: 1800
      replicaRetryLimit: 1
      registries: registries
      secrets: item.keys ? concat(databaseSecrets, keySecrets) : databaseSecrets
    }
    template: {
      containers: [
        {
          name: 'job'
          image: aiImage
          command: [
            'python'
            '-m'
            item.module
          ]
          resources: {
            cpu: json('0.5')
            memory: '1Gi'
          }
          env: item.keys ? concat(databaseEnv, keyEnv) : databaseEnv
        }
      ]
    }
  }
  dependsOn: [
    pullRole
    agriDatabase
  ]
}]

output registryName string = registry.name
output databaseServer string = database.name
