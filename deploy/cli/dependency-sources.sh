#!/usr/bin/env bash

# Image registry selection also selects defaults for Skill dependency downloads.
# Explicit process or .env settings always take precedence.
utech_configure_dependency_sources() {
  if [[ -n "${UTECH_MIRROR:-}" ]]; then
    UTECH_DEPENDENCY_MIRROR="${UTECH_MIRROR}"
    export UTECH_DEPENDENCY_MIRROR
  fi
  [[ "${UTECH_MIRROR:-global}" == cn ]] || return 0

  if [[ -z "${UTECH_PIP_INDEX_URL:-}" && -z "$(dotenv_value UTECH_PIP_INDEX_URL)" ]]; then
    UTECH_PIP_INDEX_URL="https://mirrors.aliyun.com/pypi/simple"
    export UTECH_PIP_INDEX_URL
  fi
  if [[ -z "${UTECH_NPM_REGISTRY:-}" && -z "$(dotenv_value UTECH_NPM_REGISTRY)" ]]; then
    UTECH_NPM_REGISTRY="https://registry.npmmirror.com"
    export UTECH_NPM_REGISTRY
  fi
}
