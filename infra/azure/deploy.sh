#!/usr/bin/env bash
# Deploy Agri-Market to Azure: Container Apps + Azure Database for PostgreSQL.
#
#   infra/azure/deploy.sh             build both images and deploy everything
#   infra/azure/deploy.sh --no-build  redeploy the images already running
#   infra/azure/deploy.sh --keys      also ask for the data.gov.in and Gemini keys
#
# Needs the Azure CLI, signed in (az login). LOCATION (default uaenorth) and
# RESOURCE_GROUP (default agri-market-rg) can be set in the environment.
# ALWAYS_ON=1 keeps one replica of each app running (no cold start, about $10
# a month more); ALWAYS_ON=0 lets them scale to zero. Unset keeps what runs.
# A custom domain already bound to agri-web is kept on every redeploy.
# Secrets are generated on the first run, kept as Container Apps secrets and
# reused after that. Nothing secret is printed; the only file that holds them
# is a temporary parameters file, deleted on exit.
set -euo pipefail

cd "$(dirname "$0")/../.."
LOCATION="${LOCATION:-uaenorth}"
RG="${RESOURCE_GROUP:-agri-market-rg}"
TEMPLATE=infra/azure/main.bicep
BUILD=1
ASK_KEYS=0
for arg in "$@"; do
  case "$arg" in
    --no-build) BUILD=0 ;;
    --keys) ASK_KEYS=1 ;;
    -h | --help) sed -n '2,15p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "Unknown option: $arg (see --help)" >&2; exit 2 ;;
  esac
done

say() { printf '\n== %s\n' "$*"; }
random() { LC_ALL=C tr -dc 'A-Za-z0-9' </dev/urandom | head -c "$1" || true; }
secret() { # secret APP NAME: a secret the app already holds, or nothing
  az containerapp secret show -g "$RG" -n "$1" --secret-name "$2" --query value -o tsv 2>/dev/null || true
}

az account show -o none 2>/dev/null || { echo "Sign in first: az login" >&2; exit 1; }

say "Resource providers"
for ns in Microsoft.App Microsoft.ContainerRegistry Microsoft.OperationalInsights \
  Microsoft.DBforPostgreSQL Microsoft.ManagedIdentity; do
  az provider register -n "$ns" --wait -o none
done

say "Resource group $RG in $LOCATION"
az group create -n "$RG" -l "$LOCATION" --tags project=agri-market -o none

# Reuse what an earlier deploy set, so a redeploy changes nothing it need not.
DB_URL=$(secret agri-ai database-url)
if [[ -n "$DB_URL" ]]; then
  DB_PASSWORD=$(python3 -c 'import sys, urllib.parse; print(urllib.parse.urlsplit(sys.argv[1]).password)' "$DB_URL")
else
  DB_PASSWORD="$(random 29)Aa9"
fi
JWT_SECRET=$(secret agri-web jwt-secret)
[[ -n "$JWT_SECRET" ]] || JWT_SECRET=$(random 48)
AGMARKNET_KEY=$(secret agri-ai agmarknet-key)
GEMINI_KEY=$(secret agri-ai gemini-key)
if [[ -z "${ALWAYS_ON:-}" ]]; then
  MIN=$(az containerapp show -g "$RG" -n agri-web --query properties.template.scale.minReplicas -o tsv 2>/dev/null || true)
  [[ "$MIN" == 1 ]] && ALWAYS_ON=1 || ALWAYS_ON=0
fi
# Domains bound outside this script (az containerapp hostname bind): without
# them in the template, the next deploy would remove them.
WEB_DOMAINS=$(az containerapp show -g "$RG" -n agri-web \
  --query "properties.configuration.ingress.customDomains" -o json 2>/dev/null || true)
[[ -n "$WEB_DOMAINS" && "$WEB_DOMAINS" != "null" ]] || WEB_DOMAINS='[]'
if ((ASK_KEYS)); then
  read -rsp "data.gov.in API key (Enter keeps the current one): " key && echo
  [[ -z "$key" ]] || AGMARKNET_KEY=$key
  read -rsp "Gemini API key (Enter keeps the current one): " key && echo
  [[ -z "$key" ]] || GEMINI_KEY=$key
fi

PARAMS=$(umask 077 && mktemp)
trap 'rm -f "$PARAMS"' EXIT
write_params() { # write_params DEPLOY_APPS IMAGE_TAG
  DB_PASSWORD=$DB_PASSWORD JWT_SECRET=$JWT_SECRET AGMARKNET_KEY=$AGMARKNET_KEY GEMINI_KEY=$GEMINI_KEY \
    WEB_DOMAINS=$WEB_DOMAINS python3 - "$PARAMS" "$1" "$2" "$LOCATION" "$ALWAYS_ON" <<'PY'
import json, os, sys

path, deploy_apps, tag, location, always_on = sys.argv[1:]
values = {
    "location": location,
    "deployApps": deploy_apps == "true",
    "alwaysOn": always_on in ("1", "true", "yes"),
    "imageTag": tag,
    "dbPassword": os.environ["DB_PASSWORD"],
    "jwtSecret": os.environ["JWT_SECRET"],
    "agmarknetKey": os.environ.get("AGMARKNET_KEY", ""),
    "geminiKey": os.environ.get("GEMINI_KEY", ""),
    "webCustomDomains": [
        {key: domain[key] for key in ("name", "bindingType", "certificateId") if domain.get(key)}
        for domain in json.loads(os.environ.get("WEB_DOMAINS") or "[]")
    ],
}
with open(path, "w") as out:
    json.dump({
        "$schema": "https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#",
        "contentVersion": "1.0.0.0",
        "parameters": {name: {"value": value} for name, value in values.items()},
    }, out)
PY
}

say "Registry, database and environment (the database takes about 10 minutes the first time)"
write_params false latest
REGISTRY=$(az deployment group create -g "$RG" -n agri-infra -f "$TEMPLATE" -p @"$PARAMS" \
  --query properties.outputs.registryName.value -o tsv)

if ((BUILD)); then
  TAG=$(git rev-parse --short HEAD)
  [[ -z "$(git status --porcelain)" ]] || TAG="$TAG-$(date -u +%Y%m%d%H%M)"
  build() { # build IMAGE DOCKERFILE CONTEXT
    say "Image $1:$TAG"
    if ! az acr build -r "$REGISTRY" -g "$RG" -t "$1:$TAG" -f "$2" "$3" --only-show-errors -o none; then
      echo "Building in the registry failed; building here for linux/amd64 and pushing." >&2
      az acr login -n "$REGISTRY" -o none
      docker build --platform linux/amd64 -t "$REGISTRY.azurecr.io/$1:$TAG" -f "$2" "$3"
      docker push "$REGISTRY.azurecr.io/$1:$TAG"
    fi
  }
  build agri-ai-service ai-service/Dockerfile ai-service
  build agri-web backend/Dockerfile .
else
  # The tag the AI service runs, or else the newest one in the registry.
  TAG=$(az containerapp show -g "$RG" -n agri-ai --query "properties.template.containers[0].image" -o tsv 2>/dev/null || true)
  TAG=${TAG##*:}
  [[ -n "$TAG" ]] || TAG=$(az acr repository show-tags -n "$REGISTRY" --repository agri-ai-service \
    --orderby time_desc --top 1 -o tsv)
fi

say "Apps and jobs on $TAG"
write_params true "$TAG"
az deployment group create -g "$RG" -n agri-apps -f "$TEMPLATE" -p @"$PARAMS" -o none

URL=$(az containerapp show -g "$RG" -n agri-web --query properties.configuration.ingress.fqdn -o tsv)
say "Live at https://$URL"
