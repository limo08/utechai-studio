<template>
  <div class="np-stack">
    <div class="np-section">
      <div class="np-segmented">
        <button type="button" :class="{ active: cfg.batchMode !== 'batch' }" @click="cfg.batchMode = 'single'">{{ t('dagWorkflows.npSingle') }}</button>
        <button type="button" :class="{ active: cfg.batchMode === 'batch' }" @click="cfg.batchMode = 'batch'">{{ t('dagWorkflows.npBatchMode') }}</button>
      </div>
    </div>

    <InputsParametersField
      v-if="cfg.batchMode === 'batch'"
      v-model="cfg.batch.inputLists"
      :title="t('dagWorkflows.npBatchInputs')"
      :tooltip="t('dagWorkflows.npBatchInputsTip')"
      :add-title="t('dagWorkflows.npAddInput')"
    >
      <template #actions>
        <BatchSettingsPopover v-model="batchSettings">
          <button class="np-action-icon-btn" type="button" :title="t('dagWorkflows.npBatchSettingsTitle')">
            <svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="2.2" /><path d="M8 1.8v1.7M8 12.5v1.7M1.8 8h1.7M12.5 8h1.7M3.6 3.6l1.2 1.2M11.2 11.2l1.2 1.2M12.4 3.6l-1.2 1.2M4.8 11.2l-1.2 1.2" /></svg>
          </button>
        </BatchSettingsPopover>
      </template>
    </InputsParametersField>

    <FormSection :title="t('dagWorkflows.npInput')" :tooltip="t('dagWorkflows.npArgumentsTip')">
      <template #action>
        <button class="np-add-btn" type="button" :title="t('dagWorkflows.npAddInput')" @click="addInput">
          <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 3.2v9.6M3.2 8h9.6" /></svg>
        </button>
      </template>
      <div v-if="cfg.inputParameters.length" class="np-columns">
        <span>{{ t('dagWorkflows.npVariableName') }}</span>
        <span>{{ t('dagWorkflows.npVariableValue') }}</span>
        <span />
      </div>
      <div v-for="(row, index) in cfg.inputParameters" :key="index" class="np-param-row">
        <div class="np-plain-name">
          <span>{{ row.name }}</span><i v-if="row.required" class="np-name-star">*</i>
          <InfoTip :text="row.description || ''" />
        </div>
        <VariableValueInput
          :model-value="row.value"
          :type-value="row.type || 'string'"
          @update:model-value="(value: string) => updateInput(index, { value })"
          @update:type-value="(value: string) => updateInput(index, { type: value })"
        />
        <button class="np-minus-btn" type="button" @click="cfg.inputParameters.splice(index, 1)">−</button>
      </div>
    </FormSection>

    <FormSection :title="t('dagWorkflows.npOutput')" :tooltip="t('dagWorkflows.npToolOutputTip')">
      <div class="np-output-tree">
        <template v-for="(row, index) in cfg.outputs" :key="index">
          <div v-if="row.children && row.children.length" class="np-tree-group">
            <div class="np-tree-parent">
              <svg class="np-tree-caret" viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.4"><path d="m2.5 4.5 3.5 3.5 3.5-3.5" /></svg>
              <span>{{ row.name }}</span>
              <span class="np-type-pill">{{ row.typeLabel || cleanTypeName(row.type) }}</span>
            </div>
            <div class="np-tree-children">
              <div v-for="(child, childIndex) in row.children" :key="childIndex" class="np-tree-leaf">
                <span>{{ child.name }}</span>
                <span class="np-type-pill">{{ cleanTypeName(child.type) }}</span>
              </div>
            </div>
          </div>
          <div v-else class="np-output-line">
            <span class="np-output-name">{{ row.name }}</span>
            <span class="np-output-type">{{ row.typeLabel || cleanTypeName(row.type) }}</span>
          </div>
        </template>
      </div>
    </FormSection>

    <ExceptionSettings
      v-model="cfg.settingOnError"
      :default-timeout="180"
      default-handle-type="return"
    />
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { t } from '@/composables/i18n';
import type { DagPanelProps } from './types';
import ExceptionSettings from './ExceptionSettings.vue';
import FormSection from './FormSection.vue';
import InfoTip from './InfoTip.vue';
import InputsParametersField from './InputsParametersField.vue';
import VariableValueInput from './VariableValueInput.vue';
import BatchSettingsPopover from './BatchSettingsPopover.vue';
import { cleanTypeName } from './constants';
import { ensureArray, ensureObject, ensureSettingOnError, ensureString } from './helpers';

const props = defineProps<DagPanelProps>();
const cfg = props.node.config;

ensureString(cfg, 'capabilityRef', 'coze.plugin.tool');
ensureString(cfg, 'batchMode', 'single');
if (!['single', 'batch'].includes(cfg.batchMode)) cfg.batchMode = 'single';
const batch = ensureObject<{ inputLists: any[]; maxRuns?: number; concurrency?: number }>(cfg, 'batch', { inputLists: [] });
ensureArray(batch, 'inputLists', []);
if (typeof batch.maxRuns !== 'number' || !Number.isFinite(batch.maxRuns)) batch.maxRuns = 100;
if (typeof batch.concurrency !== 'number' || !Number.isFinite(batch.concurrency)) batch.concurrency = 10;
const batchSettings = computed({
  get: () => ({
    maxRuns: Number(batch.maxRuns ?? 100),
    concurrency: Number(batch.concurrency ?? 10),
  }),
  set: (value: { maxRuns: number; concurrency: number }) => {
    batch.maxRuns = value.maxRuns;
    batch.concurrency = value.concurrency;
  },
});
if (!Array.isArray(cfg.inputParameters) || !cfg.inputParameters.length) {
  cfg.inputParameters = [
    { name: 'draft_url', value: '', type: 'string', required: true, description: '' },
    { name: 'keyframes', value: '', type: 'string', required: true, description: '' },
  ];
}
if (!Array.isArray(cfg.outputs) || !cfg.outputs.length) {
  cfg.outputs = [
    { name: 'draft_url', type: 'string' },
    {
      name: 'errorBody',
      type: 'object',
      typeLabel: 'Object',
      children: [
        { name: 'errorMessage', type: 'string' },
        { name: 'errorCode', type: 'string' },
      ],
    },
    { name: 'isSuccess', type: 'boolean' },
  ];
}
const setting = ensureSettingOnError(cfg);
if (!(setting as any).handleType) (setting as any).handleType = 'return';
if (!(setting as any).timeout) (setting as any).timeout = 180;
if (!(setting as any).defaultContent) (setting as any).defaultContent = '{\n  "draft_url": ""\n}';

function updateInput(index: number, patch: Record<string, any>) {
  cfg.inputParameters[index] = { ...cfg.inputParameters[index], ...patch };
}
function addInput() {
  cfg.inputParameters.push({ name: `input_${cfg.inputParameters.length + 1}`, value: '', type: 'string', required: false, description: '' });
}
</script>

<style scoped>
.np-plain-name {
  display: flex;
  align-items: center;
  gap: 4px;
  height: 28px;
  color: rgba(6, 7, 9, 0.82);
  font-size: 12px;
  min-width: 0;
  overflow: hidden;
  white-space: nowrap;
}
.np-name-star {
  color: #f53f3f;
  font-style: normal;
}
.np-tree-group {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.np-output-line {
  display: flex;
  align-items: center;
  gap: 8px;
}
.np-output-name {
  color: rgba(6, 7, 9, 0.82);
  font-size: 12px;
}
.np-output-type {
  display: inline-flex;
  align-items: center;
  height: 18px;
  padding: 0 6px;
  border-radius: 4px;
  background: #f2f3f5;
  color: #4e5969;
  font-size: 11px;
}
</style>
