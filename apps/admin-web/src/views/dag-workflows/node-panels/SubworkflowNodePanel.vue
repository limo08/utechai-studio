<template>
  <div class="np-stack">
    <FormSection v-if="!cfg.workflow" :title="t('dagWorkflows.npSubworkflow')" :tooltip="t('dagWorkflows.npSubworkflowTip')">
      <button class="np-select-trigger" type="button" @click="pickerOpen = true">
        <span class="np-select-label">{{ t('dagWorkflows.npSubworkflowPlaceholder') }}</span>
        <svg viewBox="0 0 12 12" aria-hidden="true"><path d="m2.5 4.5 3.5 3.5 3.5-3.5" /></svg>
      </button>
    </FormSection>

    <div class="np-section">
      <div class="np-segmented">
        <button type="button" :class="{ active: cfg.batchMode !== 'batch' }" @click="cfg.batchMode = 'single'">{{ t('dagWorkflows.npSingle') }}</button>
        <button type="button" :class="{ active: cfg.batchMode === 'batch' }" @click="cfg.batchMode = 'batch'">{{ t('dagWorkflows.npBatchMode') }}</button>
      </div>
    </div>

    <FormSection :title="t('dagWorkflows.npInput')" :tooltip="t('dagWorkflows.npSubworkflowInputTip')">
      <div class="np-columns">
        <span>{{ t('dagWorkflows.npVariableName') }}</span>
        <span>{{ t('dagWorkflows.npVariableValue') }}</span>
        <span />
      </div>
      <div v-for="(row, index) in argumentRows" :key="index" class="np-param-row">
        <n-input :value="row.name" size="small" :placeholder="t('dagWorkflows.npVariableName')" @update:value="(value: string) => updateArg(index, { name: value })" />
        <VariableValueInput
          :model-value="row.value"
          :type-value="row.type || 'string'"
          @update:model-value="(value: string) => updateArg(index, { value })"
          @update:type-value="(value: string) => updateArg(index, { type: value })"
        />
        <button class="np-minus-btn" type="button" @click="removeArg(index)">−</button>
      </div>
    </FormSection>

    <OutputListField
      :rows="outputRows"
      :title="t('dagWorkflows.npOutput')"
      :tooltip="t('dagWorkflows.npSubworkflowOutputTip')"
    />

    <SettingOnError v-model="cfg.settingOnError" />

    <WorkflowPickerModal v-model:show="pickerOpen" @select="onSelectWorkflow" />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import { t } from '@/composables/i18n';
import type { DagPanelProps } from './types';
import FormSection from './FormSection.vue';
import OutputListField from './OutputListField.vue';
import SettingOnError from './SettingOnError.vue';
import VariableValueInput from './VariableValueInput.vue';
import WorkflowPickerModal from './WorkflowPickerModal.vue';
import { ensureObject, ensureSettingOnError, ensureString, rowsFromObject } from './helpers';

const props = defineProps<DagPanelProps>();
const cfg = props.node.config;

ensureString(cfg, 'workflow', '');
ensureString(cfg, 'workflowName', '');
ensureString(cfg, 'batchMode', 'single');
if (!['single', 'batch'].includes(cfg.batchMode)) cfg.batchMode = 'single';
ensureObject(cfg, 'arguments', {});
if (!Array.isArray(cfg.outputs) || !cfg.outputs.length) {
  cfg.outputs = [{ name: 'output', type: 'string' }];
}
ensureSettingOnError(cfg);

const pickerOpen = ref(false);

const argumentRows = computed(() => {
  if (Array.isArray(cfg.arguments)) {
    return cfg.arguments.map((item: any) => ({
      name: String(item?.name || item?.key || ''),
      value: String(item?.value ?? ''),
      type: String(item?.type || 'string'),
    }));
  }
  return rowsFromObject(cfg.arguments);
});

const outputRows = computed(() => (cfg.outputs || []).map((item: any) => ({
  name: String(item?.name || 'output'),
  type: String(item?.type || 'string'),
})));

function updateArg(index: number, patch: Record<string, any>) {
  if (!Array.isArray(cfg.arguments)) {
    const rows = argumentRows.value.map((row) => ({ ...row }));
    rows[index] = { ...rows[index], ...patch };
    cfg.arguments = rows;
    return;
  }
  cfg.arguments[index] = { ...cfg.arguments[index], ...patch };
}

function removeArg(index: number) {
  if (!Array.isArray(cfg.arguments)) {
    cfg.arguments = argumentRows.value.filter((_, i) => i !== index);
    return;
  }
  cfg.arguments.splice(index, 1);
}

function onSelectWorkflow(workflow: any) {
  cfg.workflow = workflow.slug || workflow.id;
  cfg.workflowName = workflow.name || cfg.workflow;
  if (!props.node.title || props.node.title === '工作流' || props.node.title === t('dagWorkflows.nodeSubworkflow')) {
    props.node.title = cfg.workflowName;
  }
  if (props.node.config) props.node.config.description = workflow.slug || workflow.id;
  const raw = workflow.raw;
  const graph = raw?.editorGraph || raw?.graph;
  const startNodes = Array.isArray(graph?.nodes) ? graph.nodes.filter((node: any) => node.type === 'start') : [];
  const inputs: any[] = [];
  const seenInputs = new Set<string>();
  for (const start of startNodes) {
    for (const item of Array.isArray(start?.config?.inputs) ? start.config.inputs : []) {
      const name = String(item?.name || '');
      if (!name || seenInputs.has(name)) continue;
      seenInputs.add(name);
      inputs.push(item);
    }
  }
  if (inputs.length) {
    cfg.arguments = inputs.map((item: any) => ({
      name: String(item?.name || ''),
      value: '',
      type: String(item?.type || 'string'),
    }));
  } else if (Array.isArray(workflow.tags) && workflow.tags.length) {
    cfg.arguments = workflow.tags
      .filter((tag: string) => tag !== 'USER_INPUT' && tag !== 'BOT_USER_INPUT')
      .map((tag: string) => ({ name: tag, value: '', type: 'string' }));
  }
  const end = graph?.nodes?.find((node: any) => node.type === 'end');
  const outputs = Array.isArray(end?.config?.outputs) ? end!.config.outputs : [];
  if (outputs.length) {
    cfg.outputs = outputs.map((item: any) => ({ name: String(item?.name || 'output'), type: 'string' }));
  }
}

onMounted(() => {
  if (!cfg.workflow) pickerOpen.value = true;
});
</script>
