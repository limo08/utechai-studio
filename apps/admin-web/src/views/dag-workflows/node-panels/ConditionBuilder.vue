<template>
  <div class="np-cond-list" :class="{ 'is-single': single }">
    <div v-if="!single" class="np-cond-header">
      <span class="np-cond-header-title">{{ t('dagWorkflows.npConditionBranch') }}</span>
      <button class="np-add-btn" type="button" :title="t('dagWorkflows.npAddCondition')" @click="addBranch">
        <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 3.2v9.6M3.2 8h9.6" /></svg>
      </button>
    </div>

    <div
      v-for="(branch, branchIndex) in visibleBranches"
      :key="branchIndex"
      class="np-cond-branch"
      :class="{ 'np-cond-branch-single': single }"
    >
      <div v-if="!single" class="np-cond-branch-head">
        <div class="np-cond-branch-title">
          <span class="np-drag-dots" aria-hidden="true"><i /><i /><i /><i /><i /><i /></span>
          <span>{{ branchIndex === 0 ? t('dagWorkflows.npConditionIf') : t('dagWorkflows.npConditionElseIf') }}</span>
          <span class="np-cond-priority">{{ t('dagWorkflows.npConditionPriority') }} {{ branchIndex + 1 }}</span>
        </div>
        <button
          v-if="visibleBranches.length > 1"
          class="np-minus-btn"
          type="button"
          :title="t('dagWorkflows.npDelete')"
          @click="removeBranch(branchIndex)"
        >−</button>
      </div>

      <div class="np-cond-branch-body">
        <div v-if="!single" class="np-cond-prefix">
          <n-select
            :value="branch.logic || 'AND'"
            size="small"
            :options="logicOptions"
            :consistent-menu-width="false"
            @update:value="(value: 'AND' | 'OR') => updateLogic(branchIndex, value)"
          />
        </div>
        <div class="np-cond-items">
          <div v-for="(condition, conditionIndex) in branch.conditions" :key="conditionIndex" class="np-cond-row">
            <div class="np-cond-value-row">
              <n-select
                :value="condition.left || ''"
                size="small"
                filterable
                clearable
                :options="variableOptions"
                :placeholder="t('dagWorkflows.npPleaseSelect')"
                @update:value="(value: string) => updateCondition(branchIndex, conditionIndex, { left: value || '' })"
              />
              <span class="np-cond-order" aria-hidden="true">
                <svg viewBox="0 0 12 12"><path d="M6 1.8 9 5H3zM6 10.2 3 7h6z" /></svg>
              </span>
              <button
                v-if="branch.conditions.length > 1"
                class="np-minus-btn"
                type="button"
                :title="t('dagWorkflows.npDelete')"
                @click="removeCondition(branchIndex, conditionIndex)"
              >−</button>
            </div>
            <div class="np-cond-value-row">
              <VariableValueInput
                :model-value="condition.right || ''"
                :type-value="(condition as any).rightType || 'string'"
                @update:model-value="(value: string) => updateCondition(branchIndex, conditionIndex, { right: value })"
                @update:type-value="(value: string) => updateCondition(branchIndex, conditionIndex, { rightType: value } as any)"
              />
            </div>
          </div>
          <button class="np-cond-add-btn" type="button" @click="addCondition(branchIndex)">
            <svg viewBox="0 0 16 16" width="12" height="12" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M8 3.2v9.6M3.2 8h9.6" /></svg>
            {{ t('dagWorkflows.npConditionAddCondition') }}
          </button>
        </div>
      </div>
    </div>

    <div v-if="!single" class="np-cond-else">{{ t('dagWorkflows.npConditionElse') }}</div>
  </div>
</template>

<script setup lang="ts">
import { computed, inject } from 'vue';
import { t } from '@/composables/i18n';
import VariableValueInput from './VariableValueInput.vue';
import { NODE_PANEL_CONTEXT } from './types';
import type { ConditionBranch, ConditionRow } from './types';

const props = withDefaults(defineProps<{
  modelValue?: ConditionBranch[];
  single?: boolean;
}>(), {
  modelValue: () => [],
  single: false,
});

const emit = defineEmits<{ (event: 'update:modelValue', branches: ConditionBranch[]): void }>();
const context = inject(NODE_PANEL_CONTEXT, null);

const visibleBranches = computed(() => (Array.isArray(props.modelValue) ? props.modelValue : []));
const logicOptions = computed(() => [
  { label: t('dagWorkflows.npLogicAnd'), value: 'AND' },
  { label: t('dagWorkflows.npLogicOr'), value: 'OR' },
]);
const variableOptions = computed(() => {
  const variables = context?.variables.value || [];
  const options = variables.map((item) => ({ label: `${item.group} · ${item.label.split('.').slice(1).join('.')}`, value: item.ref }));
  const branches = visibleBranches.value;
  for (const branch of branches) {
    for (const condition of branch.conditions || []) {
      if (condition.left && !options.some((item) => item.value === condition.left)) {
        options.push({ label: condition.left, value: condition.left });
      }
    }
  }
  return options;
});

function emitBranches(next: ConditionBranch[]) {
  emit('update:modelValue', next);
}

function addBranch() {
  emitBranches([...visibleBranches.value, {
    logic: 'AND',
    conditions: [{ left: '', operator: 'equals', right: '' }],
  }]);
}

function removeBranch(index: number) {
  if (visibleBranches.value.length <= 1) return;
  emitBranches(visibleBranches.value.filter((_, i) => i !== index));
}

function updateLogic(index: number, logic: 'AND' | 'OR') {
  emitBranches(visibleBranches.value.map((branch, i) => (i === index ? { ...branch, logic } : branch)));
}

function addCondition(branchIndex: number) {
  emitBranches(visibleBranches.value.map((branch, i) => (
    i === branchIndex
      ? { ...branch, conditions: [...branch.conditions, { left: '', operator: 'equals', right: '' }] }
      : branch
  )));
}

function removeCondition(branchIndex: number, conditionIndex: number) {
  emitBranches(visibleBranches.value.map((branch, i) => (
    i === branchIndex
      ? { ...branch, conditions: branch.conditions.filter((_, c) => c !== conditionIndex) }
      : branch
  )));
}

function updateCondition(branchIndex: number, conditionIndex: number, patch: Partial<ConditionRow>) {
  emitBranches(visibleBranches.value.map((branch, i) => (
    i === branchIndex
      ? {
          ...branch,
          conditions: branch.conditions.map((condition, c) => (c === conditionIndex ? { ...condition, ...patch } : condition)),
        }
      : branch
  )));
}
</script>
