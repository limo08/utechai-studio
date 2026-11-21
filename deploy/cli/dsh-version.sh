#!/usr/bin/env bash

UTECH_DSH_PACKAGE_JSON="${ROOT_DIR}/services/chat-api/dsh/runtime-host/package.json"

utech_target_dsh_version() {
  sed -n 's/.*"@deepseek-ai\/dsh"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' \
    "${UTECH_DSH_PACKAGE_JSON}" | head -n 1
}

utech_has_build_flag() {
  local argument
  for argument in "$@"; do
    if [[ "${argument}" == "--build" ]]; then
      return 0
    fi
  done
  return 1
}

utech_print_dsh_build_target() {
  local version
  version="$(utech_target_dsh_version)"
  if [[ -n "${version}" ]]; then
    utech_msg dsh_build_target "${version}"
  fi
}

utech_print_running_dsh_version() {
  local container_id version
  container_id="$(utech_compose ps -q dsh-runtime-host 2>/dev/null || true)"
  if [[ -z "${container_id}" ]]; then
    return 0
  fi
  version="$(utech_compose exec -T dsh-runtime-host \
    node -p "require('@deepseek-ai/dsh/package.json').version" 2>/dev/null || true)"
  if [[ -n "${version}" ]]; then
    utech_msg dsh_running_version "${version}"
  fi
}
