<template>
  <FormSection :title="title" :tooltip="tooltip">
    <template #action>
      <slot name="action" />
    </template>
    <div class="np-output-list">
      <div v-for="(row, index) in rows" :key="`${row.name}-${index}`" class="np-output-line">
        <span class="np-output-name">{{ row.name }}</span>
        <span class="np-output-type">{{ row.typeLabel || cleanTypeName(row.type) }}</span>
      </div>
    </div>
  </FormSection>
</template>

<script setup lang="ts">
import FormSection from './FormSection.vue';
import { cleanTypeName } from './constants';
import type { OutputSchemaRow } from './types';

withDefaults(defineProps<{
  rows?: OutputSchemaRow[];
  title?: string;
  tooltip?: string;
}>(), {
  rows: () => [],
  title: '',
  tooltip: '',
});
</script>
