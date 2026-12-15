<template>
  <FormSection :title="title || t('dagWorkflows.npExceptionHandle')" :tooltip="t('dagWorkflows.npExceptionTip')">
    <div class="np-exception-grid">
      <div class="np-exception-row">
        <span class="np-exception-label">{{ t('dagWorkflows.npOverallTimeout') }}<InfoTip :text="t('dagWorkflows.npOverallTimeoutTip')" /></span>
        <div class="np-unit-input">
          <n-input :value="timeoutText" size="small" @update:value="onTimeout" />
          <span class="np-unit">s</span>
        </div>
      </div>
      <div v-if="showFirstResponse" class="np-exception-row">
        <span class="np-exception-label">{{ t('dagWorkflows.npFirstResponseTimeout') }}<InfoTip :text="t('dagWorkflows.npFirstResponseTimeoutTip')" /></span>
        <div class="np-exception-switch">
          <n-switch :value="!!value.firstResponseTimeout" size="small" @update:value="(v: boolean) => patch({ firstResponseTimeout: v })" />
        </div>
      </div>
      <div class="np-exception-row">
        <span class="np-exception-label">{{ t('dagWorkflows.npRetryTimes') }}</span>
        <n-select :value="retryValue" size="small" :options="retryOptions" @update:value="(v: string) => patch({ retryTimes: v })" />
      </div>
      <div class="np-exception-row">
        <span class="np-exception-label">{{ t('dagWorkflows.npExceptionHandleType') }}</span>
        <n-select :value="handleValue" size="small" :options="handleOptions" @update:value="(v: string) => patch({ handleType: v })" />
      </div>
    </div>
    <JsonCodeBox
      v-if="handleValue === 'return'"
      class="np-mt-8"
      :model-value="defaultContentValue"
      @update:model-value="(v: string) => patch({ defaultContent: v })"
    />
  </FormSection>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { t } from '@/composables/i18n';
import FormSection from './FormSection.vue';
import InfoTip from './InfoTip.vue';
import JsonCodeBox from './JsonCodeBox.vue';
import type { SettingOnErrorValue } from './types';

const props = withDefaults(defineProps<{
  modelValue?: SettingOnErrorValue;
  title?: string;
  showFirstResponse?: boolean;
  defaultTimeout?: number;
  defaultHandleType?: string;
  defaultRetry?: string;
}>(), {
  modelValue: () => ({}),
  title: '',
  showFirstResponse: false,
  defaultTimeout: 60,
  defaultHandleType: 'interrupt',
  defaultRetry: 'none',
});

const emit = defineEmits<{ (event: 'update:modelValue', value: SettingOnErrorValue): void }>();

const value = computed<SettingOnErrorValue>(() => ({
  ...(props.modelValue || {}),
  timeout: Number((props.modelValue as any)?.timeout ?? props.defaultTimeout),
  handleType: String((props.modelValue as any)?.handleType || props.defaultHandleType),
  retryTimes: String((props.modelValue as any)?.retryTimes || (props.modelValue as any)?.retry || props.defaultRetry),
}));

const defaultContentValue = computed(() => String(value.value.defaultContent ?? '{\n  "draft_url": ""\n}'));
const timeoutText = computed(() => String(value.value.timeout ?? props.defaultTimeout));
const retryValue = computed(() => {
  const raw = String(value.value.retryTimes || 'none');
  return ['none', '1', '2', '3'].includes(raw) ? raw : 'none';
});
const handleValue = computed(() => {
  const raw = String(value.value.handleType || props.defaultHandleType);
  if (['interrupt', 'return', 'ignore'].includes(raw)) return raw;
  if (/返回/.test(raw)) return 'return';
  if (/忽略/.test(raw)) return 'ignore';
  return 'interrupt';
});

const retryOptions = computed(() => [
  { label: t('dagWorkflows.npNoRetry'), value: 'none' },
  { label: t('dagWorkflows.npRetryOnce'), value: '1' },
  { label: t('dagWorkflows.npRetryTwice'), value: '2' },
  { label: t('dagWorkflows.npRetryThree'), value: '3' },
]);

const handleOptions = computed(() => [
  { label: t('dagWorkflows.npHandleInterrupt'), value: 'interrupt' },
  { label: t('dagWorkflows.npHandleReturn'), value: 'return' },
  { label: t('dagWorkflows.npHandleIgnore'), value: 'ignore' },
]);

function patch(next: Partial<SettingOnErrorValue>) {
  emit('update:modelValue', { ...(props.modelValue || {}), ...next });
}

function onTimeout(text: string) {
  const number = Number(text);
  patch({ timeout: Number.isFinite(number) ? number : undefined });
}
</script>
