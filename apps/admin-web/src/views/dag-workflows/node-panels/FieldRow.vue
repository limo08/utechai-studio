<template>
  <div class="np-field" :class="{ inline }">
    <div v-if="label" class="np-field-label" :class="{ 'sr-only': inline }">
      <span>{{ label }}</span>
      <span v-if="required" class="np-required">*</span>
      <InfoTip v-if="tooltip" :text="tooltip" />
      <slot name="extra" />
    </div>
    <div class="np-field-control" :class="{ 'has-label': label && inline }">
      <span v-if="label && inline" class="np-inline-field-label">{{ label }}<InfoTip v-if="tooltip" :text="tooltip" /></span>
      <slot />
    </div>
  </div>
</template>

<script setup lang="ts">
import InfoTip from './InfoTip.vue';

withDefaults(defineProps<{
  label?: string;
  tooltip?: string;
  required?: boolean;
  inline?: boolean;
}>(), {
  required: false,
  inline: false,
});
</script>
