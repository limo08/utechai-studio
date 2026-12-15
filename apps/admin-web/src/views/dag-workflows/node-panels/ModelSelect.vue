<template>
  <n-select
    :value="modelValue || ''"
    size="small"
    filterable
    :options="options"
    :loading="loading"
    :placeholder="t('dagWorkflows.npSelectModel')"
    @update:value="onChange"
  />
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import { t } from '@/composables/i18n';
import { fetchModelInstances, type ModelInstanceItem } from '@/api/models';

const props = withDefaults(defineProps<{
  modelValue?: string;
  includeDefault?: boolean;
}>(), {
  modelValue: '',
  includeDefault: true,
});

const emit = defineEmits<{
  (event: 'update:modelValue', value: string): void;
}>();

let modelsPromise: Promise<ModelInstanceItem[]> | null = null;
function loadModels(): Promise<ModelInstanceItem[]> {
  if (!modelsPromise) {
    modelsPromise = fetchModelInstances().catch(() => []);
  }
  return modelsPromise;
}

const models = ref<ModelInstanceItem[]>([]);
const loading = ref(true);

onMounted(async () => {
  models.value = await loadModels();
  loading.value = false;
});

const options = computed(() => {
  const list = (models.value || [])
    .filter((model) => model.status === 'active' || model.id === props.modelValue)
    .map((model) => ({
      label: `${model.displayName || model.modelName} (${model.modelName})`,
      value: model.id,
    }));
  if (props.includeDefault) {
    list.unshift({ label: t('dagWorkflows.npDefaultModel'), value: '' });
  }
  if (props.modelValue && !list.some((item) => item.value === props.modelValue)) {
    list.push({ label: props.modelValue, value: props.modelValue });
  }
  return list;
});

function onChange(value: string) {
  emit('update:modelValue', value || '');
}
</script>
