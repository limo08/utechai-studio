<template>
  <n-dropdown
    trigger="click"
    placement="bottom-start"
    :show-arrow="false"
    :disabled="disabled"
    :options="dropdownOptions"
    @select="onSelect"
  >
    <button
      class="np-type-trigger np-type-select"
      :class="{ compact, disabled }"
      type="button"
      :disabled="disabled"
      v-bind="$attrs"
    >
      <span class="np-type-trigger-label">{{ displayLabel }}</span>
      <svg class="np-type-chevron" viewBox="0 0 12 12" aria-hidden="true">
        <path d="m2.5 4.5 3.5 3.5 3.5-3.5" />
      </svg>
    </button>
  </n-dropdown>
</template>

<script setup lang="ts">
import { computed, h } from 'vue';
import {
  ARRAY_ITEM_TYPES,
  BASE_TYPE_DEFS,
  FILE_ITEM_TYPES,
  TYPE_NAMES,
  normalizeTypeValue,
  parseTypeValue,
  typeDisplayLabel,
} from './constants';

defineOptions({ inheritAttrs: false });

const props = withDefaults(defineProps<{
  value?: string;
  options?: Array<{ label: string; value: string }>;
  compact?: boolean;
  disabled?: boolean;
  allowFile?: boolean;
}>(), {
  value: 'string',
  options: () => [],
  compact: true,
  disabled: false,
  allowFile: true,
});

const emit = defineEmits<{ (event: 'update:value', value: string): void }>();

const parsed = computed(() => parseTypeValue(props.value));
const displayLabel = computed(() => typeDisplayLabel(props.value, props.compact));

function checkIcon(selected: boolean) {
  if (!selected) return h('span', { class: 'np-type-check' });
  return h('span', { class: 'np-type-check' }, [
    h('svg', { viewBox: '0 0 16 16', width: '14', height: '14' }, [
      h('path', {
        d: 'M3.2 8.3l3 3 6.6-6.8',
        fill: 'none',
        stroke: 'currentColor',
        'stroke-width': '1.8',
        'stroke-linecap': 'round',
        'stroke-linejoin': 'round',
      }),
    ]),
  ]);
}

const dropdownOptions = computed(() => {
  const current = parsed.value;
  const baseOptions = BASE_TYPE_DEFS
    .filter((item) => item.value !== 'array' && item.value !== 'file')
    .map((item) => ({
      label: item.name,
      key: item.value,
      icon: () => checkIcon(current.base === item.value),
    }));

  const arrayOption = {
    label: 'Array',
    key: '__array__',
    icon: () => checkIcon(current.base === 'array'),
    children: ARRAY_ITEM_TYPES.map((item) => ({
      label: TYPE_NAMES[item] || item,
      key: `array:${item}`,
      icon: () => checkIcon(current.base === 'array' && (current.element || 'object') === item),
    })),
  };

  const fileOption = {
    label: 'File',
    key: '__file__',
    icon: () => checkIcon(current.base === 'file'),
    children: FILE_ITEM_TYPES.map((item) => ({
      label: TYPE_NAMES[item] || item,
      key: `file:${item}`,
      icon: () => checkIcon(current.base === 'file' && (current.element || 'image') === item),
    })),
  };

  return props.allowFile ? [...baseOptions, arrayOption, fileOption] : [...baseOptions, arrayOption];
});

function onSelect(key: string) {
  if (!key) return;
  if (key.startsWith('array:')) {
    emit('update:value', `array<${key.slice('array:'.length)}>`);
    return;
  }
  if (key.startsWith('file:')) {
    emit('update:value', `file<${key.slice('file:'.length)}>`);
    return;
  }
  if (key === '__array__') {
    emit('update:value', 'array<object>');
    return;
  }
  if (key === '__file__') {
    emit('update:value', 'file<image>');
    return;
  }
  emit('update:value', normalizeTypeValue(key).value || 'string');
}
</script>
