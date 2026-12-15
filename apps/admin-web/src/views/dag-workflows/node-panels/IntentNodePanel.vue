<template>
  <div class="np-stack">
    <div class="np-section">
      <div class="np-segmented">
        <button type="button" :class="{ active: cfg.mode !== 'full' }" @click="cfg.mode = 'fast'">{{ t('dagWorkflows.npIntentFastMode') }}</button>
        <button type="button" :class="{ active: cfg.mode === 'full' }" @click="cfg.mode = 'full'">{{ t('dagWorkflows.npIntentFullMode') }}</button>
      </div>
    </div>

    <FormSection :title="t('dagWorkflows.npModel')" :tooltip="t('dagWorkflows.npModelTip')">
      <div class="np-model-row">
        <ModelSelect v-model="cfg.modelInstanceId" />
        <button class="np-icon-btn" type="button" :title="t('dagWorkflows.npSettings')">
          <svg viewBox="0 0 16 16" width="15" height="15" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.3"><circle cx="8" cy="8" r="2.2" /><path d="M8 1.8v1.7M8 12.5v1.7M1.8 8h1.7M12.5 8h1.7M3.6 3.6l1.2 1.2M11.2 11.2l1.2 1.2M12.4 3.6l-1.2 1.2M4.8 11.2l-1.2 1.2" /></svg>
        </button>
      </div>
    </FormSection>

    <FormSection :title="t('dagWorkflows.npInput')" :tooltip="t('dagWorkflows.npIntentInputTip')">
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
          <span>{{ row.name }}</span><i v-if="index === 0" class="np-name-star">*</i>
        </div>
        <VariableValueInput
          :model-value="row.value"
          :type-value="row.type || 'string'"
          @update:model-value="(value: string) => updateInput(index, { value })"
          @update:type-value="(value: string) => updateInput(index, { type: value })"
        />
        <button
          class="np-minus-btn"
          type="button"
          :disabled="cfg.inputParameters.length <= 1"
          @click="removeInput(index)"
        >−</button>
      </div>
      <EmptyState v-if="!cfg.inputParameters.length" :text="t('dagWorkflows.npParamsEmpty')" />
    </FormSection>

    <FormSection :title="t('dagWorkflows.npIntentList')" :tooltip="t('dagWorkflows.npIntentListTip')">
      <template #action>
        <button class="np-add-btn" type="button" :title="t('dagWorkflows.npAdd')" @click="addIntent">
          <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 3.2v9.6M3.2 8h9.6" /></svg>
        </button>
      </template>
      <div v-for="(item, index) in cfg.intents" :key="index" class="np-intent-row">
        <span class="np-drag-dots" aria-hidden="true"><i /><i /><i /><i /><i /><i /></span>
        <div class="np-intent-input-wrap">
          <n-input
            :value="item.name"
            size="small"
            :status="!item.name && index === 0 ? 'error' : undefined"
            :placeholder="t('dagWorkflows.npIntentPlaceholder')"
            @update:value="(value: string) => updateIntent(index, value)"
          />
          <div v-if="!item.name && index === 0" class="np-error">{{ t('dagWorkflows.npIntentEmptyError') }}</div>
        </div>
        <button
          class="np-circle-minus"
          type="button"
          :title="t('dagWorkflows.npDelete')"
          :disabled="cfg.intents.length <= 1"
          @click="removeIntent(index)"
        >
          <svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="6.2" /><path d="M5.5 8h5" /></svg>
        </button>
      </div>
      <div class="np-intent-other">{{ t('dagWorkflows.npIntentElse') }}</div>
    </FormSection>

    <OutputListField
      :rows="outputRows"
      :title="t('dagWorkflows.npOutput')"
      :tooltip="t('dagWorkflows.npIntentOutputTip')"
    />

    <ExceptionSettings v-model="cfg.settingOnError" :default-timeout="60" />
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { t } from '@/composables/i18n';
import type { DagPanelProps } from './types';
import ExceptionSettings from './ExceptionSettings.vue';
import FormSection from './FormSection.vue';
import EmptyState from './EmptyState.vue';
import ModelSelect from './ModelSelect.vue';
import OutputListField from './OutputListField.vue';
import VariableValueInput from './VariableValueInput.vue';
import { ensureArray, ensureInputParameters, ensureOutputs, ensureSettingOnError, ensureString } from './helpers';

const props = defineProps<DagPanelProps>();
const cfg = props.node.config;

ensureString(cfg, 'modelInstanceId', '');
ensureString(cfg, 'mode', 'fast');
if (!['fast', 'full'].includes(cfg.mode)) cfg.mode = 'fast';
ensureInputParameters(cfg, [{ name: 'query', value: '', type: 'string' }]);
ensureArray(cfg, 'intents', [{ name: '' }]);
cfg.intents = cfg.intents.map((item: Record<string, any>) => ({
  ...item,
  name: String(item?.name || ''),
}));
if (!cfg.intents.length) cfg.intents = [{ name: '' }];
ensureOutputs(cfg, [
  { name: 'classificationId', type: 'integer' },
]);
ensureSettingOnError(cfg);

const outputRows = computed(() => (cfg.outputs || []).map((item: any) => ({
  name: String(item?.name || 'classificationId'),
  type: String(item?.type || 'integer'),
})));

function updateInput(index: number, patch: Record<string, any>) {
  cfg.inputParameters[index] = { ...cfg.inputParameters[index], ...patch };
}
function addInput() {
  cfg.inputParameters.push({ name: `input_${cfg.inputParameters.length + 1}`, value: '', type: 'string' });
}
function removeInput(index: number) {
  if (cfg.inputParameters.length <= 1) return;
  cfg.inputParameters.splice(index, 1);
}

function addIntent() {
  cfg.intents.push({ name: '' });
}
function updateIntent(index: number, name: string) {
  cfg.intents[index] = { ...cfg.intents[index], name };
}
function removeIntent(index: number) {
  if (cfg.intents.length <= 1) return;
  cfg.intents.splice(index, 1);
}
</script>

<style scoped>
.np-model-row {
  display: flex;
  align-items: center;
  gap: 8px;
}
.np-model-row > :first-child {
  flex: 1;
  min-width: 0;
}
.np-plain-name {
  display: flex;
  align-items: center;
  height: 28px;
  color: rgba(6, 7, 9, 0.82);
  font-size: 12px;
}
.np-name-star,
.np-required-star {
  color: #f53f3f;
  font-style: normal;
}
.np-intent-input-wrap {
  min-width: 0;
}
.np-circle-minus {
  display: inline-grid;
  place-items: center;
  width: 24px;
  height: 24px;
  padding: 0;
  border: none;
  background: transparent;
  color: #4e5969;
  cursor: pointer;
}
.np-circle-minus:disabled {
  opacity: 0.35;
  cursor: not-allowed;
}
.np-circle-minus svg {
  width: 15px;
  height: 15px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.3;
  stroke-linecap: round;
}
</style>
