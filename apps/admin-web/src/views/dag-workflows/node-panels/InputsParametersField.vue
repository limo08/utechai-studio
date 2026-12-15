<template>
  <FormSection :title="title" :tooltip="tooltip" :plain="plain">
    <template #action>
      <slot name="actions" />
      <button v-if="showAdd && !readonly" class="np-add-btn" type="button" :title="addTitle || t('dagWorkflows.npAdd')" @click="addRow">
        <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 3.2v9.6M3.2 8h9.6" /></svg>
      </button>
    </template>
    <div
      v-if="(showName || showValue) && rows.length"
      class="np-columns"
      :class="{ 'np-columns-single': !showValue, 'np-columns-value-only': !showName }"
    >
      <span v-if="showName">{{ nameLabel || t('dagWorkflows.npVariableName') }}</span>
      <span v-if="showValue">{{ valueLabel || t('dagWorkflows.npVariableValue') }}</span>
      <span />
    </div>
    <div
      v-for="(row, index) in rows"
      :key="index"
      class="np-param-row"
      :class="{
        'np-param-row-single': !showValue,
        'np-param-row-value-only': !showName,
        'np-param-row-no-remove': !showRemove || readonly,
      }"
    >
      <n-input
        v-if="showName"
        :value="row.name"
        size="small"
        :placeholder="namePlaceholder || t('dagWorkflows.npInputParamName')"
        :disabled="readonly"
        @update:value="(value: string) => updateName(index, value)"
      />
      <VariableValueInput
        v-if="showValue"
        :model-value="row.value"
        :type-value="row.type || 'string'"
        :placeholder="valuePlaceholder || t('dagWorkflows.npVarValuePlaceholder')"
        :disabled="readonly"
        :show-variable-button="showVariableButton"
        @update:model-value="(value: string) => updateValue(index, value)"
        @update:type-value="(value: string) => updateType(index, value)"
      />
      <button
        v-if="showRemove && !readonly"
        class="np-minus-btn"
        type="button"
        :title="t('dagWorkflows.npDelete')"
        :disabled="rows.length <= minItems"
        @click="removeRow(index)"
      >−</button>
    </div>
    <EmptyState v-if="!rows.length && showEmpty" :text="emptyText || t('dagWorkflows.npParamsEmpty')" />
    <slot />
  </FormSection>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { t } from '@/composables/i18n';
import FormSection from './FormSection.vue';
import VariableValueInput from './VariableValueInput.vue';
import EmptyState from './EmptyState.vue';
import type { InputParameterRow } from './types';

const props = withDefaults(defineProps<{
  modelValue?: InputParameterRow[];
  title?: string;
  tooltip?: string;
  addTitle?: string;
  nameLabel?: string;
  valueLabel?: string;
  namePlaceholder?: string;
  valuePlaceholder?: string;
  emptyText?: string;
  addNamePrefix?: string;
  minItems?: number;
  showName?: boolean;
  showValue?: boolean;
  showAdd?: boolean;
  showRemove?: boolean;
  showVariableButton?: boolean;
  showEmpty?: boolean;
  readonly?: boolean;
  plain?: boolean;
}>(), {
  modelValue: () => [],
  title: '',
  tooltip: '',
  addTitle: '',
  nameLabel: '',
  valueLabel: '',
  namePlaceholder: '',
  valuePlaceholder: '',
  emptyText: '',
  addNamePrefix: 'input_',
  minItems: 0,
  showName: true,
  showValue: true,
  showAdd: true,
  showRemove: true,
  showVariableButton: true,
  showEmpty: true,
  readonly: false,
  plain: false,
});

const emit = defineEmits<{ (event: 'update:modelValue', rows: InputParameterRow[]): void }>();
const rows = computed(() => (Array.isArray(props.modelValue) ? props.modelValue : []));

function emitRows(next: InputParameterRow[]) {
  emit('update:modelValue', next);
}

function updateName(index: number, name: string) {
  emitRows(rows.value.map((row, rowIndex) => (rowIndex === index ? { ...row, name } : row)));
}

function updateValue(index: number, value: string) {
  emitRows(rows.value.map((row, rowIndex) => (rowIndex === index ? { ...row, value } : row)));
}

function updateType(index: number, type: string) {
  emitRows(rows.value.map((row, rowIndex) => (rowIndex === index ? { ...row, type } : row)));
}

function addRow() {
  emitRows([...rows.value, { name: `${props.addNamePrefix}${rows.value.length + 1}`, value: '', type: 'string' }]);
}

function removeRow(index: number) {
  if (rows.value.length <= props.minItems) return;
  emitRows(rows.value.filter((_, rowIndex) => rowIndex !== index));
}
</script>
