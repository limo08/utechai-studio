<template>
  <n-popover
    trigger="click"
    placement="bottom-start"
    :show-arrow="true"
    :width="638"
    :content-style="contentStyle"
    class="batch-settings-popover"
    @update:show="(value: boolean) => emit('update:open', value)"
  >
    <template #trigger>
      <slot />
    </template>
    <div class="batch-settings-panel" @pointerdown.stop>
      <div class="batch-settings-title">{{ t('dagWorkflows.npBatchSettingsTitle') }}</div>

      <div class="batch-setting-row">
        <div class="batch-setting-label">
          <span>{{ t('dagWorkflows.npBatchSize') }}</span>
          <InfoTip :text="t('dagWorkflows.npBatchSizeTip')" />
        </div>
        <input
          class="batch-range"
          type="range"
          :min="1"
          :max="200"
          :value="maxRuns"
          :style="rangeStyle(maxRuns, 1, 200)"
          @input="onRange('maxRuns', $event, 1, 200)"
        />
        <div class="batch-stepper">
          <button type="button" class="batch-stepper-btn" :disabled="maxRuns <= 1" @click="setValue('maxRuns', maxRuns - 1, 1, 200)">−</button>
          <input
            class="batch-stepper-input"
            type="text"
            inputmode="numeric"
            :value="maxRuns"
            @input="onStepperInput('maxRuns', $event, 1, 200)"
            @blur="onStepperBlur('maxRuns', $event, 1, 200)"
          />
          <button type="button" class="batch-stepper-btn" :disabled="maxRuns >= 200" @click="setValue('maxRuns', maxRuns + 1, 1, 200)">＋</button>
        </div>
      </div>

      <div class="batch-setting-row">
        <div class="batch-setting-label">
          <span>{{ t('dagWorkflows.npBatchConcurrency') }}</span>
          <InfoTip :text="t('dagWorkflows.npBatchConcurrencyTip')" />
        </div>
        <input
          class="batch-range"
          type="range"
          :min="1"
          :max="10"
          :value="concurrency"
          :style="rangeStyle(concurrency, 1, 10)"
          @input="onRange('concurrency', $event, 1, 10)"
        />
        <div class="batch-stepper">
          <button type="button" class="batch-stepper-btn" :disabled="concurrency <= 1" @click="setValue('concurrency', concurrency - 1, 1, 10)">−</button>
          <input
            class="batch-stepper-input"
            type="text"
            inputmode="numeric"
            :value="concurrency"
            @input="onStepperInput('concurrency', $event, 1, 10)"
            @blur="onStepperBlur('concurrency', $event, 1, 10)"
          />
          <button type="button" class="batch-stepper-btn" :disabled="concurrency >= 10" @click="setValue('concurrency', concurrency + 1, 1, 10)">＋</button>
        </div>
      </div>
    </div>
  </n-popover>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { t } from '@/composables/i18n';
import InfoTip from './InfoTip.vue';

export interface BatchSettingsValue {
  maxRuns: number;
  concurrency: number;
}

const props = withDefaults(defineProps<{
  modelValue?: Partial<BatchSettingsValue>;
}>(), {
  modelValue: () => ({ maxRuns: 100, concurrency: 10 }),
});

const emit = defineEmits<{
  (event: 'update:modelValue', value: BatchSettingsValue): void;
  (event: 'update:open', value: boolean): void;
}>();

function clamp(value: number, min: number, max: number): number {
  if (!Number.isFinite(value)) return min;
  return Math.max(min, Math.min(max, Math.round(value)));
}

const maxRuns = computed(() => clamp(Number(props.modelValue?.maxRuns ?? 100), 1, 200));
const concurrency = computed(() => clamp(Number(props.modelValue?.concurrency ?? 10), 1, 10));

const contentStyle = {
  padding: '0',
  background: '#ffffff',
  borderRadius: '8px',
  boxShadow: '0 10px 36px rgba(6, 7, 9, 0.14)',
};

function rangeStyle(value: number, min: number, max: number): Record<string, string> {
  const pct = ((value - min) / (max - min)) * 100;
  return { '--batch-pct': `${Math.max(0, Math.min(100, pct))}%` };
}

function update(patch: Partial<BatchSettingsValue>) {
  emit('update:modelValue', {
    maxRuns: maxRuns.value,
    concurrency: concurrency.value,
    ...patch,
  });
}

function setValue(field: keyof BatchSettingsValue, value: number, min: number, max: number) {
  update({ [field]: clamp(value, min, max) });
}

function onRange(field: keyof BatchSettingsValue, event: Event, min: number, max: number) {
  const target = event.target as HTMLInputElement;
  setValue(field, Number(target.value), min, max);
}

function onStepperInput(field: keyof BatchSettingsValue, event: Event, min: number, max: number) {
  const target = event.target as HTMLInputElement;
  const raw = target.value.trim();
  if (!raw) return;
  const parsed = Number(raw);
  if (!Number.isFinite(parsed)) return;
  const current = field === 'maxRuns' ? maxRuns.value : concurrency.value;
  const next = clamp(parsed, min, max);
  if (next !== current) setValue(field, next, min, max);
  if (String(next) !== raw) target.value = String(next);
}

function onStepperBlur(field: keyof BatchSettingsValue, event: Event, min: number, max: number) {
  const target = event.target as HTMLInputElement;
  const current = field === 'maxRuns' ? maxRuns.value : concurrency.value;
  const parsed = Number(target.value.trim());
  if (!Number.isFinite(parsed)) {
    target.value = String(current);
    return;
  }
  const next = clamp(parsed, min, max);
  setValue(field, next, min, max);
  target.value = String(next);
}
</script>

<style scoped>
.batch-settings-panel {
  padding: 24px 26px 28px;
  background: #fff;
  border-radius: 8px;
}

.batch-settings-title {
  margin-bottom: 30px;
  color: #1d2129;
  font-size: 17px;
  font-weight: 600;
  line-height: 24px;
}

.batch-setting-row {
  display: grid;
  grid-template-columns: minmax(150px, 1fr) 180px 184px;
  align-items: center;
  column-gap: 20px;
  min-height: 40px;
}

.batch-setting-row + .batch-setting-row {
  margin-top: 30px;
}

.batch-setting-label {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  color: #1d2129;
  font-size: 15px;
  line-height: 22px;
  white-space: nowrap;
}

.batch-setting-label :deep(.np-info-ico) {
  width: 16px;
  height: 16px;
  color: #86909c;
}

.batch-setting-label :deep(.np-info-ico svg) {
  width: 16px;
  height: 16px;
}

.batch-range {
  width: 180px;
  height: 24px;
  margin: 0;
  padding: 0;
  appearance: none;
  -webkit-appearance: none;
  background: transparent;
  cursor: pointer;
}

.batch-range::-webkit-slider-runnable-track {
  height: 4px;
  border-radius: 2px;
  background: linear-gradient(
    to right,
    #4e40e5 0%,
    #4e40e5 var(--batch-pct, 50%),
    #e5e6eb var(--batch-pct, 50%),
    #e5e6eb 100%
  );
}

.batch-range::-webkit-slider-thumb {
  width: 22px;
  height: 22px;
  margin-top: -9px;
  border: 1px solid #e5e6eb;
  border-radius: 50%;
  background: #f7f7ff;
  box-shadow: 0 2px 7px rgba(6, 7, 9, 0.14);
  -webkit-appearance: none;
  appearance: none;
}

.batch-range::-moz-range-track {
  height: 4px;
  border-radius: 2px;
  background: #e5e6eb;
}

.batch-range::-moz-range-progress {
  height: 4px;
  border-radius: 2px;
  background: #4e40e5;
}

.batch-range::-moz-range-thumb {
  width: 22px;
  height: 22px;
  border: 1px solid #e5e6eb;
  border-radius: 50%;
  background: #f7f7ff;
  box-shadow: 0 2px 7px rgba(6, 7, 9, 0.14);
}

.batch-stepper {
  display: flex;
  align-items: center;
  width: 184px;
  height: 36px;
  border: 1px solid #e5e6eb;
  border-radius: 6px;
  background: #fff;
}

.batch-stepper:focus-within {
  border-color: #4e40e5;
  box-shadow: 0 0 0 2px rgba(81, 71, 255, 0.1);
}

.batch-stepper-btn {
  flex: 0 0 42px;
  width: 42px;
  height: 100%;
  padding: 0;
  border: none;
  background: transparent;
  color: #4e5969;
  font-size: 20px;
  line-height: 1;
  cursor: pointer;
}

.batch-stepper-btn:hover:not(:disabled) {
  color: #1d2129;
}

.batch-stepper-btn:disabled {
  cursor: not-allowed;
  opacity: 0.35;
}

.batch-stepper-input {
  flex: 1;
  min-width: 0;
  width: 100%;
  height: 100%;
  padding: 0;
  border: none;
  outline: none;
  background: transparent;
  color: #1d2129;
  font-family: inherit;
  font-size: 14px;
  text-align: center;
}
</style>
