#!/usr/bin/env bash

UTECH_COMPOSE_COMMAND=()

utech_compose_version_supported() {
  local version="$1"
  if [[ "${version}" =~ ^(Docker[[:space:]]Compose|docker-compose)[[:space:]]version[[:space:]]v?([0-9]+)\.([0-9]+) ]]; then
    [[ "${BASH_REMATCH[2]}" -ge 2 ]]
  else
    return 1
  fi
}

utech_detect_compose() {
  local version
  UTECH_COMPOSE_COMMAND=()
  version="$("${DOCKER_BIN}" compose version 2>/dev/null)" || version=""
  if utech_compose_version_supported "${version}"; then
    UTECH_COMPOSE_COMMAND=("${DOCKER_BIN}" compose)
    return 0
  fi
  version="$(docker-compose version 2>/dev/null)" || version=""
  if utech_compose_version_supported "${version}"; then
    UTECH_COMPOSE_COMMAND=(docker-compose)
    return 0
  fi
  utech_msg compose_missing >&2
  return 1
}

utech_compose_command() {
  if [[ ${#UTECH_COMPOSE_COMMAND[@]} -eq 0 ]]; then
    utech_detect_compose || return 1
  fi
  "${UTECH_COMPOSE_COMMAND[@]}" "$@"
}
