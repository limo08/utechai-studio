<template>
  <FormSection :title="title" :tooltip="tooltip" :plain="plain">
    <template #action>
      <slot name="action" />
      <button v-if="!readonly && showAdd" class="np-add-btn" type="button" :title="addTitle || t('dagWorkflows.npAdd')" @click="addRow">
        <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 3.2v9.6M3.2 8h9.6" /></svg>
      </button>
    </template>
    <div v-if="rows.length" class="np-columns np-columns-schema" :class="{ 'has-required': showRequiredCol }">
      <span>{{ nameLabel || t('dagWorkflows.npVariableName') }}</span>
      <span>{{ typeLabel || t('dagWorkflows.npVariableType') }}</span>
      <span v-if="showRequiredCol">{{ requiredLabel || t('dagWorkflows.npRequired') }}</span>
      <span />
      <span />
    </div>
    <div
      v-for="(row, index) in rows"
      :key="index"
      class="np-schema-item"
      :class="{ expanded: isExpanded(index) }"
    >
      <div class="np-schema-main" :class="{ 'has-required': showRequiredCol }">
        <n-input
          :value="row.name"
          size="small"
          :placeholder="namePlaceholder || t('dagWorkflows.npVariableName')"
          :disabled="readonly"
          @update:value="(value: string) => updateRow(index, { name: value })"
        />
        <TypeSelect
          :value="row.type || 'string'"
          :options="OUTPUT_TYPE_OPTIONS"
            :compact="false"
            :allow-file="false"
          :disabled="readonly"
          @update:value="(value: string) => updateType(index, value)"
        />
        <span v-if="showRequiredCol" class="np-req-cell">
          <n-checkbox
            size="small"
            :checked="!!row.required"
            :disabled="readonly"
            @update:checked="(value: boolean) => updateRow(index, { required: value })"
          />
        </span>
        <ExpandToggle
          v-if="showExpand && !readonly"
          :expanded="isExpanded(index)"
          @toggle="toggleExpanded(index)"
        />
        <button
          v-if="!readonly"
          class="np-minus-btn"
          type="button"
          :title="t('dagWorkflows.npDelete')"
          :disabled="rows.length <= minItems"
          @click="removeRow(index)"
        >−</button>
      </div>
      <div v-if="isExpanded(index)" class="np-schema-desc">
        <div class="np-schema-desc-label">{{ t('dagWorkflows.npDescription') }}</div>
        <n-input
          :value="row.description || ''"
          size="small"
          :placeholder="t('dagWorkflows.npOutputDescPlaceholder')"
          :disabled="readonly"
          @update:value="(value: string) => updateRow(index, { description: value })"
        />
      </div>
      <OutputChildrenEditor
        v-if="!readonly && isObjectOutputType(row.type)"
        :model-value="row.children || []"
        @update:model-value="(children: any[]) => updateRow(index, { children })"
      />
    </div>
    <EmptyState v-if="!rows.length" :text="emptyText || t('dagWorkflows.npParamsEmpty')" />
    <slot />
  </FormSection>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { t } from '@/composables/i18n';
import FormSection from './FormSection.vue';
import TypeSelect from './TypeSelect.vue';
import EmptyState from './EmptyState.vue';
import { OUTPUT_TYPE_OPTIONS, isObjectOutputType } from './constants';
import type { OutputSchemaRow } from './types';
import ExpandToggle from './ExpandToggle.vue';
import OutputChildrenEditor from './OutputChildrenEditor.vue';

const props = withDefaults(defineProps<{
  modelValue?: OutputSchemaRow[];
  title?: string;
  tooltip?: string;
  addTitle?: string;
  nameLabel?: string;
  typeLabel?: string;
  requiredLabel?: string;
  descriptionLabel?: string;
  defaultLabel?: string;
  namePlaceholder?: string;
  emptyText?: string;
  withDescription?: boolean;
  withRequired?: boolean;
  withDefaultValue?: boolean;
  showExpand?: boolean;
  showRequiredCol?: boolean;
  minItems?: number;
  showAdd?: boolean;
  readonly?: boolean;
  plain?: boolean;
  types?: Array<{ label: string; value: string }>;
}>(), {
  modelValue: () => [],
  title: '',
  tooltip: '',
  addTitle: '',
  nameLabel: '',
  typeLabel: '',
  requiredLabel: '',
  descriptionLabel: '',
  defaultLabel: '',
  namePlaceholder: '',
  emptyText: '',
  withDescription: false,
  withRequired: false,
  withDefaultValue: false,
  showExpand: true,
  showRequiredCol: false,
  minItems: 0,
  showAdd: true,
  readonly: false,
  plain: false,
  types: () => OUTPUT_TYPE_OPTIONS,
});

const emit = defineEmits<{ (event: 'update:modelValue', rows: OutputSchemaRow[]): void }>();
const rows = computed(() => (Array.isArray(props.modelValue) ? props.modelValue : []));
const expanded = ref<Record<number, boolean>>({});

function isExpanded(index: number): boolean {
  return Boolean(expanded.value[index]);
}

function toggleExpanded(index: number) {
  expanded.value = { ...expanded.value, [index]: !expanded.value[index] };
}

function updateRow(index: number, patch: Partial<OutputSchemaRow>) {
  emit('update:modelValue', rows.value.map((row, rowIndex) => (rowIndex === index ? { ...row, ...patch } : row)));
}

function updateType(index: number, type: string) {
  const row = rows.value[index] || {};
  const patch: Partial<OutputSchemaRow> = { type };
  if (isObjectOutputType(type) && !Array.isArray(row.children)) patch.children = [];
  updateRow(index, patch);
}

function addRow() {
  emit('update:modelValue', [...rows.value, { name: `output_${rows.value.length + 1}`, type: 'string', description: '', children: [] }]);
}

function removeRow(index: number) {
  if (rows.value.length <= props.minItems) return;
  emit('update:modelValue', rows.value.filter((_, rowIndex) => rowIndex !== index));
}
</script>
