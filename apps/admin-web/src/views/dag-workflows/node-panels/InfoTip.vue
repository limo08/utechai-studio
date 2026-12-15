<template>
  <n-popover v-if="text" trigger="hover" placement="top" :show-arrow="false" :disabled="!text">
    <template #trigger>
      <span class="np-info-ico" aria-hidden="true" @click.stop>
        <svg viewBox="0 0 16 16"><circle cx="8" cy="8" r="6.2" /><path d="M8 7.2v4M8 4.9h.01" /></svg>
      </span>
    </template>
    <div class="np-tip-content">{{ text }}</div>
  </n-popover>
  <span v-else class="np-info-ico" aria-hidden="true" @click.stop>
    <svg viewBox="0 0 16 16"><circle cx="8" cy="8" r="6.2" /><path d="M8 7.2v4M8 4.9h.01" /></svg>
  </span>
</template>

<script setup lang="ts">
defineProps<{ text?: string }>();
</script>
