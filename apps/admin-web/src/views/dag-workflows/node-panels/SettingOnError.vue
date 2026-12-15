<template>
  <FormSection :title="t('dagWorkflows.npExceptionIgnore')" :tooltip="t('dagWorkflows.npExceptionTip')">
    <template #action>
      <n-switch :value="!!value.settingOnErrorIsOpen" size="small" @update:value="onToggle" />
    </template>
    <div class="np-hint">{{ t('dagWorkflows.npExceptionDesc') }}</div>
    <template v-if="value.settingOnErrorIsOpen">
      <div class="np-sub-label">{{ t('dagWorkflows.npExceptionDefaultOutput') }}</div>
      <JsonCodeBox
        :model-value="value.json || '{}'"
        @update:model-value="onJsonChange"
      />
    </template>
  </FormSection>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { t } from '@/composables/i18n';
import FormSection from './FormSection.vue';
import JsonCodeBox from './JsonCodeBox.vue';
import type { SettingOnErrorValue } from './types';

const props = withDefaults(defineProps<{ modelValue?: SettingOnErrorValue }>(), {
  modelValue: () => ({ settingOnErrorIsOpen: false, json: '{}' }),
});
const emit = defineEmits<{ (event: 'update:modelValue', value: SettingOnErrorValue): void }>();

const value = computed(() => ({ settingOnErrorIsOpen: false, json: '{}', ...(props.modelValue || {}) }));
function onToggle(open: boolean) {
  emit('update:modelValue', { ...value.value, settingOnErrorIsOpen: open });
}
function onJsonChange(json: string) {
  emit('update:modelValue', { ...value.value, json });
}
</script>
