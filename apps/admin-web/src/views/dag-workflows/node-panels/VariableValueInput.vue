<template>
  <div class="np-value-input" :class="{ multiline, disabled }">
    <TypeSelect
      v-if="showType"
      class="np-value-type"
      :value="typeValue || 'string'"
      :options="typeOptions || SHORT_TYPE_OPTIONS"
      :title="typeLabel"
      :disabled="disabled"
      :allow-file="allowFile"
      @update:value="(value: string) => emit('update:typeValue', value)"
    />
    <ValueExpressionInput
      class="np-value-expr"
      :model-value="modelValue"
      :placeholder="placeholder || t('dagWorkflows.npVarValuePlaceholder')"
      :disabled="disabled"
      :show-variable-button="showVariableButton"
      :multiline="multiline"
      :min-rows="minRows"
      :max-rows="maxRows"
      @update:model-value="(value: string) => emit('update:modelValue', value)"
    />
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { t } from '@/composables/i18n';
import TypeSelect from './TypeSelect.vue';
import ValueExpressionInput from './ValueExpressionInput.vue';
import { SHORT_TYPE_OPTIONS, typeDisplayLabel } from './constants';

const props = withDefaults(defineProps<{
  modelValue?: string;
  typeValue?: string;
  typeOptions?: Array<{ label: string; value: string }>;
  placeholder?: string;
  showType?: boolean;
  showVariableButton?: boolean;
  disabled?: boolean;
  multiline?: boolean;
  minRows?: number;
  maxRows?: number;
  allowFile?: boolean;
}>(), {
  modelValue: '',
  typeValue: 'string',
  typeOptions: undefined,
  placeholder: '',
  showType: true,
  showVariableButton: true,
  disabled: false,
  multiline: false,
  minRows: 2,
  maxRows: 8,
  allowFile: true,
});

const typeLabel = computed(() => typeDisplayLabel(props.typeValue, false));

const emit = defineEmits<{
  (event: 'update:modelValue', value: string): void;
  (event: 'update:typeValue', value: string): void;
}>();
</script>
