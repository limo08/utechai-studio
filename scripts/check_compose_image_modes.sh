#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${ROOT_DIR}"

official_prefix="ghcr.io/hiutech/utech"
image_suffixes=(
  sandbox-script
  sandbox-manager
  sandbox-egress
  dsh-runtime-host
  chat-api
  admin-api
  document-parser
  user-web
  admin-web
  gateway
)

compose_images() {
  env \
    -u UTECH_IMAGE_PREFIX \
    -u UTECH_VERSION \
    -u UTECH_MONGO_IMAGE \
    -u UTECH_REDIS_IMAGE \
    -u UTECH_WEAVIATE_IMAGE \
    -u UTECH_ALPINE_IMAGE \
    -u UTECH_DOCUMENT_API_IMAGE \
    -u UTECH_DOCUMENT_WORKER_IMAGE \
    docker compose --env-file /dev/null --profile sandbox --profile sandbox-image "$@" config --images
}

prebuilt_images="$(compose_images -f docker-compose.yml)"
for suffix in "${image_suffixes[@]}"; do
  grep -Fxq "${official_prefix}-${suffix}:latest" <<<"${prebuilt_images}"
done
for image in alpine:3.21 mongo:6.0.20 redis:7.4.2-alpine semitechnologies/weaviate:1.25.7; do
  grep -Fxq "${image}" <<<"${prebuilt_images}"
done

china_prefix="registry.cn-beijing.aliyuncs.com/hiutech-cn/utech"
china_images="$(
  env -u UTECH_VERSION -u UTECH_DOCUMENT_API_IMAGE -u UTECH_DOCUMENT_WORKER_IMAGE \
  UTECH_IMAGE_PREFIX="${china_prefix}" \
  UTECH_MONGO_IMAGE="${china_prefix}-mongo:6.0.20" \
  UTECH_REDIS_IMAGE="${china_prefix}-redis:7.4.2-alpine" \
  UTECH_WEAVIATE_IMAGE="${china_prefix}-weaviate:1.25.7" \
  UTECH_ALPINE_IMAGE="${china_prefix}-alpine:3.21" \
    docker compose --env-file /dev/null --profile sandbox --profile sandbox-image -f docker-compose.yml config --images
)"
for suffix in "${image_suffixes[@]}"; do
  grep -Fxq "${china_prefix}-${suffix}:latest" <<<"${china_images}"
done
for image in "${china_prefix}-mongo:6.0.20" "${china_prefix}-redis:7.4.2-alpine" \
  "${china_prefix}-weaviate:1.25.7" "${china_prefix}-alpine:3.21"; do
  grep -Fxq "${image}" <<<"${china_images}"
done

source_images="$(
  env -u UTECH_DOCUMENT_API_IMAGE -u UTECH_DOCUMENT_WORKER_IMAGE \
    UTECH_IMAGE_PREFIX=utech UTECH_VERSION=latest docker compose --env-file /dev/null --profile sandbox --profile sandbox-image \
    -f docker-compose.yml -f docker-compose.build.yml config --images
)"
for suffix in "${image_suffixes[@]}"; do
  grep -Fxq "utech-${suffix}:latest" <<<"${source_images}"
done

(
  unset UTECH_IMAGE_PREFIX UTECH_VERSION UTECH_BUILD_IMAGE_PREFIX
  ROOT_DIR="${ROOT_DIR}"
  DOCKER_BIN=docker
  # shellcheck source=../deploy/cli/images.sh
  source "${ROOT_DIR}/deploy/cli/images.sh"
  dotenv_value() { printf ''; }

  utech_configure_images false
  [[ "${UTECH_IMAGE_PREFIX}" == "${official_prefix}" ]]

  unset UTECH_IMAGE_PREFIX UTECH_DOCUMENT_API_IMAGE UTECH_DOCUMENT_WORKER_IMAGE
  utech_configure_images true
  [[ "${UTECH_IMAGE_PREFIX}" == "utech" ]]
  [[ "${UTECH_DOCUMENT_API_IMAGE}" == "utech-document-parser:latest" ]]

  unset UTECH_IMAGE_PREFIX UTECH_DOCUMENT_API_IMAGE UTECH_DOCUMENT_WORKER_IMAGE
  UTECH_MIRROR=cn
  utech_configure_mirror
  utech_configure_images false
  [[ "${UTECH_IMAGE_PREFIX}" == "${china_prefix}" ]]
  [[ "${UTECH_ALPINE_IMAGE}" == "${china_prefix}-alpine:3.21" ]]

  UTECH_MIRROR=global
  utech_configure_mirror
  utech_configure_images false
  [[ "${UTECH_IMAGE_PREFIX}" == "${official_prefix}" ]]
  [[ "${UTECH_ALPINE_IMAGE}" == "alpine:3.21" ]]
)

printf 'Compose image modes are valid.\n'
