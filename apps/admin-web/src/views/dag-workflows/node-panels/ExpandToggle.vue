<template>
  <button
    class="np-expand-btn"
    :class="{ active: expanded }"
    type="button"
    :title="expanded ? t('dagWorkflows.npCollapse') : t('dagWorkflows.npExpand')"
    @click.stop="emit('toggle')"
  >
    <svg v-if="expanded" viewBox="0 0 16 16" aria-hidden="true">
      <path d="M2.7 9.3h4v4M13.3 6.7h-4v-4M2 14l4.7-4.7M14 2 9.3 6.7" />
    </svg>
    <svg v-else viewBox="0 0 16 16" aria-hidden="true">
      <path d="M9.5 3H13v3.5M6.5 13H3V9.5M13 3 8.8 7.2M3 13l4.2-4.2" />
    </svg>
  </button>
</template>

<script setup lang="ts">
import { t } from '@/composables/i18n';

defineProps<{ expanded: boolean }>();
const emit = defineEmits<{ (event: 'toggle'): void }>();
</script>
