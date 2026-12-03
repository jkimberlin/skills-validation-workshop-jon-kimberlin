#!/usr/bin/env bash
# Enable Google Maps MCP (mapstools.googleapis.com) and IAM token permissions
# in the active Google Cloud project so `google_maps_specialist` can authenticate
# using Application Default Credentials without static API keys.
set -euo pipefail

GCLOUD_BIN="${GCLOUD_BIN:-gcloud}"
if ! command -v "${GCLOUD_BIN}" >/dev/null 2>&1 && [ -x "${HOME}/google-cloud-sdk/bin/gcloud" ]; then
  GCLOUD_BIN="${HOME}/google-cloud-sdk/bin/gcloud"
fi

PROJECT_ID="${1:-$(${GCLOUD_BIN} config get-value project)}"
ACTIVE_ACCOUNT="$(${GCLOUD_BIN} config get-value account)"
TARGET_SA="${MAPS_MCP_SERVICE_ACCOUNT:-${PROJECT_ID}@${PROJECT_ID}.iam.gserviceaccount.com}"

echo "Enabling Google Maps MCP and IAM Credentials APIs in project ${PROJECT_ID}..."
"${GCLOUD_BIN}" services enable \
  mapstools.googleapis.com \
  places.googleapis.com \
  routes.googleapis.com \
  geocoding-backend.googleapis.com \
  iamcredentials.googleapis.com \
  --project="${PROJECT_ID}"

echo "Granting roles/iam.serviceAccountTokenCreator on ${TARGET_SA} to ${ACTIVE_ACCOUNT}..."
"${GCLOUD_BIN}" iam service-accounts add-iam-policy-binding "${TARGET_SA}" \
  --member="user:${ACTIVE_ACCOUNT}" \
  --role="roles/iam.serviceAccountTokenCreator" \
  --project="${PROJECT_ID}"

echo "Google Maps MCP setup complete for ${PROJECT_ID}."
