<template>
  <div class="np-stack">
    <div class="np-section">
      <div class="np-text-method-row">
        <span class="np-text-method-label">{{ t('dagWorkflows.npTextMethod') }}</span>
        <n-select
          v-model:value="cfg.method"
          size="small"
          :options="methodOptions"
          class="np-text-method-select"
          @update:value="onMethodChange"
        />
      </div>
    </div>

    <InputsParametersField
      v-model="cfg.inputParameters"
      :title="t('dagWorkflows.npInput')"
      :tooltip="t('dagWorkflows.npTextInputTip')"
      add-name-prefix="String"
    />

    <FormSection
      v-if="cfg.method === 'split'"
      :title="t('dagWorkflows.npTextSplit')"
      :tooltip="t('dagWorkflows.npTextDelimiterTip')"
    >
      <template #action>
        <button class="np-action-icon-btn" type="button" :title="t('dagWorkflows.npSettings')">
          <svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="2.2" /><path d="M8 1.8v1.7M8 12.5v1.7M1.8 8h1.7M12.5 8h1.7M3.6 3.6l1.2 1.2M11.2 11.2l1.2 1.2M12.4 3.6l-1.2 1.2M4.8 11.2l-1.2 1.2" /></svg>
        </button>
      </template>
      <ValueExpressionInput
        v-model="cfg.delimiter"
        :placeholder="t('dagWorkflows.npTextDelimiterPlaceholder')"
      />
    </FormSection>

    <FormSection v-else :title="t('dagWorkflows.npTextConcat')" :tooltip="t('dagWorkflows.npTextConcatTip')">
      <template #action>
        <button class="np-action-icon-btn" type="button" :title="t('dagWorkflows.npSettings')">
          <svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="2.2" /><path d="M8 1.8v1.7M8 12.5v1.7M1.8 8h1.7M12.5 8h1.7M3.6 3.6l1.2 1.2M11.2 11.2l1.2 1.2M12.4 3.6l-1.2 1.2M4.8 11.2l-1.2 1.2" /></svg>
        </button>
      </template>
      <ValueExpressionInput
        v-model="cfg.concatResult"
        multiline
        :min-rows="4"
        :max-rows="12"
        :show-variable-button="false"
        :placeholder="t('dagWorkflows.npTextConcatPlaceholder')"
      />
    </FormSection>

    <OutputListField
      :rows="outputRows"
      :title="t('dagWorkflows.npOutput')"
      :tooltip="t('dagWorkflows.npTextOutputTip')"
    />
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { t } from '@/composables/i18n';
import type { DagPanelProps } from './types';
import FormSection from './FormSection.vue';
import InputsParametersField from './InputsParametersField.vue';
import OutputListField from './OutputListField.vue';
import ValueExpressionInput from './ValueExpressionInput.vue';
import { ensureString } from './helpers';

const props = defineProps<DagPanelProps>();
const cfg = props.node.config;

ensureString(cfg, 'method', 'concat');
if (!['concat', 'split'].includes(cfg.method)) cfg.method = 'concat';
if (!Array.isArray(cfg.inputParameters)) {
  cfg.inputParameters = [{ name: 'String1', value: String(cfg.text || ''), type: 'string' }];
}
ensureString(cfg, 'concatChar', ',');
ensureString(cfg, 'concatResult', String(cfg.text || ''));
ensureString(cfg, 'delimiter', '');
if (!Array.isArray(cfg.outputs) || !cfg.outputs.length) {
  cfg.outputs = [{ name: 'output', type: 'string' }];
}

const methodOptions = computed(() => [
  { label: t('dagWorkflows.npTextConcat'), value: 'concat' },
  { label: t('dagWorkflows.npTextSplit'), value: 'split' },
]);

const outputRows = computed(() => (cfg.outputs || []).map((item: any) => ({
  name: String(item?.name || 'output'),
  type: String(item?.type || 'string'),
})));

function onMethodChange(value: string) {
  cfg.method = value === 'split' ? 'split' : 'concat';
}
</script>

<style scoped>
.np-text-method-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  min-height: 28px;
}
.np-text-method-label {
  color: rgba(6, 7, 9, 0.82);
  font-size: 13px;
  font-weight: 500;
}
.np-text-method-select {
  width: 112px;
}
</style>
