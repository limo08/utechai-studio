<template>
  <div class="np-stack">
    <FormSection :title="visual.label">
      <div class="np-hint">{{ visual.description }}</div>
    </FormSection>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import type { DagPanelProps } from './types';
import FormSection from './FormSection.vue';
import { visualForNode } from './nodeMeta';

const props = defineProps<DagPanelProps>();
const visual = computed(() => visualForNode(props.node));
</script>
