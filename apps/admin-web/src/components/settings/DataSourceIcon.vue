<template>
  <svg
    class="ds-brand-icon"
    :width="size"
    :height="size"
    viewBox="0 0 24 24"
    aria-hidden="true"
    focusable="false"
  >
    <template v-if="provider === 'confluence'">
      <path fill="#2684FF" d="M3.2 17.4c2.5-4.5 5.8-5.7 9.7-4.4l5 1.6-1.7 4.2-4.6-1.5c-2.8-.9-4.5-.2-6.2 2.2z" />
      <path fill="#0052CC" d="M20.8 6.6c-2.5 4.5-5.8 5.7-9.7 4.4l-5-1.6 1.7-4.2 4.6 1.5c2.8.9 4.5.2 6.2-2.2z" />
    </template>
    <template v-else-if="provider === 'notion'">
      <rect x="3.5" y="3.5" width="17" height="17" rx="3" fill="#fff" stroke="#111827" stroke-width="1.5" />
      <path fill="#111827" d="M8 8h2.5l5 7V8H18v8h-2.5l-5-7v7H8z" />
    </template>
    <template v-else-if="provider === 'google_drive'">
      <path fill="#0F9D58" d="M8.4 3.5h7.2l6.4 11H14.8z" />
      <path fill="#FFCD40" d="M2 14.5l6.4-11 3.6 6.2-3.6 6.3H2z" />
      <path fill="#4285F4" d="M5.6 20.5l3.6-6H22l-3.6 6z" />
    </template>
    <template v-else-if="provider === 'gmail'">
      <rect x="2" y="4.5" width="20" height="15" rx="2.5" fill="#fff" stroke="#E5E7EB" stroke-width="1" />
      <path fill="#EA4335" d="M3.5 18V8.4L12 14.6l8.5-6.2V18h-2.2v-5.6L12 17.3l-6.3-4.9V18z" />
      <path fill="#FBBC04" d="M3.5 8.4 12 14.6V11L5.4 6.2z" />
      <path fill="#34A853" d="M20.5 8.4 12 14.6V11l6.6-4.8z" />
    </template>
    <template v-else-if="provider === 'google_cloud_storage'">
      <path fill="#4285F4" d="M7.2 18.5h9.3a4 4 0 0 0 .8-7.9A5.5 5.5 0 0 0 6.8 9.1a4.7 4.7 0 0 0 .4 9.4z" />
      <path fill="#fff" d="M10.2 10.2h3.6v6.2h-3.6z" />
      <path fill="#34A853" d="M10.2 13h3.6v1.2h-3.6z" />
    </template>
    <template v-else-if="provider === 'oracle_storage'">
      <rect x="2.5" y="7.5" width="19" height="9" rx="4.5" fill="none" stroke="#F80000" stroke-width="2.2" />
    </template>
    <template v-else-if="provider === 's3'">
      <path fill="#F59E0B" d="M5 6h14l-1.4 13H6.4z" />
      <path fill="#fff" d="M8.3 9.3h7.4v1.5H8.3zm.5 3h6.4v1.5H8.8z" />
      <path fill="#fff" d="M10.8 7.2h2.4v3l-1.2-.9-1.2.9z" opacity=".9" />
    </template>
    <template v-else-if="provider === 'r2'">
      <path fill="#F97316" d="M6.8 18h10a4 4 0 0 0 .9-7.9A5.3 5.3 0 0 0 7 9.3 4.4 4.4 0 0 0 6.8 18z" />
      <path fill="#fff" d="M9.5 12.2h5v1.4h-5z" opacity=".9" />
    </template>
    <template v-else-if="provider === 'jira'">
      <path fill="#2684FF" d="M12 2.5 20.5 11 12 19.5 10.1 17.6 16.7 11 10.1 4.4z" />
      <path fill="#0052CC" d="M12 7.8 15.2 11 12 14.2 8.8 11z" />
      <path fill="#2684FF" d="M6.5 11 3.5 14l3 3 2.2-2.2z" opacity=".75" />
    </template>
    <template v-else-if="provider === 'box'">
      <rect x="3" y="3" width="18" height="18" rx="4" fill="#fff" stroke="#0061D5" stroke-width="2" />
      <path fill="#0061D5" d="M7.2 10.7 9.4 8.5l2.3 2.2-2.3 2.2zm5 0 2.2-2.2 2.2 2.2-2.2 2.2zm-2.5 1.3 2.2-2.2 2.2 2.2-2.2 2.2z" />
    </template>
    <template v-else-if="provider === 'dropbox'">
      <path fill="#0061FF" d="M7 4.5 2 7.8l5 3.2 5-3.2zm10 0-5 3.3 5 3.2 5-3.2zM2 14.2l5 3.2 5-3.2-5-3.2zm15-3.2-5 3.2 5 3.2 5-3.2zM7 18.1l5 3.1 5-3.1-5-3.2z" />
    </template>
    <template v-else-if="provider === 'bitbucket'">
      <path fill="#0052CC" d="M4 5h16l-2.2 14H6.2z" />
      <path fill="#fff" d="M8.1 8.5h7.8l-1 8.3h-5.8z" />
      <path fill="#0052CC" d="M10.4 14.5h3.8l.4-3.5h-4.7z" />
    </template>
    <template v-else-if="provider === 'gitlab'">
      <path fill="#FC6D26" d="M12 20.5 3.2 13.7l1.5-7.4L7 11h10l2.3-4.7 1.5 7.4z" />
      <path fill="#FCA326" d="M12 20.5 7 11h10z" />
      <path fill="#E24329" d="m3.2 13.7 3.8 6.8L7 11zM20.8 13.7 17 20.5 17 11z" />
    </template>
    <template v-else-if="provider === 'github'">
      <circle cx="12" cy="12" r="9" fill="#181717" />
      <path fill="#fff" d="M12 5.6a6.4 6.4 0 0 0-2 12.5v-1.6c-1.4.3-1.8-.6-1.9-1.1-.1-.5-.6-.9-.9-1-.4-.2.1-.3.4-.3.5.1.9.7 1 .9.5.9 1.4.7 1.8.5.1-.5.3-.9.6-1.1-1.8-.2-3.5-.9-3.5-3.4 0-.8.3-1.4.7-1.9-.1-.2-.3-.9.1-1.8 0 0 .6-.2 1.9.7a5.7 5.7 0 0 1 3 0c1.3-.9 1.9-.7 1.9-.7.4.9.2 1.6.1 1.8.4.5.7 1.1.7 1.9 0 2.5-1.7 3.2-3.5 3.4.3.3.6.8.6 1.6v2.1A6.4 6.4 0 0 0 12 5.6z" />
    </template>
    <template v-else-if="provider === 'moodle'">
      <path fill="#F98012" d="M2.8 9.2 12 4l9.2 5.2-2.4 1.4L12 6.8l-6.8 3.8z" />
      <path fill="#F98012" d="M5.3 12.4h13.4v2.2H5.3zM7.5 16h9v2.2h-9z" />
      <path fill="#fff" d="M9.3 15.2h1.5v1.5H9.3zm3.9 0h1.5v1.5h-1.5z" />
    </template>
    <template v-else-if="provider === 'discord'">
      <rect x="3" y="5" width="18" height="14" rx="5" fill="#5865F2" />
      <circle cx="9.2" cy="12" r="1.7" fill="#fff" />
      <circle cx="14.8" cy="12" r="1.7" fill="#fff" />
      <path fill="#5865F2" d="M6 16.5c1.9 1 4 1.5 6 1.5s4.1-.5 6-1.5l1 2.2a14 14 0 0 1-14 0z" />
    </template>
    <template v-else-if="provider === 'zendesk'">
      <rect x="3" y="3" width="18" height="18" rx="3" fill="#03363D" />
      <path fill="#fff" d="M7.2 8.2h5v8.2H7.2zM11.8 7.5a2.7 2.7 0 0 1-2.7 2.7V7.5zm5 8.3h-5V7.5h5zm0 .7a2.7 2.7 0 0 1-2.7 2.7h2.7z" />
    </template>
    <template v-else-if="provider === 'webdav'">
      <rect x="3" y="3" width="18" height="18" rx="4" fill="#2563EB" />
      <path fill="none" stroke="#fff" stroke-width="1.7" stroke-linecap="round" d="M7 13.5c1.7-2.4 3.3-2.4 5 0s3.3 2.4 5 0M7 16c1.7-2.4 3.3-2.4 5 0s3.3 2.4 5 0" />
      <circle cx="8" cy="8.2" r="1.4" fill="#fff" />
    </template>
    <template v-else-if="provider === 'airtable'">
      <path fill="#FCB400" d="M12 4 3.5 7.4 12 10.8l8.5-3.4z" />
      <path fill="#18BFFF" d="M3.5 9.4 11.2 12v7.8L3.5 16.3z" />
      <path fill="#F82B60" d="M20.5 9.4 12.8 12v7.8l7.7-3.5z" />
    </template>
    <template v-else-if="provider === 'asana'">
      <circle cx="12" cy="8" r="3.1" fill="#F06A6A" />
      <circle cx="7.3" cy="15.4" r="3.1" fill="#F06A6A" />
      <circle cx="16.7" cy="15.4" r="3.1" fill="#F06A6A" />
    </template>
    <template v-else-if="provider === 'imap'">
      <rect x="2.5" y="5" width="19" height="14" rx="2.5" fill="#3B82F6" />
      <path fill="none" stroke="#fff" stroke-width="1.6" stroke-linejoin="round" d="m4.5 7.5 7.5 5.5 7.5-5.5" />
    </template>
    <template v-else-if="provider === 'lark'">
      <path fill="#00D6B9" d="M3 16.5 10 5c1.3-2 3.4-2.4 5.4-1.1L20.5 8 14 9.6l-4 7.5z" />
      <path fill="#3370FF" d="m10 5 5.2 3.5L9 17.2l-3.4-.4z" />
      <circle cx="17.5" cy="16" r="3.2" fill="#3370FF" />
    </template>
    <template v-else-if="provider === 'dingtalk_ai_table'">
      <rect x="2.5" y="3.5" width="19" height="17" rx="4.5" fill="#0089FF" />
      <path fill="none" stroke="#fff" stroke-width="1.5" stroke-linecap="round" d="M7.5 8.5h9v7.5h-9zM7.5 12h9M12 8.5v7.5" />
    </template>
    <template v-else-if="provider === 'seafile'">
      <path fill="#F6821F" d="M5.5 18.5h12.2a3.8 3.8 0 0 0 .8-7.5 5.5 5.5 0 0 0-10.7-1A4.5 4.5 0 0 0 5.5 18.5z" />
      <path fill="none" stroke="#fff" stroke-width="1.6" stroke-linecap="round" d="M8.5 13.5c1.2-1.4 2.3-1.4 3.5 0s2.3 1.4 3.5 0" />
    </template>
    <template v-else-if="provider === 'bigquery'">
      <circle cx="10.5" cy="10.5" r="6.2" fill="#E8F0FE" stroke="#4285F4" stroke-width="2" />
      <path fill="#4285F4" d="M9 8h1.5v5H9zm2.5-1.5H13V13h-1.5zm2.5 2.5h1.5V13H14z" />
      <path stroke="#4285F4" stroke-width="2.2" stroke-linecap="round" d="m15.3 15.3 4.2 4.2" />
    </template>
    <template v-else-if="provider === 'rest_api'">
      <rect x="3" y="3" width="18" height="18" rx="4" fill="#6366F1" />
      <path fill="none" stroke="#fff" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" d="M9.5 8 6 12l3.5 4M14.5 8 18 12l-3.5 4M12.8 7l-1.6 10" />
    </template>
    <template v-else-if="provider === 'rss'">
      <rect x="3" y="3" width="18" height="18" rx="4" fill="#F26522" />
      <circle cx="8.2" cy="15.8" r="1.7" fill="#fff" />
      <path fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round" d="M8 10.5a5.5 5.5 0 0 1 5.5 5.5M8 6a10 10 0 0 1 10 10" />
    </template>
    <template v-else-if="provider === 'onedrive'">
      <path fill="#0078D4" d="M6.8 18h10a4 4 0 0 0 .9-7.9A5.4 5.4 0 0 0 6.9 9.2 4.5 4.5 0 0 0 6.8 18z" />
      <path fill="#fff" d="M9.5 12.5h5.2v1.4H9.5z" opacity=".9" />
    </template>
    <template v-else-if="provider === 'outlook'">
      <rect x="3" y="5" width="18" height="14" rx="2.5" fill="#0078D4" />
      <path fill="none" stroke="#fff" stroke-width="1.6" stroke-linejoin="round" d="m5 7.5 7 5.2 7-5.2" />
      <rect x="7.2" y="9.8" width="5.2" height="5.2" rx="1.2" fill="#fff" />
      <text x="9.8" y="13.6" text-anchor="middle" font-size="4.2" font-weight="700" fill="#0078D4" font-family="Arial, sans-serif">O</text>
    </template>
    <template v-else-if="provider === 'salesforce'">
      <path fill="#00A1E0" d="M6.5 17.5h11a3.5 3.5 0 0 0 .9-6.9 5 5 0 0 0-9.5-1.4 4.2 4.2 0 0 0-2.4 8.3z" />
      <text x="12" y="14.6" text-anchor="middle" font-size="5" font-weight="700" fill="#fff" font-family="Arial, sans-serif">SF</text>
    </template>
    <template v-else-if="provider === 'azure_blob_storage'">
      <rect x="3" y="3" width="18" height="18" rx="4" fill="#0078D4" />
      <ellipse cx="12" cy="7.5" rx="5.5" ry="2.2" fill="#fff" />
      <path fill="none" stroke="#fff" stroke-width="1.5" d="M6.5 7.5v8c0 1.2 2.5 2.2 5.5 2.2s5.5-1 5.5-2.2v-8M6.5 11.5c0 1.2 2.5 2.2 5.5 2.2s5.5-1 5.5-2.2" />
    </template>
    <template v-else-if="provider === 'microsoft_teams'">
      <rect x="2.5" y="4" width="19" height="16" rx="4" fill="#6264A7" />
      <circle cx="16" cy="10" r="2.1" fill="#fff" />
      <path fill="#fff" d="M13.2 13.3h5.6c1 0 1.8.7 1.8 1.8V17h-7.4z" />
      <rect x="5.2" y="8" width="7.3" height="8" rx="1.4" fill="#fff" />
      <text x="8.85" y="13.7" text-anchor="middle" font-size="5.5" font-weight="700" fill="#6264A7" font-family="Arial, sans-serif">T</text>
    </template>
    <template v-else-if="provider === 'slack'">
      <rect x="10.5" y="2.5" width="3" height="8" rx="1.5" fill="#36C5F0" />
      <rect x="10.5" y="13.5" width="3" height="8" rx="1.5" fill="#2EB67D" />
      <rect x="2.5" y="10.5" width="8" height="3" rx="1.5" fill="#ECB22E" />
      <rect x="13.5" y="10.5" width="8" height="3" rx="1.5" fill="#E01E5A" />
    </template>
    <template v-else-if="provider === 'sharepoint'">
      <circle cx="9.5" cy="12" r="6.2" fill="#036C70" />
      <circle cx="15.2" cy="9" r="4.2" fill="#1DB954" />
      <circle cx="15.6" cy="15.4" r="3.6" fill="#1A9BA1" />
      <text x="9.5" y="15.2" text-anchor="middle" font-size="6.5" font-weight="700" fill="#fff" font-family="Arial, sans-serif">S</text>
    </template>
    <template v-else-if="provider === 'mongodb'">
      <path fill="#47A248" d="M12 2.5c4.2 3.5 5.2 9.5 1.8 13.6l-1.8 4.4-1.8-4.4C6.8 12 7.8 6 12 2.5z" />
      <path fill="none" stroke="#fff" stroke-width="1.1" d="M12 5v12" opacity=".8" />
    </template>
    <template v-else-if="provider === 'snowflake'">
      <rect x="3" y="3" width="18" height="18" rx="4" fill="#29B5E8" />
      <path fill="none" stroke="#fff" stroke-width="1.6" stroke-linecap="round" d="M12 5.5v13M5.5 12h13M7.4 7.4l9.2 9.2M16.6 7.4l-9.2 9.2" />
    </template>
    <template v-else-if="provider === 'oss'">
      <rect x="2.5" y="3.5" width="19" height="17" rx="4.5" fill="#FF6A00" />
      <path fill="#fff" d="M7 16.8V9.4l5-3.2 5 3.2v7.4h-3.4v-4.3h-3.2v4.3z" />
      <path fill="#FF6A00" d="M10.9 13.1h2.2v1.4h-2.2z" />
    </template>
    <template v-else-if="storageBadge">
      <rect x="2.5" y="3.5" width="19" height="17" rx="4.5" :fill="storageBadge.color" />
      <path fill="#fff" d="M6.6 8.2 12 5.3l5.4 2.9v7.6L12 18.7l-5.4-2.9z" opacity=".95" />
      <text x="12" y="13.9" text-anchor="middle" font-size="4.6" font-weight="700" fill="#fff" font-family="Arial, sans-serif">{{ storageBadge.short }}</text>
    </template>
    <template v-else-if="databaseBadge">
      <path :fill="databaseBadge.color" d="M4.2 6.2c0-1.7 3.5-3 7.8-3s7.8 1.3 7.8 3v11.6c0 1.7-3.5 3-7.8 3s-7.8-1.3-7.8-3z" />
      <path fill="none" stroke="#fff" stroke-opacity=".55" stroke-width="1.1" d="M4.2 10.1c1.9 1.2 4.6 1.9 7.8 1.9s5.9-.7 7.8-1.9M4.2 14c1.9 1.2 4.6 1.9 7.8 1.9s5.9-.7 7.8-1.9" />
      <text x="12" y="13.1" text-anchor="middle" font-size="5" font-weight="700" fill="#fff" font-family="Arial, sans-serif">{{ databaseBadge.short }}</text>
    </template>
    <template v-else>
      <rect x="3" y="3" width="18" height="18" rx="4" fill="#64748B" />
      <path fill="#fff" d="M7.5 7.5h9v2h-9zm0 3.5h9v2h-9zm0 3.5h6v2h-6z" />
    </template>
  </svg>
</template>

<script setup lang="ts">
import { computed } from 'vue';

const props = withDefaults(defineProps<{ provider: string; size?: number }>(), { size: 24 });

const databaseBadges: Record<string, { color: string; short: string }> = {
  mysql: { color: '#00758F', short: 'My' },
  postgresql: { color: '#336791', short: 'PG' },
  oracle_db: { color: '#C74634', short: 'ORA' },
  sql_server: { color: '#CC2927', short: 'SQL' },
  redis: { color: '#DC382D', short: 'RED' },
  mariadb: { color: '#1F8A70', short: 'MAR' },
  clickhouse: { color: '#E6A800', short: 'CH' },
  elasticsearch: { color: '#00BFB3', short: 'ES' },
  dameng: { color: '#C74634', short: 'DM' },
  oceanbase: { color: '#0070E0', short: 'OB' },
  sqlite: { color: '#0F80CC', short: 'SQ' },
};

const storageBadges: Record<string, { color: string; short: string }> = {
  tencent_cos: { color: '#006EFF', short: 'COS' },
  huawei_obs: { color: '#C7000B', short: 'OBS' },
  baidu_bos: { color: '#2932E1', short: 'BOS' },
  qiniu_kodo: { color: '#1E88E5', short: 'QN' },
  volcengine_tos: { color: '#1664FF', short: 'TOS' },
  jdcloud_oss: { color: '#E1251B', short: 'JD' },
  ks3: { color: '#0079FE', short: 'KS3' },
  ucloud_us3: { color: '#0052D9', short: 'US3' },
  minio: { color: '#C72E49', short: 'MIN' },
  ibm_cos: { color: '#0F62FE', short: 'IBM' },
  backblaze_b2: { color: '#E21E29', short: 'B2' },
  digitalocean_spaces: { color: '#0080FF', short: 'DO' },
  wasabi: { color: '#01A63E', short: 'WAS' },
};

const storageBadge = computed(() => storageBadges[props.provider] || null);
const databaseBadge = computed(() => databaseBadges[props.provider] || null);
</script>

<style scoped>
.ds-brand-icon {
  display: block;
  flex-shrink: 0;
}
</style>
