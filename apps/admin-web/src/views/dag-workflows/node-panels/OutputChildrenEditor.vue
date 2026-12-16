<template>
  <div class="oc-children" :class="{ 'is-nested': depth > 0 }">
    <div class="oc-head">
      <span class="oc-title">{{ title || t('dagWorkflows.npOutputChildren') }}</span>
      <button
        class="oc-head-add"
        type="button"
        :title="t('dagWorkflows.npAddSubItem')"
        @click="addChild"
      >
        <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 3.2v9.6M3.2 8h9.6" /></svg>
      </button>
    </div>
    <div v-if="rows.length" class="oc-list">
      <template v-for="(child, index) in rows" :key="index">
        <div class="oc-row">
          <span class="oc-indent" aria-hidden="true" />
          <n-input
            :value="child.name || ''"
            size="small"
            :placeholder="t('dagWorkflows.npInputParamName')"
            @update:value="(value: string) => updateChild(index, { name: value })"
          />
          <TypeSelect
            :value="child.type || 'string'"
            :options="OUTPUT_TYPE_OPTIONS"
            :compact="false"
            :allow-file="false"
            @update:value="(value: string) => onTypeChange(index, value)"
          />
          <button
            class="np-minus-btn"
            type="button"
            :title="t('dagWorkflows.npDelete')"
            @click="removeChild(index)"
          >−</button>
        </div>
        <OutputChildrenEditor
          v-if="isObjectOutputType(child.type)"
          :model-value="child.children || []"
          :depth="depth + 1"
          @update:model-value="(value: any[]) => updateChild(index, { children: value })"
        />
      </template>
    </div>
    <div v-else class="oc-empty">{{ t('dagWorkflows.npNoSubItems') }}</div>
    <button class="oc-add-btn" type="button" @click="addChild">
      + {{ t('dagWorkflows.npAddSubItem') }}
    </button>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { t } from '@/composables/i18n';
import TypeSelect from './TypeSelect.vue';
import { OUTPUT_TYPE_OPTIONS, isObjectOutputType } from './constants';

defineOptions({ name: 'OutputChildrenEditor' });

const props = withDefaults(defineProps<{
  modelValue?: Array<Record<string, any>>;
  depth?: number;
  title?: string;
}>(), {
  modelValue: () => [],
  depth: 0,
  title: '',
});

const emit = defineEmits<{ (event: 'update:modelValue', rows: Array<Record<string, any>>): void }>();
const rows = computed(() => (Array.isArray(props.modelValue) ? props.modelValue : []));

function updateChild(index: number, patch: Record<string, any>) {
  emit('update:modelValue', rows.value.map((row, rowIndex) => (rowIndex === index ? { ...row, ...patch } : row)));
}

function onTypeChange(index: number, type: string) {
  const row = rows.value[index] || {};
  const patch: Record<string, any> = { type };
  if (isObjectOutputType(type) && !Array.isArray(row.children)) patch.children = [];
  updateChild(index, patch);
}

function addChild() {
  emit('update:modelValue', [...rows.value, { name: '', type: 'string', description: '', children: [] }]);
}

function removeChild(index: number) {
  emit('update:modelValue', rows.value.filter((_, rowIndex) => rowIndex !== index));
}
</script>

<style scoped>
.oc-children {
  margin-top: 6px;
  padding: 6px 8px 8px;
  border: 1px solid #e8eaef;
  border-radius: 6px;
  background: #f7f8fa;
}

.oc-children.is-nested {
  margin-left: 2px;
  background: #f2f3f5;
}

.oc-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  min-height: 20px;
}

.oc-title {
  color: #86909c;
  font-size: 11px;
  line-height: 16px;
}

.oc-head-add {
  display: inline-grid;
  place-items: center;
  width: 20px;
  height: 20px;
  padding: 0;
  border: none;
  border-radius: 5px;
  background: rgba(78, 64, 229, 0.08);
  color: #4e40e5;
  cursor: pointer;
}

.oc-head-add:hover {
  background: rgba(78, 64, 229, 0.16);
}

.oc-head-add svg {
  width: 12px;
  height: 12px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.7;
  stroke-linecap: round;
}

.oc-row {
  display: grid;
  grid-template-columns: 8px minmax(0, 1fr) 108px 24px;
  align-items: center;
  gap: 6px;
  margin-top: 6px;
}

.oc-indent {
  width: 2px;
  height: 16px;
  border-radius: 1px;
  background: #d9dde6;
}

.oc-empty {
  padding: 4px 0 2px;
  color: #a9b0bd;
  font-size: 11px;
  line-height: 16px;
}

.oc-add-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  width: 100%;
  height: 26px;
  margin-top: 6px;
  border: 1px dashed #d9dde6;
  border-radius: 6px;
  background: transparent;
  color: #4e40e5;
  font-size: 11px;
  cursor: pointer;
  transition: border-color 0.12s ease, background-color 0.12s ease;
}

.oc-add-btn:hover {
  border-color: #b9bdf5;
  background: rgba(78, 64, 229, 0.06);
}
</style>
