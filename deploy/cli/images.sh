#!/usr/bin/env bash

UTECH_COMPOSE_BUILD=false
UTECH_DEFAULT_IMAGE_PREFIX=ghcr.io/hiutech/utech
UTECH_CHINA_IMAGE_PREFIX=registry.cn-beijing.aliyuncs.com/hiutech-cn/utech

utech_configure_mirror() {
  case "${UTECH_MIRROR:-}" in
    '') ;;
    global)
      UTECH_IMAGE_PREFIX="${UTECH_DEFAULT_IMAGE_PREFIX}"
      UTECH_MONGO_IMAGE=mongo:6.0.20
      UTECH_REDIS_IMAGE=redis:7.4.2-alpine
      UTECH_WEAVIATE_IMAGE=semitechnologies/weaviate:1.25.7
      UTECH_ALPINE_IMAGE=alpine:3.21
      export UTECH_IMAGE_PREFIX UTECH_MONGO_IMAGE UTECH_REDIS_IMAGE UTECH_WEAVIATE_IMAGE UTECH_ALPINE_IMAGE
      ;;
    cn)
      UTECH_IMAGE_PREFIX="${UTECH_CHINA_IMAGE_PREFIX}"
      UTECH_MONGO_IMAGE="registry.cn-beijing.aliyuncs.com/hiutech-cn/utech-mongo:6.0.20"
      UTECH_REDIS_IMAGE="registry.cn-beijing.aliyuncs.com/hiutech-cn/utech-redis:7.4.2-alpine"
      UTECH_WEAVIATE_IMAGE="registry.cn-beijing.aliyuncs.com/hiutech-cn/utech-weaviate:1.25.7"
      UTECH_ALPINE_IMAGE="registry.cn-beijing.aliyuncs.com/hiutech-cn/utech-alpine:3.21"
      export UTECH_IMAGE_PREFIX UTECH_MONGO_IMAGE UTECH_REDIS_IMAGE UTECH_WEAVIATE_IMAGE UTECH_ALPINE_IMAGE
      ;;
    *) printf 'Unknown mirror: %s (expected global or cn)\n' "${UTECH_MIRROR}" >&2; return 2 ;;
  esac
}

utech_compose() {
  local compose_args=(-f "${ROOT_DIR}/docker-compose.yml")
  if [[ "${UTECH_COMPOSE_BUILD}" == "true" ]]; then
    compose_args+=(-f "${ROOT_DIR}/docker-compose.build.yml")
  fi
  local offline_file="${UTECH_OFFLINE_COMPOSE_FILE:-$(dotenv_value UTECH_OFFLINE_COMPOSE_FILE)}"
  if [[ -n "${offline_file}" ]]; then
    compose_args+=(-f "${ROOT_DIR}/${offline_file}")
  fi
  utech_compose_command "${compose_args[@]}" "$@"
}

utech_export_shared_document_image() {
  UTECH_DOCUMENT_API_IMAGE="${UTECH_IMAGE_PREFIX}-document-parser:${UTECH_VERSION}"
  UTECH_DOCUMENT_WORKER_IMAGE="${UTECH_DOCUMENT_API_IMAGE}"
  export UTECH_DOCUMENT_API_IMAGE UTECH_DOCUMENT_WORKER_IMAGE
}

utech_configure_images() {
  local source_build="${1:-false}"
  local configured_prefix="${UTECH_IMAGE_PREFIX:-$(dotenv_value UTECH_IMAGE_PREFIX)}"
  UTECH_VERSION="${UTECH_VERSION:-$(dotenv_value UTECH_VERSION)}"
  UTECH_VERSION="${UTECH_VERSION:-latest}"
  export UTECH_VERSION

  if [[ "${source_build}" == "true" ]]; then
    UTECH_COMPOSE_BUILD=true
    UTECH_IMAGE_PREFIX="${UTECH_BUILD_IMAGE_PREFIX:-utech}"
    export UTECH_IMAGE_PREFIX
    utech_export_shared_document_image
    return 0
  fi
  if [[ -n "${configured_prefix}" ]]; then
    UTECH_IMAGE_PREFIX="${configured_prefix%/}"
    export UTECH_IMAGE_PREFIX
    utech_export_shared_document_image
    return 0
  fi
  UTECH_IMAGE_PREFIX="${UTECH_DEFAULT_IMAGE_PREFIX}"
  export UTECH_IMAGE_PREFIX
  utech_export_shared_document_image
}
