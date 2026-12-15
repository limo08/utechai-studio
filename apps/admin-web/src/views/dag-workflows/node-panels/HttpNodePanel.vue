<template>
  <div class="np-stack">
    <FormSection :title="t('dagWorkflows.npHttpApi')" :tooltip="t('dagWorkflows.npHttpApiTip')">
      <template #action>
        <button class="np-action-text-btn" type="button">
          <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 3v10M4 7l4-4 4 4M3 13h10" /></svg>
          {{ t('dagWorkflows.npHttpImportCurl') }}
        </button>
      </template>
      <n-select v-model:value="cfg.method" size="small" :options="methodOptions" class="np-full np-mb-8" />
      <n-input
        v-model:value="cfg.url"
        type="textarea"
        size="small"
        :autosize="{ minRows: 2, maxRows: 4 }"
        :placeholder="t('dagWorkflows.npHttpUrlPlaceholderFull')"
      />
    </FormSection>

    <InputsParametersField
      :model-value="paramRows"
      :title="t('dagWorkflows.npHttpParams')"
      :tooltip="t('dagWorkflows.npHttpParamsTip')"
      :show-remove="true"
      @update:model-value="(rows) => (cfg.params = objectFromRows(rows))"
    />

    <InputsParametersField
      :model-value="headerRows"
      :title="t('dagWorkflows.npHttpHeaders')"
      :tooltip="t('dagWorkflows.npHttpHeadersTip')"
      @update:model-value="(rows) => (cfg.headers = objectFromRows(rows))"
    />

    <FormSection :title="t('dagWorkflows.npHttpAuth')" :tooltip="t('dagWorkflows.npHttpAuthTip')">
      <template #action>
        <n-switch v-model:value="cfg.auth.authOpen" size="small" />
      </template>
      <EmptyState v-if="!cfg.auth.authOpen" :text="t('dagWorkflows.npHttpAuthOff')" compact />
      <div v-else class="np-auth-body">
        <div class="np-exception-row">
          <span class="np-exception-label">{{ t('dagWorkflows.npHttpAuthType') }}</span>
          <n-select v-model:value="cfg.auth.authType" size="small" :options="authTypeOptions" />
        </div>
        <template v-if="cfg.auth.authType === 'BEARER_AUTH'">
          <div class="np-field">
            <div class="np-field-label">{{ t('dagWorkflows.npHttpToken') }}</div>
            <n-input v-model:value="cfg.auth.token" size="small" />
          </div>
        </template>
        <template v-else-if="cfg.auth.authType === 'BASIC_AUTH'">
          <div class="np-field">
            <div class="np-field-label">{{ t('dagWorkflows.npHttpUsername') }}</div>
            <n-input v-model:value="cfg.auth.username" size="small" />
          </div>
          <div class="np-field">
            <div class="np-field-label">{{ t('dagWorkflows.npHttpPassword') }}</div>
            <n-input v-model:value="cfg.auth.password" size="small" type="password" show-password-on="click" />
          </div>
        </template>
        <template v-else>
          <div class="np-field">
            <div class="np-field-label">{{ t('dagWorkflows.npHttpKey') }}</div>
            <n-input v-model:value="cfg.auth.key" size="small" />
          </div>
          <div class="np-field">
            <div class="np-field-label">{{ t('dagWorkflows.npHttpValue') }}</div>
            <n-input v-model:value="cfg.auth.value" size="small" />
          </div>
        </template>
      </div>
    </FormSection>

    <FormSection :title="t('dagWorkflows.npHttpBody')" :tooltip="t('dagWorkflows.npHttpBodyTip')">
      <n-select v-model:value="cfg.bodyType" size="small" :options="bodyTypeOptions" class="np-full" />
      <template v-if="cfg.bodyType === 'json' || cfg.bodyType === 'raw-text'">
        <ValueExpressionInput
          v-model="cfg.body"
          multiline
          :min-rows="4"
          :max-rows="10"
          :show-variable-button="false"
          class="np-mt-8"
          :placeholder="bodyPlaceholder"
        />
      </template>
      <InputsParametersField
        v-else-if="cfg.bodyType === 'form-data' || cfg.bodyType === 'x-www-form-urlencoded'"
        v-model="cfg.bodyForm"
        plain
        class="np-mt-8"
      />
    </FormSection>

    <FormSection :title="t('dagWorkflows.npHttpTimeout')">
      <n-input-number v-model:value="cfg.timeout" size="small" :min="0" :max="180" class="np-full" />
    </FormSection>

    <FormSection :title="t('dagWorkflows.npHttpRetry')">
      <n-input-number v-model:value="cfg.retryTimes" size="small" :min="0" :max="10" class="np-full" />
    </FormSection>

    <OutputListField
      :rows="outputRows"
      :title="t('dagWorkflows.npOutput')"
      :tooltip="t('dagWorkflows.npHttpOutputTip')"
    />

    <SettingOnError v-model="cfg.settingOnError" />
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { t } from '@/composables/i18n';
import type { DagPanelProps, InputParameterRow } from './types';
import EmptyState from './EmptyState.vue';
import FormSection from './FormSection.vue';
import InputsParametersField from './InputsParametersField.vue';
import OutputListField from './OutputListField.vue';
import SettingOnError from './SettingOnError.vue';
import ValueExpressionInput from './ValueExpressionInput.vue';
import { HTTP_METHOD_OPTIONS } from './constants';
import { ensureArray, ensureNumber, ensureObject, ensureSettingOnError, ensureString, objectFromRows, rowsFromObject } from './helpers';

const props = defineProps<DagPanelProps>();
const cfg = props.node.config;

ensureString(cfg, 'method', 'GET');
ensureString(cfg, 'url', '');
ensureObject(cfg, 'params', {});
ensureObject(cfg, 'headers', {});
ensureString(cfg, 'bodyType', 'none');
ensureString(cfg, 'body', '');
ensureArray(cfg, 'bodyForm', []);
ensureNumber(cfg, 'timeout', 120);
ensureNumber(cfg, 'retryTimes', 3);
if (!Array.isArray(cfg.outputs) || !cfg.outputs.length) {
  cfg.outputs = [
    { name: 'body', type: 'string' },
    { name: 'statusCode', type: 'integer' },
    { name: 'headers', type: 'string' },
  ];
}
const auth = ensureObject<Record<string, any>>(cfg, 'auth', {
  authOpen: false,
  authType: 'BEARER_AUTH',
  token: '',
  key: '',
  value: '',
  username: '',
  password: '',
});
if (typeof auth.authOpen !== 'boolean') auth.authOpen = false;
if (typeof auth.authType !== 'string') auth.authType = 'BEARER_AUTH';
ensureSettingOnError(cfg);

const paramRows = computed<InputParameterRow[]>({
  get: () => rowsFromObject(cfg.params),
  set: (rows) => { cfg.params = objectFromRows(rows); },
});
const headerRows = computed<InputParameterRow[]>({
  get: () => rowsFromObject(cfg.headers),
  set: (rows) => { cfg.headers = objectFromRows(rows); },
});
const outputRows = computed(() => (cfg.outputs || []).map((item: any) => ({
  name: String(item?.name || ''),
  type: String(item?.type || 'string'),
})));
const methodOptions = HTTP_METHOD_OPTIONS;
const bodyTypeOptions = computed(() => [
  { label: 'none', value: 'none' },
  { label: 'JSON', value: 'json' },
  { label: 'form-data', value: 'form-data' },
  { label: 'x-www-form-urlencoded', value: 'x-www-form-urlencoded' },
  { label: 'raw text', value: 'raw-text' },
]);
const authTypeOptions = computed(() => [
  { label: t('dagWorkflows.npHttpAuthBearer'), value: 'BEARER_AUTH' },
  { label: t('dagWorkflows.npHttpAuthBasic'), value: 'BASIC_AUTH' },
  { label: t('dagWorkflows.npHttpAuthCustom'), value: 'CUSTOM' },
]);
const bodyPlaceholder = computed(() => (
  cfg.bodyType === 'json'
    ? t('dagWorkflows.npHttpBodyJsonPlaceholder')
    : t('dagWorkflows.npHttpBodyRawPlaceholder')
));
</script>
