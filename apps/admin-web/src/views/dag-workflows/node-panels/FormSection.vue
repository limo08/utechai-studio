<template>
  <section class="np-section" :class="{ 'np-section-plain': plain }">
    <header
      v-if="title || tooltip || $slots.action || canCollapse"
      class="np-section-head"
      :class="{ 'is-clickable': canCollapse, 'is-closed': !open }"
      @click="onHeadClick"
    >
      <div class="np-section-title">
        <span v-if="canCollapse" class="np-section-arrow" :class="{ open }" aria-hidden="true">
          <svg viewBox="0 0 12 12"><path d="M2.2 4.1 6 8l3.8-3.9" /></svg>
        </span>
        <span v-if="title">{{ title }}</span>
        <span v-if="required" class="np-required">*</span>
        <InfoTip v-if="tooltip" :text="tooltip" />
      </div>
      <div class="np-section-actions" @click.stop>
        <slot name="action" />
      </div>
    </header>
    <div v-show="open" class="np-section-body" :class="{ 'has-no-head': !title && !tooltip && !$slots.action }">
      <slot />
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import InfoTip from './InfoTip.vue';

const props = withDefaults(defineProps<{
  title?: string;
  tooltip?: string;
  collapsible?: boolean;
  defaultOpen?: boolean;
  plain?: boolean;
  required?: boolean;
}>(), {
  collapsible: true,
  defaultOpen: true,
  plain: false,
  required: false,
});

const open = ref(props.defaultOpen);
const canCollapse = computed(() => props.collapsible && Boolean(props.title));

function onHeadClick() {
  if (canCollapse.value) open.value = !open.value;
}
</script>
