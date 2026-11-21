#!/usr/bin/env bash

utech_detect_locale() {
  local requested="${UTECH_LANG:-en}"
  requested="$(printf '%s' "${requested}" | tr '[:upper:]' '[:lower:]')"
  case "${requested}" in
    zh|zh-*|zh_*|cn|chinese)
      UTECH_LOCALE=zh
      ;;
    *)
      UTECH_LOCALE=en
      ;;
  esac
}

utech_usage() {
  if [[ "${UTECH_LOCALE}" == "zh" ]]; then
    printf '用法：\n'
    printf '  ./utech [--lang zh-CN|en] [--mirror cn|global] up  启动 UTECH 并输出初始化地址\n'
    printf '  ./utech up --build                  从源码构建并启动（不与 --mirror cn 合用）\n'
    printf '  ./utech build                          从源码构建 UTECH 镜像\n'
    printf '  ./utech update                         拉取当前版本镜像并更新服务\n'
    printf '  ./utech fix [--yes]                    备份并修复冲突的会话消息序号\n'
    printf '  ./utech backup [目录]                  停机一致性备份全部 UTECH 数据卷\n'
    printf '  ./utech restore <目录> --yes           校验并恢复 UTECH 数据卷\n'
    printf '  ./utech status                         查看服务状态\n'
    printf '  ./utech logs [服务名]                  查看日志\n'
    printf '  ./utech restart                        重启服务\n'
    printf '  ./utech down                           停止服务（保留数据卷）\n'
    printf '  ./utech down -v                        停止服务并删除全部 UTECH 数据\n'
  else
    printf 'Usage:\n'
    printf '  ./utech [--lang zh-CN|en] [--mirror cn|global] up  Start UTECH and print the setup URL\n'
    printf '  ./utech up --build                       Build and start from source (without --mirror cn)\n'
    printf '  ./utech build                           Build UTECH images from source\n'
    printf '  ./utech update                          Pull current images and update services\n'
    printf '  ./utech fix [--yes]                     Back up and repair conflicting chat sequences\n'
    printf '  ./utech backup [directory]              Back up all UTECH volumes while stopped\n'
    printf '  ./utech restore <directory> --yes       Verify and restore UTECH volumes\n'
    printf '  ./utech status                          Show service status\n'
    printf '  ./utech logs [service]                  Show logs\n'
    printf '  ./utech restart                         Restart services\n'
    printf '  ./utech down                            Stop services and preserve volumes\n'
    printf '  ./utech down -v                         Stop services and delete all UTECH data\n'
  fi
}

utech_msg() {
  local key="$1"
  shift
  case "${UTECH_LOCALE}:${key}" in
    zh:docker_missing) printf '错误：未找到 Docker，请先安装 Docker Engine 或 Docker Desktop。\n' ;;
    en:docker_missing) printf 'Error: Docker was not found. Install Docker Engine or Docker Desktop first.\n' ;;
    zh:compose_missing) printf '错误：未找到可用的 Docker Compose v2 或更新版本；已检查 docker compose 和 docker-compose。\n' ;;
    en:compose_missing) printf 'Error: Docker Compose v2 or newer was not found; checked docker compose and docker-compose.\n' ;;
    zh:docker_stopped) printf '错误：Docker 尚未运行，请先启动 Docker。\n' ;;
    en:docker_stopped) printf 'Error: Docker is not running. Start Docker first.\n' ;;
    zh:sandbox_config_mismatch) printf '错误：沙箱模式需要同时设置 COMPOSE_PROFILES=sandbox 和 UTECH_SANDBOX_MANAGER_URL=http://sandbox-manager:8300。\n' ;;
    en:sandbox_config_mismatch) printf 'Error: sandbox mode requires COMPOSE_PROFILES=sandbox and UTECH_SANDBOX_MANAGER_URL=http://sandbox-manager:8300 together.\n' ;;
    zh:sandbox_engine_old) printf '错误：沙箱工作区需要 Docker Engine 26 或更新版本，当前版本：%s。\n' "$1" ;;
    en:sandbox_engine_old) printf 'Error: sandbox workspaces require Docker Engine 26 or newer. Current version: %s.\n' "$1" ;;
    zh:sandbox_unavailable) printf '错误：沙箱管理服务未就绪。请执行 ./utech logs sandbox-manager 查看原因。\n' ;;
    en:sandbox_unavailable) printf 'Error: sandbox manager is not ready. Run ./utech logs sandbox-manager for details.\n' ;;
    zh:image_source_missing) printf '错误：无法确定公开镜像地址。请从 GitHub 克隆仓库、在 .env 设置 UTECH_IMAGE_PREFIX，或执行 ./utech up --build。\n' ;;
    en:image_source_missing) printf 'Error: public image location is unknown. Clone from GitHub, set UTECH_IMAGE_PREFIX in .env, or run ./utech up --build.\n' ;;
    zh:using_local_images) printf '未配置公开镜像地址，将使用现有的本地 UTECH 镜像。\n' ;;
    en:using_local_images) printf 'No public image location is configured; using existing local UTECH images.\n' ;;
    zh:update_local_only) printf '错误：当前仅配置了本地镜像。请先设置 UTECH_IMAGE_PREFIX，或使用 ./utech up --build 重新构建。\n' ;;
    en:update_local_only) printf 'Error: only local images are configured. Set UTECH_IMAGE_PREFIX first, or rebuild with ./utech up --build.\n' ;;
    zh:waiting) printf '\n正在等待服务健康检查' ;;
    en:waiting) printf '\nWaiting for deployment health checks' ;;
    zh:done) printf ' 完成\n' ;;
    en:done) printf ' done\n' ;;
    zh:timeout) printf '\n服务未在预期时间内全部就绪。请执行 ./utech status 和 ./utech logs 查看原因。\n' ;;
    en:timeout) printf '\nServices did not become ready in time. Run ./utech status and ./utech logs for details.\n' ;;
    zh:ready_title) printf '\nUTECH 已启动。请在浏览器中完成首次初始化：\n\n' ;;
    en:ready_title) printf '\nUTECH is running. Complete the initial setup in your browser:\n\n' ;;
    zh:starting) printf '正在启动 UTECH 服务...\n' ;;
    en:starting) printf 'Starting UTECH services...\n' ;;
    zh:building) printf '正在从源码构建 UTECH 镜像...\n' ;;
    en:building) printf 'Building UTECH images from source...\n' ;;
    zh:updating) printf '正在拉取 UTECH 镜像并更新服务...\n' ;;
    en:updating) printf 'Pulling UTECH images and updating services...\n' ;;
    zh:upgrading_database) printf '正在自动检查并升级会话分享数据库索引...\n' ;;
    en:upgrading_database) printf 'Checking and upgrading session-sharing database indexes...\n' ;;
    zh:upgrade_database_failed) printf '数据库升级未通过；旧服务保持运行，数据未被迁移脚本改写。请检查上方错误。\n' ;;
    en:upgrade_database_failed) printf 'Database upgrade did not pass; old services remain running and the migration did not rewrite data. Check the error above.\n' ;;
    zh:fix_confirm) printf '即将停止聊天服务并修改冲突会话的序号。已确认维护窗口后输入 FIX（自动化可用 --yes）：' ;;
    en:fix_confirm) printf 'This stops chat and changes conflicting sequence metadata. Type FIX to continue (or use --yes): ' ;;
    zh:fix_tools_missing) printf 'MongoDB 容器缺少 mongodump 或 mongorestore；聊天服务尚未停止。\n' ;;
    en:fix_tools_missing) printf 'The MongoDB container lacks mongodump or mongorestore; chat was not stopped.\n' ;;
    zh:fix_stopping) printf '正在停止聊天服务并备份 MongoDB...\n' ;;
    en:fix_stopping) printf 'Stopping chat and backing up MongoDB...\n' ;;
    zh:fix_writer_still_running) printf '聊天服务仍在运行，拒绝修改消息序号。\n' ;;
    en:fix_writer_still_running) printf 'Chat is still running; refusing to modify message sequences.\n' ;;
    zh:fix_incomplete) printf '发现上次未完成的修复：%s。请保留备份并联系维护人员，避免覆盖恢复点。\n' "$1" ;;
    en:fix_incomplete) printf 'Found an incomplete repair at %s. Preserve the backup and contact support before retrying.\n' "$1" ;;
    zh:fix_requires_running_chat) printf '修复前需要旧聊天服务处于运行状态；请先排查服务状态，避免错误版本的回退。\n' ;;
    en:fix_requires_running_chat) printf 'The old chat service must be running before repair; check its state to ensure safe rollback.\n' ;;
    zh:fix_backup_failed) printf '数据库备份失败，正在恢复旧聊天服务。\n' ;;
    en:fix_backup_failed) printf 'Database backup failed; restarting the old chat service.\n' ;;
    zh:fix_backup_complete) printf '数据库备份保存在：%s\n' "$1" ;;
    en:fix_backup_complete) printf 'Database backup saved at: %s\n' "$1" ;;
    zh:fix_restoring) printf '修复或验证失败，正在恢复聊天相关集合的备份...\n' ;;
    en:fix_restoring) printf 'Repair or validation failed; restoring the chat collections...\n' ;;
    zh:fix_restore_failed) printf '自动恢复失败。聊天服务保持停止；请保留备份 %s 并联系维护人员。\n' "$1" ;;
    en:fix_restore_failed) printf 'Automatic restore failed. Chat remains stopped; preserve backup %s and contact support.\n' "$1" ;;
    zh:fix_rolled_back) printf '已恢复备份并重新启动旧聊天服务。备份：%s\n' "$1" ;;
    en:fix_rolled_back) printf 'Backup restored and old chat service restarted. Backup: %s\n' "$1" ;;
    zh:fix_complete) printf '修复和验证成功。聊天服务保持停止，请立即执行 ./utech up 完成升级。\n' ;;
    en:fix_complete) printf 'Repair verified. Chat remains stopped; run ./utech up now to complete the upgrade.\n' ;;
    zh:fix_complete_build) printf '修复和验证成功。聊天服务保持停止，请立即执行 ./utech up --build 完成升级。\n' ;;
    en:fix_complete_build) printf 'Repair verified. Chat remains stopped; run ./utech up --build now to complete the upgrade.\n' ;;
    zh:local_images_ready) printf '本地镜像已齐全，直接使用本地镜像启动；如需检查更新，请执行 ./utech update。\n' ;;
    en:local_images_ready) printf 'All images are available locally. Starting with local images; run ./utech update to check for updates.\n' ;;
    zh:pulling_missing_image) printf '正在拉取本地缺失的镜像：%s\n' "$1" ;;
    en:pulling_missing_image) printf 'Pulling missing local image: %s\n' "$1" ;;
    zh:missing_image_unavailable) printf '无法获取缺失镜像：%s。内网环境请先导入对应镜像，再重新启动。\n' "$1" ;;
    en:missing_image_unavailable) printf 'Cannot obtain missing image: %s. For offline deployments, import the matching image and start again.\n' "$1" ;;
    zh:pulling_images) printf '正在串行拉取镜像（第 %s 次）...\n' "$1" ;;
    en:pulling_images) printf 'Pulling images sequentially (attempt %s)...\n' "$1" ;;
    zh:pull_retry) printf '第 %s 次拉取失败，%s 秒后继续重试；按 Ctrl+C 可停止。\n' "$1" "$2" ;;
    en:pull_retry) printf 'Image pull attempt %s failed; retrying in %s seconds. Press Ctrl+C to stop.\n' "$1" "$2" ;;
    zh:backup_stopping) printf '正在停止服务并创建一致性数据卷备份...\n' ;;
    en:backup_stopping) printf 'Stopping services to create a consistent volume backup...\n' ;;
    zh:backup_failed) printf '备份失败，正在尝试恢复服务。\n' ;;
    en:backup_failed) printf 'Backup failed; attempting to restart the deployment.\n' ;;
    zh:backup_complete) printf '备份完成：%s\n' "$1" ;;
    en:backup_complete) printf 'Backup completed: %s\n' "$1" ;;
    zh:restore_confirm) printf '恢复会覆盖当前全部 UTECH 数据。确认后请重新执行并添加 --yes。\n' ;;
    en:restore_confirm) printf 'Restore overwrites all current UTECH data. Run the command again with --yes to confirm.\n' ;;
    zh:restore_complete) printf 'UTECH 数据恢复完成，服务已就绪。\n' ;;
    en:restore_complete) printf 'UTECH data restoration completed and services are ready.\n' ;;
    zh:dsh_build_target) printf 'DSH Runtime 目标构建版本：%s\n' "$1" ;;
    en:dsh_build_target) printf 'DSH Runtime build target: %s\n' "$1" ;;
    zh:dsh_running_version) printf 'DSH Runtime 运行版本：%s\n' "$1" ;;
    en:dsh_running_version) printf 'DSH Runtime running version: %s\n' "$1" ;;
    zh:migrating_project) printf '正在迁移旧版 Compose 服务名（数据卷会保留）...\n' ;;
    en:migrating_project) printf 'Migrating the legacy Compose project name (data volumes are preserved)...\n' ;;
    zh:remove_confirm) printf '这会永久删除全部 UTECH 数据卷和初始化数据。输入 UTECH 确认：' ;;
    en:remove_confirm) printf 'This permanently deletes all UTECH volumes and setup data. Type UTECH to confirm: ' ;;
    zh:remove_aborted) printf '已取消。自动化环境请显式传入 ./utech down -v --yes。\n' ;;
    en:remove_aborted) printf 'Cancelled. For automation, explicitly pass ./utech down -v --yes.\n' ;;
    zh:start_failed) printf '\nUTECH 启动失败，当前服务状态如下：\n' ;;
    en:start_failed) printf '\nUTECH failed to start. Current service status:\n' ;;
    zh:logs_hint) printf '请执行 ./utech logs 查看详细日志。\n' ;;
    en:logs_hint) printf 'Run ./utech logs for detailed logs.\n' ;;
    zh:stopped) printf 'UTECH 已停止，数据卷仍然保留。\n' ;;
    en:stopped) printf 'UTECH has stopped. Data volumes are preserved.\n' ;;
    zh:stopped_removed) printf 'UTECH 已停止，数据卷和初始化数据已删除。\n' ;;
    en:stopped_removed) printf 'UTECH has stopped. Data volumes and setup state were deleted.\n' ;;
    zh:unknown) printf '未知命令：%s\n\n' "$1" ;;
    en:unknown) printf 'Unknown command: %s\n\n' "$1" ;;
    *) printf '%s' "${key}" ;;
  esac
}
