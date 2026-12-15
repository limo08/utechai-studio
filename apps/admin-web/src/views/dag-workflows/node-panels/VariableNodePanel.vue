<template>
  <div class="np-stack">
    <FormSection :title="t('dagWorkflows.npAggregateStrategy')" :tooltip="t('dagWorkflows.npAggregateStrategyTip')">
      <n-select v-model:value="cfg.strategy" size="small" :options="strategyOptions" />
    </FormSection>

    <div class="np-aggregate-groups">
      <div v-for="(group, index) in cfg.groups" :key="index" class="np-group-card">
        <div class="np-group-card-head">
          <input
            class="np-group-title-input"
            :value="group.name"
            :placeholder="`Group${index + 1}`"
            @input="updateGroup(index, { name: ($event.target as HTMLInputElement).value })"
          />
          <button
            class="np-minus-btn"
            type="button"
            :title="t('dagWorkflows.npDelete')"
            :disabled="cfg.groups.length <= 1"
            @click="removeGroup(index)"
          >−</button>
        </div>
        <div class="np-group-value-row">
          <VariableValueInput
            :model-value="group.value"
            :type-value="group.type || 'string'"
            @update:model-value="(value: string) => updateGroup(index, { value })"
            @update:type-value="(value: string) => updateGroup(index, { type: value })"
          />
        </div>
      </div>
      <button class="np-add-group-btn" type="button" @click="addGroup">
        <svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M8 3.2v9.6M3.2 8h9.6" /></svg>
        {{ t('dagWorkflows.npAddGroup') }}
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { t } from '@/composables/i18n';
import type { DagPanelProps } from './types';
import FormSection from './FormSection.vue';
import VariableValueInput from './VariableValueInput.vue';
import { ensureString } from './helpers';

const props = defineProps<DagPanelProps>();
const cfg = props.node.config;

ensureString(cfg, 'strategy', 'first_non_empty');
if (!['first_non_empty', 'last_non_empty', 'first', 'last'].includes(cfg.strategy)) cfg.strategy = 'first_non_empty';
if (!Array.isArray(cfg.groups) || !cfg.groups.length) {
  const legacy = Array.isArray(cfg.inputParameters) && cfg.inputParameters.length
    ? cfg.inputParameters.map((item: any, index: number) => ({
        name: `Group${index + 1}`,
        value: String(item?.value ?? cfg.value ?? ''),
        type: String(item?.type || 'string'),
      }))
    : [
        { name: 'Group1', value: '', type: 'string' },
        { name: 'Group2', value: '', type: 'string' },
      ];
  cfg.groups = legacy;
}

const strategyOptions = computed(() => [
  { label: t('dagWorkflows.npStrategyFirstNonEmpty'), value: 'first_non_empty' },
  { label: t('dagWorkflows.npStrategyLastNonEmpty'), value: 'last_non_empty' },
  { label: t('dagWorkflows.npStrategyFirst'), value: 'first' },
  { label: t('dagWorkflows.npStrategyLast'), value: 'last' },
]);

function updateGroup(index: number, patch: Record<string, any>) {
  cfg.groups[index] = { ...cfg.groups[index], ...patch };
}

function addGroup() {
  cfg.groups.push({ name: `Group${cfg.groups.length + 1}`, value: '', type: 'string' });
}

function removeGroup(index: number) {
  if (cfg.groups.length <= 1) return;
  cfg.groups.splice(index, 1);
}
</script>

<style scoped>
.np-aggregate-groups {
  padding: 12px;
}
</style>
