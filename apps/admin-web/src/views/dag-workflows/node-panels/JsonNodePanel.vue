<template>
  <div class="np-stack">
    <FormSection :title="t('dagWorkflows.npInput')" :tooltip="t('dagWorkflows.npJsonInputTip')">
      <VariableValueInput
        :model-value="inputRows[0]?.value || ''"
        :type-value="inputRows[0]?.type || 'string'"
        @update:model-value="(value: string) => updateInput(0, value)"
        @update:type-value="(value: string) => updateInputType(0, value)"
      />
    </FormSection>

    <FormSection v-if="isParse" :title="t('dagWorkflows.npOutput')" :tooltip="t('dagWorkflows.npJsonOutputTip')">
      <template #action>
        <button class="np-action-icon-btn" type="button" :title="t('dagWorkflows.npSettings')">
          <svg viewBox="0 0 16 16" aria-hidden="true"><rect x="2.5" y="3.5" width="11" height="9" rx="1.2" /><path d="M5.5 8h5M8 5.5v5" /></svg>
        </button>
      </template>
      <div v-if="outputRows.length" class="np-json-output-cols">
        <span>{{ t('dagWorkflows.npVariableName') }}</span>
        <span>{{ t('dagWorkflows.npVariableType') }}</span>
        <span />
        <span />
        <span />
      </div>
      <div
        v-for="(row, index) in outputRows"
        :key="index"
        class="np-schema-item"
        :class="{ expanded: isExpanded(index) }"
      >
        <div class="np-json-output-row">
          <n-input :value="row.name" size="small" disabled />
          <TypeSelect
            :value="row.type || 'object'"
            :options="OUTPUT_TYPE_OPTIONS"
            :compact="false"
            :allow-file="false"
            @update:value="(value: string) => updateOutputType(index, value)"
          />
          <ExpandToggle
            :expanded="isExpanded(index)"
            @toggle="toggleExpanded(index)"
          />
          <button class="np-icon-btn np-brace-btn" type="button" title="Schema">
            <span>{}_</span>
          </button>
          <button class="np-minus-btn" type="button" :disabled="outputRows.length <= 1" @click="removeOutput(index)">−</button>
        </div>
        <div v-if="isExpanded(index)" class="np-schema-desc">
          <div class="np-schema-desc-label">{{ t('dagWorkflows.npDescription') }}</div>
          <n-input
            :value="(row as any).description || ''"
            size="small"
            :placeholder="t('dagWorkflows.npOutputDescPlaceholder')"
            @update:value="(value: string) => updateOutput(index, { description: value })"
          />
        </div>
        <OutputChildrenEditor
          v-if="isObjectOutputType(row.type)"
          :model-value="(row as any).children || []"
          @update:model-value="(children: any[]) => updateOutput(index, { children })"
        />
      </div>
    </FormSection>

    <OutputListField
      v-else
      :rows="outputListRows"
      :title="t('dagWorkflows.npOutput')"
      :tooltip="t('dagWorkflows.npJsonOutputTip')"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { t } from '@/composables/i18n';
import type { DagPanelProps } from './types';
import FormSection from './FormSection.vue';
import OutputListField from './OutputListField.vue';
import TypeSelect from './TypeSelect.vue';
import VariableValueInput from './VariableValueInput.vue';
import { OUTPUT_TYPE_OPTIONS, isObjectOutputType } from './constants';
import OutputChildrenEditor from './OutputChildrenEditor.vue';
import { ensureString } from './helpers';
import ExpandToggle from './ExpandToggle.vue';

const props = defineProps<DagPanelProps>();
const cfg = props.node.config;
const title = String(props.node.title || '');

const isParse = computed(() => {
  if (/反序列化|deserialize/i.test(title)) return true;
  if (/序列化|stringify/i.test(title)) return false;
  return cfg.mode === 'parse' || cfg.mode === 'deserialize' || cfg.mode === 'object';
});
cfg.mode = isParse.value ? 'parse' : 'stringify';
ensureString(cfg, 'mode', isParse.value ? 'parse' : 'stringify');

if (!Array.isArray(cfg.inputParameters) || !cfg.inputParameters.length) {
  cfg.inputParameters = [{ name: 'input', value: String(cfg.input || ''), type: 'string' }];
}
if (!Array.isArray(cfg.outputs) || !cfg.outputs.length) {
  cfg.outputs = isParse.value
    ? [{ name: 'output', type: 'object', children: [] }]
    : [{ name: 'output', type: 'string', children: [] }];
}
if (isParse.value) {
  cfg.outputs[0].type = cfg.outputs[0].type || 'object';
}
cfg.outputKey = cfg.outputs?.[0]?.name || 'output';

const inputRows = computed(() => cfg.inputParameters as Array<{ name: string; value: string; type?: string }>);
const outputRows = computed(() => cfg.outputs as Array<{ name: string; type?: string }>);
const outputListRows = computed(() => outputRows.value.map((row) => ({ name: row.name, type: row.type || 'string' })));
const expandedRows = ref<Record<number, boolean>>({});
function isExpanded(index: number): boolean {
  return Boolean(expandedRows.value[index]);
}
function toggleExpanded(index: number) {
  expandedRows.value = { ...expandedRows.value, [index]: !expandedRows.value[index] };
}

function updateInput(index: number, value: string) {
  cfg.inputParameters[index] = { ...cfg.inputParameters[index], value };
  cfg.input = value;
}
function updateInputType(index: number, type: string) {
  cfg.inputParameters[index] = { ...cfg.inputParameters[index], type };
}
function updateOutput(index: number, patch: Record<string, any>) {
  cfg.outputs[index] = { ...cfg.outputs[index], ...patch };
}
function updateOutputType(index: number, type: string) {
  const row = cfg.outputs[index] || {};
  const patch: Record<string, any> = { type };
  if (isObjectOutputType(type) && !Array.isArray(row.children)) patch.children = [];
  updateOutput(index, patch);
}
function removeOutput(index: number) {
  if (cfg.outputs.length <= 1) return;
  cfg.outputs.splice(index, 1);
}

watch(() => cfg.outputs?.[0]?.name, (name) => {
  if (name) cfg.outputKey = name;
}, { immediate: true });
</script>

<style scoped>
.np-json-output-cols,
.np-json-output-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 31% 24px 28px 20px;
  gap: 5px;
  align-items: center;
}
.np-json-output-cols {
  margin-bottom: 8px;
  color: #86909c;
  font-size: 12px;
}
.np-json-output-row {
  margin-bottom: 0;
}
.np-brace-btn {
  font-size: 12px;
  color: #4e5969;
}
</style>
