<template>
  <div class="np-stack">
    <FormSection :title="t('dagWorkflows.npLoopSettings')">
      <div class="np-loop-type-wrap">
        <div class="np-field-label">
          <span>{{ t('dagWorkflows.npLoopType') }}</span>
          <InfoTip :text="t('dagWorkflows.npLoopTypeTip')" />
        </div>
        <n-select
          :value="cfg.loopType"
          size="small"
          :options="loopTypeOptions"
          class="np-full"
          @update:value="onLoopTypeChange"
        />
      </div>
      <div v-if="cfg.loopType === 'count'" class="np-loop-count-wrap">
        <div class="np-field-label">
          <span>{{ t('dagWorkflows.npLoopCount') }}</span>
          <InfoTip :text="t('dagWorkflows.npLoopCountTip')" />
        </div>
        <VariableValueInput
          :model-value="String(cfg.loopCount ?? '')"
          type-value="integer"
          @update:model-value="onLoopCountChange"
        />
      </div>
    </FormSection>

    <InputsParametersField
      v-if="cfg.loopType === 'array'"
      v-model="cfg.inputParameters"
      :title="t('dagWorkflows.npLoopArray')"
      :tooltip="t('dagWorkflows.npLoopArrayTip')"
      add-name-prefix="input_"
    />

    <InputsParametersField
      v-model="cfg.variableParameters"
      :title="t('dagWorkflows.npLoopVariables')"
      :tooltip="t('dagWorkflows.npLoopVariablesTip')"
      add-name-prefix="var_"
    />

    <OutputVariablesField
      v-model="cfg.outputs"
      :title="t('dagWorkflows.npOutput')"
      :tooltip="t('dagWorkflows.npLoopOutputTip')"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, watch } from 'vue';
import { t } from '@/composables/i18n';
import type { DagPanelProps } from './types';
import FormSection from './FormSection.vue';
import InfoTip from './InfoTip.vue';
import InputsParametersField from './InputsParametersField.vue';
import OutputVariablesField from './OutputVariablesField.vue';
import VariableValueInput from './VariableValueInput.vue';
import { ensureSettingOnError, ensureString } from './helpers';

const props = defineProps<DagPanelProps>();
const cfg = props.node.config;

ensureString(cfg, 'loopType', 'array');
if (!['array', 'count', 'infinite'].includes(cfg.loopType)) cfg.loopType = 'array';
if (cfg.loopCount == null) cfg.loopCount = String(cfg.maxIterations ?? 10);
else cfg.loopCount = String(cfg.loopCount);
if (!Array.isArray(cfg.inputParameters) || !cfg.inputParameters.length) {
  cfg.inputParameters = [{ name: 'input', value: String(cfg.items || ''), type: 'array' }];
}
if (!Array.isArray(cfg.variableParameters) || !cfg.variableParameters.length) {
  cfg.variableParameters = [{ name: '', value: '', type: 'string' }];
}
if (!Array.isArray(cfg.outputs) || !cfg.outputs.length) {
  cfg.outputs = [
    { name: 'output', value: '', type: 'array' },
    { name: '', value: '', type: '' },
  ];
}
if (cfg.outputs.length < 2) {
  cfg.outputs.push({ name: '', value: '', type: '' });
}
ensureSettingOnError(cfg);

const loopTypeOptions = computed(() => [
  { label: t('dagWorkflows.npLoopTypeArray'), value: 'array' },
  { label: t('dagWorkflows.npLoopTypeCount'), value: 'count' },
  { label: t('dagWorkflows.npLoopTypeInfinite'), value: 'infinite' },
]);

function onLoopTypeChange(value: string) {
  cfg.loopType = ['array', 'count', 'infinite'].includes(value) ? value : 'array';
}

function onLoopCountChange(value: string) {
  cfg.loopCount = value;
}

watch(
  () => [cfg.inputParameters, cfg.loopCount],
  () => {
    const first = Array.isArray(cfg.inputParameters) ? cfg.inputParameters[0] : null;
    if (first) cfg.items = first.value;
    const count = Number(cfg.loopCount);
    if (Number.isFinite(count) && count > 0) cfg.maxIterations = Math.round(count);
  },
  { deep: true },
);
</script>

<style scoped>
.np-loop-type-wrap {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.np-loop-count-wrap {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-top: 12px;
}
</style>
