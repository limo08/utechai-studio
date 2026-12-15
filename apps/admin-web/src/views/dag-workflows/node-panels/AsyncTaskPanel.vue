<template>
  <div class="np-stack">
    <FormSection :title="t('dagWorkflows.npAsyncTask')">
      <template #action>
        <button class="np-add-btn" type="button" :title="t('dagWorkflows.npAddTask')" @click="addTask">
          <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 3.2v9.6M3.2 8h9.6" /></svg>
        </button>
      </template>
      <EmptyState v-if="!cfg.tasks.length" :text="t('dagWorkflows.npAsyncTaskEmpty')" />
      <div v-else class="np-known-kb-row">
        <span>{{ cfg.tasks[0].name }}</span>
        <button class="np-minus-btn" type="button" @click="cfg.tasks.splice(0, 1)">−</button>
      </div>
    </FormSection>

    <FormSection :title="t('dagWorkflows.npInput')">
      <div class="np-async-input-hint">{{ t('dagWorkflows.npAsyncTaskInputHint') }}</div>
    </FormSection>

    <OutputListField
      :rows="[
        { name: 'taskId', type: 'string' },
        { name: 'msg', type: 'string' },
      ]"
      :title="t('dagWorkflows.npOutput')"
      :tooltip="t('dagWorkflows.npAsyncTaskOutputTip')"
    />
  </div>
</template>

<script setup lang="ts">
import { t } from '@/composables/i18n';
import type { DagPanelProps } from './types';
import EmptyState from './EmptyState.vue';
import FormSection from './FormSection.vue';
import OutputListField from './OutputListField.vue';
import { ensureArray } from './helpers';

const props = defineProps<DagPanelProps>();
const cfg = props.node.config;
ensureArray(cfg, 'tasks', []);
if (Array.isArray(cfg.tasks) && cfg.tasks.length && typeof cfg.tasks[0] === 'string') {
  cfg.tasks = cfg.tasks.map((name: string) => ({ name }));
}

function addTask() {
  if (cfg.tasks.length >= 1) return;
  cfg.tasks.push({ name: '异步任务' });
}
</script>

<style scoped>
.np-known-kb-row {
  display: flex;
  align-items: center;
  gap: 8px;
  min-height: 34px;
  padding: 0 8px;
  border: 1px solid #e5e6eb;
  border-radius: 6px;
  background: #fff;
  font-size: 12px;
}
.np-async-input-hint {
  padding: 22px 0 26px;
  color: #86909c;
  font-size: 12px;
  text-align: center;
}
</style>
