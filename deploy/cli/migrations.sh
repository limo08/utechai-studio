#!/usr/bin/env bash

# Run the new image's additive migrations before replacing a running chat-api.
# The container joins the existing Compose network but does not start any deps.
utech_run_database_upgrade() {
  local context="${1:-upgrade}"
  utech_msg upgrading_database
  if ! utech_compose run --rm --no-deps --pull never chat-api \
    python -m app.migrations; then
    if [[ "${context}" != "fix" ]]; then
      utech_msg upgrade_database_failed >&2
    fi
    return 1
  fi
}

utech_upgrade_database_if_running() {
  local running_chat_api
  running_chat_api="$(utech_compose ps -q chat-api 2>/dev/null || true)"
  if [[ -n "${running_chat_api}" ]]; then
    utech_run_database_upgrade
  fi
}
