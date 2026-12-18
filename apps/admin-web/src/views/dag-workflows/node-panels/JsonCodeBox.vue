<template>
  <div class="np-json-box">
    <div class="np-json-box-head">
      <span>{{ title || t('dagWorkflows.npCustomReturn') }}</span>
      <div class="np-json-box-actions">
        <button type="button" :title="t('dagWorkflows.npFormatJson')" @click="formatJson">
          <svg viewBox="0 0 16 16"><path d="M13 8a5 5 0 1 1-1.5-3.6M13 3v3h-3" /></svg>
        </button>
        <button type="button" :title="t('dagWorkflows.npAutocomplete')">
          <svg viewBox="0 0 16 16"><circle cx="8" cy="8" r="2.2" /><path d="M8 1.8v1.7M8 12.5v1.7M1.8 8h1.7M12.5 8h1.7M3.6 3.6l1.2 1.2M11.2 11.2l1.2 1.2M12.4 3.6l-1.2 1.2M4.8 11.2l-1.2 1.2" /></svg>
        </button>
        <button type="button" :title="t('dagWorkflows.npCopy')" @click="copy">
          <svg viewBox="0 0 16 16"><rect x="5" y="5" width="8" height="9" rx="1.5" /><path d="M10.5 5V3.5A1.5 1.5 0 0 0 9 2H4.5A1.5 1.5 0 0 0 3 3.5v7A1.5 1.5 0 0 0 4.5 12H5" /></svg>
        </button>
      </div>
    </div>
    <div class="np-json-box-body">
      <div class="np-json-gutter" aria-hidden="true">
        <span v-for="n in lineCount" :key="n">{{ n }}</span>
      </div>
      <textarea
        class="np-json-textarea"
        :value="modelValue"
        spellcheck="false"
        @input="onInput(($event.target as HTMLTextAreaElement).value)"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { t } from '@/composables/i18n';

const props = withDefaults(defineProps<{ modelValue?: string; title?: string }>(), {
  modelValue: '{}',
  title: '',
});
const emit = defineEmits<{ (event: 'update:modelValue', value: string): void }>();

const lineCount = computed(() => Math.max(3, String(props.modelValue || '').split('\n').length));

function onInput(value: string) {
  emit('update:modelValue', value);
}

function formatJson() {
  try {
    const parsed = JSON.parse(props.modelValue || '{}');
    emit('update:modelValue', JSON.stringify(parsed, null, 2));
  } catch {
    // keep the text as-is when it is not valid JSON
  }
}

async function copy() {
  try {
    await navigator.clipboard.writeText(props.modelValue || '');
  } catch {
    // ignore clipboard errors
  }
}
</script>
