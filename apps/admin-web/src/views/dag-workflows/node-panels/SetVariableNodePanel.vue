<template>
  <div class="np-stack">
    <InputsParametersField
      v-model="cfg.assignments"
      :title="t('dagWorkflows.npSetVariable')"
      :tooltip="t('dagWorkflows.npSetVariableTip')"
      :name-label="t('dagWorkflows.npSetVariableLeft')"
      :value-label="t('dagWorkflows.npSetVariableRight')"
      add-name-prefix="var_"
    />
  </div>
</template>

<script setup lang="ts">
import { t } from '@/composables/i18n';
import type { DagPanelProps } from './types';
import InputsParametersField from './InputsParametersField.vue';
import { ensureArray } from './helpers';

const props = defineProps<DagPanelProps>();
const cfg = props.node.config;
ensureArray(cfg, 'assignments', [{ name: 'value', value: '', type: 'string' }]);
</script>
