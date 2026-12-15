<template>
  <div class="np-stack np-condition-panel">
    <div class="np-section">
      <ConditionBuilder v-model="cfg.branches" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { watch } from 'vue';
import type { DagPanelProps, ConditionBranch } from './types';
import ConditionBuilder from './ConditionBuilder.vue';

const props = defineProps<DagPanelProps>();
const cfg = props.node.config;

function legacyBranch(): ConditionBranch[] {
  return [{
    logic: 'AND',
    conditions: [{
      left: String(cfg.left || ''),
      operator: String(cfg.operator || 'equals'),
      right: String(cfg.right || ''),
    }],
  }, {
    logic: 'AND',
    conditions: [{ left: '', operator: 'equals', right: '' }],
  }];
}

if (!Array.isArray(cfg.branches) || !cfg.branches.length) {
  cfg.branches = legacyBranch();
}
cfg.branches = cfg.branches.map((branch: any) => ({
  logic: branch?.logic === 'OR' ? 'OR' : 'AND',
  conditions: Array.isArray(branch?.conditions) && branch.conditions.length
    ? branch.conditions.map((condition: any) => ({
        left: String(condition?.left || ''),
        operator: String(condition?.operator || 'equals'),
        right: String(condition?.right || ''),
        rightType: String(condition?.rightType || 'string'),
      }))
    : [{ left: '', operator: 'equals', right: '' }],
}));

function syncLegacy() {
  const first = Array.isArray(cfg.branches) ? cfg.branches[0] : null;
  const condition = first?.conditions?.[0];
  cfg.left = condition?.left || '';
  cfg.operator = condition?.operator || 'equals';
  cfg.right = condition?.right || '';
}

syncLegacy();
watch(() => cfg.branches, syncLegacy, { deep: true });
</script>
