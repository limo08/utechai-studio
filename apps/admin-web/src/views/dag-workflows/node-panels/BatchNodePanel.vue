<template>
  <div class="np-stack">
    <FormSection :title="t('dagWorkflows.npBatchSettings')">
      <div class="np-batch-setting-block">
        <div class="np-field-label">
          <span>{{ t('dagWorkflows.npBatchConcurrency') }}</span>
          <InfoTip :text="t('dagWorkflows.npBatchConcurrencyTip')" />
        </div>
        <VariableValueInput
          :model-value="String(cfg.concurrency ?? 10)"
          type-value="integer"
          placeholder="10"
          @update:model-value="(value: string) => (cfg.concurrency = toNumber(value, 10))"
        />
      </div>
      <div class="np-batch-setting-block np-mt-8">
        <div class="np-field-label">
          <span>{{ t('dagWorkflows.npBatchSize') }}</span>
          <InfoTip :text="t('dagWorkflows.npBatchSizeTip')" />
        </div>
        <VariableValueInput
          :model-value="String(cfg.batchSize ?? 100)"
          type-value="integer"
          placeholder="100"
          @update:model-value="(value: string) => (cfg.batchSize = toNumber(value, 100))"
        />
      </div>
    </FormSection>

    <InputsParametersField
      v-model="cfg.inputParameters"
      :title="t('dagWorkflows.npInput')"
      :tooltip="t('dagWorkflows.npBatchInputTip')"
      add-name-prefix="input_"
    />

    <OutputVariablesField
      v-model="cfg.outputs"
      :title="t('dagWorkflows.npOutput')"
      :tooltip="t('dagWorkflows.npBatchOutputTip')"
    />
  </div>
</template>

<script setup lang="ts">
import { watch } from 'vue';
import { t } from '@/composables/i18n';
import type { DagPanelProps } from './types';
import FormSection from './FormSection.vue';
import InfoTip from './InfoTip.vue';
import InputsParametersField from './InputsParametersField.vue';
import OutputVariablesField from './OutputVariablesField.vue';
import VariableValueInput from './VariableValueInput.vue';
import { ensureNumber } from './helpers';

const props = defineProps<DagPanelProps>();
const cfg = props.node.config;

ensureNumber(cfg, 'concurrency', 10);
ensureNumber(cfg, 'batchSize', 100);
if (!Array.isArray(cfg.inputParameters) || !cfg.inputParameters.length) {
  cfg.inputParameters = [{ name: 'input', value: String(cfg.items || ''), type: 'string' }];
}
if (!Array.isArray(cfg.outputs) || !cfg.outputs.length) {
  cfg.outputs = [
    { name: 'output', value: '', type: 'string' },
    { name: '', value: '', type: '' },
  ];
}
if (cfg.outputs.length < 2) cfg.outputs.push({ name: '', value: '', type: '' });

function toNumber(value: string, fallback: number) {
  const number = Number(value);
  return Number.isFinite(number) && number > 0 ? Math.round(number) : fallback;
}

watch(
  () => cfg.inputParameters,
  () => {
    const first = Array.isArray(cfg.inputParameters) ? cfg.inputParameters[0] : null;
    if (first) cfg.items = first.value;
  },
  { deep: true },
);
</script>

<style scoped>
.np-batch-setting-block {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
</style>
