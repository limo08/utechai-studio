<template>
  <OutputPanel :node="node" :graph="graph" />
</template>

<script setup lang="ts">
import type { DagPanelProps } from './types';
import OutputPanel from './OutputPanel.vue';

defineProps<DagPanelProps>();
</script>
