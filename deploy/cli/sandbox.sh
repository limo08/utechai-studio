#!/usr/bin/env bash

utech_sandbox_defaults() {
  COMPOSE_PROFILES="${COMPOSE_PROFILES:-$(dotenv_value COMPOSE_PROFILES)}"
  UTECH_SANDBOX_MANAGER_URL="${UTECH_SANDBOX_MANAGER_URL:-$(dotenv_value UTECH_SANDBOX_MANAGER_URL)}"
  COMPOSE_PROFILES="${COMPOSE_PROFILES:-sandbox}"
  UTECH_SANDBOX_MANAGER_URL="${UTECH_SANDBOX_MANAGER_URL:-http://sandbox-manager:8300}"
  export COMPOSE_PROFILES UTECH_SANDBOX_MANAGER_URL
}

utech_sandbox_preflight() {
  local profiles configured_url engine_version major
  profiles="${COMPOSE_PROFILES:-$(dotenv_value COMPOSE_PROFILES)}"
  configured_url="${UTECH_SANDBOX_MANAGER_URL:-$(dotenv_value UTECH_SANDBOX_MANAGER_URL)}"
  if [[ ",${profiles}," != *,sandbox,* && -z "${configured_url}" ]]; then
    return 0
  fi
  if [[ ",${profiles}," != *,sandbox,* || "${configured_url}" != "http://sandbox-manager:8300" ]]; then
    utech_msg sandbox_config_mismatch >&2
    return 2
  fi
  engine_version="$("${DOCKER_BIN}" version --format '{{.Server.Version}}' 2>/dev/null || true)"
  major="${engine_version%%.*}"
  if [[ ! "${major}" =~ ^[0-9]+$ || "${major}" -lt 26 ]]; then
    utech_msg sandbox_engine_old "${engine_version:-unknown}" >&2
    return 2
  fi
}

utech_sandbox_enabled() {
  local profiles
  profiles="${COMPOSE_PROFILES:-$(dotenv_value COMPOSE_PROFILES)}"
  [[ ",${profiles}," == *,sandbox,* ]]
}

utech_sandbox_start() {
  if ! utech_sandbox_enabled; then
    return 0
  fi
  local configured_image
  configured_image="${UTECH_SANDBOX_SCRIPT_IMAGE:-$(dotenv_value UTECH_SANDBOX_SCRIPT_IMAGE)}"
  if [[ " $* " == *" --build "* && -z "${configured_image}" ]]; then
    utech_compose build sandbox-script || return 1
  else
    local script_image
    script_image="${configured_image:-${UTECH_IMAGE_PREFIX}-sandbox-script:${UTECH_VERSION}}"
    if ! "${DOCKER_BIN}" image inspect "${script_image}" >/dev/null 2>&1; then
      if [[ "${UTECH_OFFLINE_ONLY:-$(dotenv_value UTECH_OFFLINE_ONLY)}" == 1 ]]; then
        utech_msg missing_image_unavailable "${script_image}" >&2
        return 1
      fi
      if [[ -n "${configured_image}" ]]; then
        "${DOCKER_BIN}" pull "${script_image}" || return 1
      else
        utech_compose pull sandbox-script || return 1
      fi
    fi
  fi
  utech_compose up -d "$@" sandbox-manager || return 1
  local container_id status attempt
  container_id="$(utech_compose ps -q sandbox-manager)"
  for attempt in $(seq 1 30); do
    status="$("${DOCKER_BIN}" inspect --format '{{.State.Health.Status}}' "${container_id}" 2>/dev/null || true)"
    if [[ "${status}" == healthy ]]; then
      return 0
    fi
    if [[ "${status}" == unhealthy ]]; then
      break
    fi
    sleep 2
  done
  utech_msg sandbox_unavailable >&2
  return 1
}
