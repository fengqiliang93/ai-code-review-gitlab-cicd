#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "$0")" && pwd)"

STACK_FILE="${STACK_FILE:-${SCRIPT_DIR}/docker-compose.yml}"
ENV_FILE="${ENV_FILE:-${SCRIPT_DIR}/.env}"
RUNNER_TEMPLATE="${RUNNER_TEMPLATE:-/etc/gitlab-runner/runner.template.toml}"

: "${GITLAB_URL:?Set GITLAB_URL to http://<internal-ip>:<port>}"
: "${RUNNER_AUTHENTICATION_TOKEN:?Set RUNNER_AUTHENTICATION_TOKEN to the glrt- token created in GitLab}"

docker compose --env-file "${ENV_FILE}" -f "${STACK_FILE}" exec -T gitlab-runner \
  gitlab-runner register \
  --non-interactive \
  --url "${GITLAB_URL}" \
  --token "${RUNNER_AUTHENTICATION_TOKEN}" \
  --template-config "${RUNNER_TEMPLATE}"
