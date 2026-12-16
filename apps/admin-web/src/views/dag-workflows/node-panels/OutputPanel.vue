<template>
  <div class="np-stack">
    <FormSection :title="t('dagWorkflows.npOutputVariables')" :tooltip="t('dagWorkflows.npOutputVariablesTip')">
      <template #action>
        <button class="np-add-btn" type="button" :title="t('dagWorkflows.npAddOutput')" @click="addOutput">
          <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 3.2v9.6M3.2 8h9.6" /></svg>
        </button>
      </template>
      <div v-if="cfg.outputs.length" class="np-columns">
        <span>{{ t('dagWorkflows.npVariableName') }}</span>
        <span>{{ t('dagWorkflows.npVariableValue') }}</span>
        <span />
      </div>
      <div v-for="(row, index) in cfg.outputs" :key="index" class="np-output-var-item">
        <div class="np-param-row">
          <n-input
            :value="row.name"
            size="small"
            :placeholder="t('dagWorkflows.npVariableName')"
            @update:value="(value: string) => updateOutput(index, { name: value })"
          />
          <VariableValueInput
            :model-value="row.value"
            :type-value="row.type || 'string'"
            :allow-file="false"
            @update:model-value="(value: string) => updateOutput(index, { value })"
            @update:type-value="(value: string) => updateOutputType(index, value)"
          />
          <button
            class="np-minus-btn"
            type="button"
            :title="t('dagWorkflows.npDelete')"
            :disabled="cfg.outputs.length <= 1"
            @click="removeOutput(index)"
          >−</button>
        </div>
        <OutputChildrenEditor
          v-if="isObjectOutputType(row.type)"
          :model-value="row.children || []"
          @update:model-value="(children: any[]) => updateOutput(index, { children })"
        />
      </div>
    </FormSection>

    <FormSection :title="t('dagWorkflows.npOutputContent')" :tooltip="t('dagWorkflows.npAnswerContentTip')">
      <template #action>
        <div class="np-inline-switch">
          <span>{{ t('dagWorkflows.npStreamingOutput') }}</span>
          <InfoTip :text="t('dagWorkflows.npStreamingOutputTip')" />
          <n-switch v-model:value="cfg.streamingOutput" size="small" />
        </div>
      </template>
      <ValueExpressionInput
        v-model="cfg.content"
        multiline
        :min-rows="4"
        :max-rows="12"
        :show-variable-button="false"
        :placeholder="t('dagWorkflows.npOutputContentPlaceholder')"
      />
    </FormSection>
  </div>
</template>

<script setup lang="ts">
import { t } from '@/composables/i18n';
import type { DagPanelProps } from './types';
import FormSection from './FormSection.vue';
import InfoTip from './InfoTip.vue';
import VariableValueInput from './VariableValueInput.vue';
import ValueExpressionInput from './ValueExpressionInput.vue';
import OutputChildrenEditor from './OutputChildrenEditor.vue';
import { isObjectOutputType } from './constants';
import { ensureArray, ensureString } from './helpers';

const props = defineProps<DagPanelProps>();
const cfg = props.node.config;

ensureArray(cfg, 'outputs', [{ name: 'output', value: '', type: 'string' }]);
if (!cfg.outputs.length) cfg.outputs = [{ name: 'output', value: '', type: 'string' }];
ensureString(cfg, 'content', '');
if (typeof cfg.streamingOutput !== 'boolean') cfg.streamingOutput = false;

function updateOutput(index: number, patch: Record<string, any>) {
  cfg.outputs[index] = { ...cfg.outputs[index], ...patch };
}

function updateOutputType(index: number, type: string) {
  const row = cfg.outputs[index] || {};
  const patch: Record<string, any> = { type };
  if (isObjectOutputType(type) && !Array.isArray(row.children)) patch.children = [];
  updateOutput(index, patch);
}

function addOutput() {
  cfg.outputs.push({ name: `output_${cfg.outputs.length + 1}`, value: '', type: 'string', children: [] });
}

function removeOutput(index: number) {
  if (cfg.outputs.length <= 1) return;
  cfg.outputs.splice(index, 1);
}
</script>
