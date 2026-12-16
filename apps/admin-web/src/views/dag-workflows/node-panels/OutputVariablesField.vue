<template>
  <FormSection :title="title" :tooltip="tooltip">
    <template #action>
      <button v-if="showAdd" class="np-add-btn" type="button" :title="t('dagWorkflows.npAdd')" @click="addRow">
        <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 3.2v9.6M3.2 8h9.6" /></svg>
      </button>
    </template>
    <div v-if="rows.length" class="np-columns np-columns-output">
      <span>{{ t('dagWorkflows.npVariableName') }}</span>
      <span>{{ t('dagWorkflows.npVariableValue') }}</span>
      <span>{{ t('dagWorkflows.npVariableType') }}</span>
      <span />
    </div>
    <div v-for="(row, index) in rows" :key="index" class="np-output-var-item">
      <div class="np-output-var-row">
        <n-input
          :value="row.name"
          size="small"
          :placeholder="t('dagWorkflows.npInputParamName')"
          @update:value="(value: string) => updateRow(index, { name: value })"
        />
        <VariableValueInput
          :model-value="row.value"
          :type-value="row.type || 'string'"
          :allow-file="false"
          @update:model-value="(value: string) => updateRow(index, { value })"
          @update:type-value="(value: string) => updateType(index, value)"
        />
        <span class="np-output-type-chip" :class="{ empty: !row.type }">{{ row.type ? typeLabel(row.type) : t('dagWorkflows.npNoData') }}</span>
        <button
          class="np-minus-btn"
          type="button"
          :disabled="rows.length <= minItems"
          @click="removeRow(index)"
        >−</button>
      </div>
      <OutputChildrenEditor
        v-if="isObjectOutputType(row.type)"
        :model-value="row.children || []"
        @update:model-value="(children: any[]) => updateRow(index, { children })"
      />
    </div>
  </FormSection>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { t } from '@/composables/i18n';
import FormSection from './FormSection.vue';
import VariableValueInput from './VariableValueInput.vue';
import { cleanTypeName, isObjectOutputType } from './constants';
import OutputChildrenEditor from './OutputChildrenEditor.vue';

interface OutputVarRow {
  name: string;
  value?: string;
  type?: string;
  children?: any[];
}

const props = withDefaults(defineProps<{
  modelValue?: OutputVarRow[];
  title?: string;
  tooltip?: string;
  minItems?: number;
  showAdd?: boolean;
}>(), {
  modelValue: () => [],
  title: '',
  tooltip: '',
  minItems: 0,
  showAdd: true,
});

const emit = defineEmits<{ (event: 'update:modelValue', rows: OutputVarRow[]): void }>();
const rows = computed(() => props.modelValue || []);

function typeLabel(type: string) {
  return cleanTypeName(type);
}

function updateRow(index: number, patch: Partial<OutputVarRow>) {
  emit('update:modelValue', (props.modelValue || []).map((row, i) => (i === index ? { ...row, ...patch } : row)));
}

function updateType(index: number, type: string) {
  const row = (props.modelValue || [])[index] || {};
  const patch: Partial<OutputVarRow> = { type };
  if (isObjectOutputType(type) && !Array.isArray(row.children)) patch.children = [];
  updateRow(index, patch);
}

function addRow() {
  emit('update:modelValue', [...(props.modelValue || []), { name: '', value: '', type: '', children: [] }]);
}

function removeRow(index: number) {
  if ((props.modelValue || []).length <= props.minItems) return;
  emit('update:modelValue', (props.modelValue || []).filter((_, i) => i !== index));
}
</script>
