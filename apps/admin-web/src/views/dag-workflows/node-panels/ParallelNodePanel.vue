<template>
  <div class="np-stack">
    <FormSection :title="t('dagWorkflows.nodeParallel')">
      <div class="np-hint">{{ t('dagWorkflows.npParallelTip') }}</div>
    </FormSection>
  </div>
</template>

<script setup lang="ts">
import { t } from '@/composables/i18n';
import type { DagPanelProps } from './types';
import FormSection from './FormSection.vue';

defineProps<DagPanelProps>();
</script>
