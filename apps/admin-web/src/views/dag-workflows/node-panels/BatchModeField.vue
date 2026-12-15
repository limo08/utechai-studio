<template>
  <div class="np-batch-mode">
    <n-radio-group :value="modelValue || 'single'" size="small" @update:value="onChange">
      <n-radio-button value="single">{{ t('dagWorkflows.npSingle') }}</n-radio-button>
      <n-radio-button value="batch">{{ t('dagWorkflows.npBatchMode') }}</n-radio-button>
    </n-radio-group>
  </div>
</template>

<script setup lang="ts">
import { t } from '@/composables/i18n';

withDefaults(defineProps<{
  modelValue?: string;
}>(), {
  modelValue: 'single',
});

const emit = defineEmits<{
  (event: 'update:modelValue', value: string): void;
}>();

function onChange(value: string) {
  emit('update:modelValue', value || 'single');
}
</script>
