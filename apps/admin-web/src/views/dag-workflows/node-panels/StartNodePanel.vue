<template>
  <div class="np-stack np-start-panel">
    <FormSection :title="t('dagWorkflows.npInput')" :tooltip="t('dagWorkflows.npStartInputTip')">
      <template #action>
        <button class="np-action-icon-btn" type="button" :title="t('dagWorkflows.npBatchSwitch')">
          <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3 6h10M10.5 3.5 13 6l-2.5 2.5M13 10H3M5.5 7.5 3 10l2.5 2.5" /></svg>
        </button>
        <button class="np-add-btn" type="button" :title="t('dagWorkflows.npAddInput')" @click="addInput">
          <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 3.2v9.6M3.2 8h9.6" /></svg>
        </button>
      </template>
      <div class="np-start-columns">
        <span>{{ t('dagWorkflows.npVariableName') }}</span>
        <span>{{ t('dagWorkflows.npVariableType') }}</span>
        <span class="center">{{ t('dagWorkflows.npRequired') }}</span>
        <span />
        <span />
      </div>
      <div
        v-for="(row, index) in cfg.inputs"
        :key="index"
        class="np-schema-item"
        :class="{ expanded: isExpanded(index) }"
      >
        <div class="np-start-row">
          <n-input
            :value="row.name"
            size="small"
            :placeholder="t('dagWorkflows.npInputParamName')"
            @update:value="(value: string) => updateInput(index, { name: value })"
          />
          <TypeSelect
            :value="row.type || 'string'"
            :options="INPUT_TYPE_OPTIONS"
            :compact="false"
            @update:value="(value: string) => updateInput(index, { type: value })"
          />
          <span class="np-start-check">
            <n-checkbox
              size="small"
              :checked="!!row.required"
              @update:checked="(value: boolean) => updateInput(index, { required: value })"
            />
          </span>
          <ExpandToggle
            :expanded="isExpanded(index)"
            @toggle="toggleExpanded(index)"
          />
          <button
            class="np-minus-btn"
            type="button"
            :title="t('dagWorkflows.npDelete')"
            :disabled="cfg.inputs.length <= 1"
            @click="removeInput(index)"
          >−</button>
        </div>
        <div v-if="isExpanded(index)" class="np-schema-desc">
          <div class="np-schema-desc-label">{{ t('dagWorkflows.npDescription') }}</div>
          <n-input
            :value="row.description || ''"
            size="small"
            :placeholder="t('dagWorkflows.npOutputDescPlaceholder')"
            @update:value="(value: string) => updateInput(index, { description: value })"
          />
        </div>
      </div>
      <EmptyState v-if="!cfg.inputs.length" :text="t('dagWorkflows.npNoInputParams')" />
    </FormSection>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue';
import { t } from '@/composables/i18n';
import type { DagPanelProps } from './types';
import FormSection from './FormSection.vue';
import TypeSelect from './TypeSelect.vue';
import EmptyState from './EmptyState.vue';
import { INPUT_TYPE_OPTIONS } from './constants';
import { ensureArray } from './helpers';
import ExpandToggle from './ExpandToggle.vue';

const props = defineProps<DagPanelProps>();
const cfg = props.node.config;
ensureArray(cfg, 'inputs', [{ name: 'input', type: 'string', required: false, description: '', default: '' }]);
if (!cfg.inputs.length) cfg.inputs = [{ name: 'input', type: 'string', required: false, description: '', default: '' }];

const expandedRows = ref<Record<number, boolean>>({});
function isExpanded(index: number): boolean {
  return Boolean(expandedRows.value[index]);
}
function toggleExpanded(index: number) {
  expandedRows.value = { ...expandedRows.value, [index]: !expandedRows.value[index] };
}

function updateInput(index: number, patch: Record<string, any>) {
  cfg.inputs[index] = { ...cfg.inputs[index], ...patch };
}

function addInput() {
  cfg.inputs.push({
    name: `input_${cfg.inputs.length + 1}`,
    type: 'string',
    required: false,
    description: '',
    default: '',
  });
}

function removeInput(index: number) {
  if (cfg.inputs.length <= 1) return;
  cfg.inputs.splice(index, 1);
}
</script>

<style scoped>
.np-start-columns,
.np-start-row {
  display: grid;
  grid-template-columns: minmax(0, 1.2fr) 31% 28px 24px 20px;
  gap: 6px;
  align-items: center;
}
.np-start-columns {
  margin-bottom: 8px;
  color: #86909c;
  font-size: 12px;
  line-height: 18px;
}
.np-start-columns .center,
.np-start-check {
  display: flex;
  justify-content: center;
}
.np-start-row {
  margin-bottom: 0;
}
</style>
