<template>
  <div class="np-empty" :class="{ compact }">
    <svg class="np-empty-ico" viewBox="0 0 36 36" aria-hidden="true">
      <path d="M14 5v4M18 4v5M22 5v4" />
      <path d="M7 13.5 10.5 8h15L29 13.5v10a2 2 0 0 1-2 2H9a2 2 0 0 1-2-2v-10z" />
      <path d="M7 19h7l1.5 3h5L22 19h7" />
    </svg>
    <span>{{ text }}</span>
  </div>
</template>

<script setup lang="ts">
withDefaults(defineProps<{ text?: string; compact?: boolean }>(), { text: '参数为空', compact: false });
</script>
