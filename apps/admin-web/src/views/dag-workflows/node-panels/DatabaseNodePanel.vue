<template>
  <div class="np-stack">
    <FormSection :title="selectedKind === 'bucket' ? t('dagWorkflows.npDataBucket') : t('dagWorkflows.npDataTable')">
      <template #action>
        <button class="np-add-btn" type="button" :title="t('dagWorkflows.npAddDataTable')" @click="pickerOpen = true">
          <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 3.2v9.6M3.2 8h9.6" /></svg>
        </button>
      </template>
      <EmptyState v-if="!cfg.table" :text="t('dagWorkflows.npDataSourceTargetEmpty')" />
      <div v-else class="np-known-kb-row">
        <span v-if="cfg.dataSource?.provider" class="np-source-ico">
          <DataSourceIcon :provider="cfg.dataSource.provider" :size="20" />
        </span>
        <span v-else class="np-kb-ico">
          <svg viewBox="0 0 16 16"><ellipse cx="8" cy="4.5" rx="4.4" ry="1.7" /><path d="M3.6 4.5v7c0 .9 2 1.7 4.4 1.7s4.4-.8 4.4-1.7v-7" /></svg>
        </span>
        <span class="np-selected-target">
          <span>{{ cfg.table.name }}</span>
          <span v-if="cfg.dataSource?.name" class="np-selected-source">{{ cfg.dataSource.name }}</span>
        </span>
        <button class="np-minus-btn" type="button" @click="clearTable">−</button>
      </div>
    </FormSection>

    <template v-if="variant === 'dbQuery' || variant === 'dbUpdate' || variant === 'dbDelete'">
      <FormSection :title="t('dagWorkflows.npDbCondition')">
        <ConditionBuilder v-model="cfg.conditionRows" single />
      </FormSection>
      <FormSection v-if="variant === 'dbUpdate'" :title="t('dagWorkflows.npDbAssignments')">
        <div class="np-columns">
          <span>{{ t('dagWorkflows.npVariableName') }}</span>
          <span>{{ t('dagWorkflows.npVariableValue') }}</span>
          <span />
        </div>
        <div v-for="(row, index) in cfg.assignments" :key="index" class="np-param-row">
          <n-input v-model:value="row.name" size="small" :placeholder="t('dagWorkflows.npVariableName')" />
          <VariableValueInput v-model="row.value" />
          <button class="np-minus-btn" type="button" @click="cfg.assignments.splice(index, 1)">−</button>
        </div>
      </FormSection>
      <FormSection v-if="variant === 'dbQuery'" :title="t('dagWorkflows.npDbQuerySettings')">
        <div class="np-grid-2">
          <div class="np-field">
            <div class="np-field-label">{{ t('dagWorkflows.npDbOrderBy') }}</div>
            <n-input v-model:value="cfg.orderBy" size="small" :placeholder="t('dagWorkflows.npDbOrderByPlaceholder')" />
          </div>
          <div class="np-field">
            <div class="np-field-label">{{ t('dagWorkflows.npDbLimit') }}</div>
            <n-input-number v-model:value="cfg.limit" size="small" :min="1" :max="1000" class="np-full" />
          </div>
        </div>
      </FormSection>
    </template>

    <FormSection v-if="variant === 'dbSql'" :title="t('dagWorkflows.npSql')">
      <ValueExpressionInput v-model="cfg.sql" multiline :min-rows="4" :max-rows="10" :show-variable-button="false" placeholder="SELECT * FROM table_name" />
    </FormSection>

    <FormSection :title="t('dagWorkflows.npOutput')" :tooltip="t('dagWorkflows.npDbOutputTip')">
      <div class="np-db-output-cols">
        <span>{{ t('dagWorkflows.npVariableName') }}</span>
        <span>{{ t('dagWorkflows.npVariableType') }}</span>
        <span />
        <span />
        <span />
      </div>
      <div
        v-for="(row, index) in outputRows"
        :key="index"
        class="np-schema-item"
        :class="{ expanded: isExpanded(row.name || index) }"
      >
        <div class="np-db-output-row">
          <span class="np-plain-name">{{ row.name }}</span>
          <span class="np-db-type">{{ row.typeLabel }}</span>
          <ExpandToggle
            :expanded="isExpanded(row.name || index)"
            @toggle="toggleExpanded(row.name || index)"
          />
          <button v-if="row.hasBrace" class="np-icon-btn np-brace-btn" type="button"><span>{}_</span></button>
          <span v-else />
          <button v-if="row.removable" class="np-minus-btn" type="button" @click="removeOutput(index)">−</button>
        </div>
        <div v-if="isExpanded(row.name || index)" class="np-schema-desc">
          <div class="np-schema-desc-label">{{ t('dagWorkflows.npDescription') }}</div>
          <n-input
            :value="outputDescription(row.name)"
            size="small"
            :placeholder="t('dagWorkflows.npOutputDescPlaceholder')"
            @update:value="(value: string) => setOutputDescription(row.name, value)"
          />
        </div>
      </div>
    </FormSection>

    <ExceptionSettings v-model="cfg.settingOnError" :default-timeout="60" />

    <DatabasePickerModal v-model:show="pickerOpen" @select="onSelectResource" />
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { t } from '@/composables/i18n';
import type { DagPanelProps, DatabasePickerSelection } from './types';
import DataSourceIcon from '@/components/settings/DataSourceIcon.vue';
import ConditionBuilder from './ConditionBuilder.vue';
import DatabasePickerModal from './DatabasePickerModal.vue';
import EmptyState from './EmptyState.vue';
import ExceptionSettings from './ExceptionSettings.vue';
import FormSection from './FormSection.vue';
import VariableValueInput from './VariableValueInput.vue';
import ValueExpressionInput from './ValueExpressionInput.vue';
import { resolvePanelKey } from './nodeMeta';
import { ensureArray, ensureNumber, ensureSettingOnError, ensureString } from './helpers';
import ExpandToggle from './ExpandToggle.vue';

const props = defineProps<DagPanelProps>();
const cfg = props.node.config;
const variant = computed(() => resolvePanelKey(props.node));
const pickerOpen = ref(false);
const expandedOutputs = ref<Record<string, boolean>>({});
if (!cfg.outputDescriptions || typeof cfg.outputDescriptions !== 'object') cfg.outputDescriptions = {};

function isExpanded(key: string | number): boolean {
  return Boolean(expandedOutputs.value[String(key)]);
}
function toggleExpanded(key: string | number) {
  const name = String(key);
  expandedOutputs.value = { ...expandedOutputs.value, [name]: !expandedOutputs.value[name] };
}
function outputDescription(name: string): string {
  return String(cfg.outputDescriptions?.[name] || '');
}
function setOutputDescription(name: string, value: string) {
  cfg.outputDescriptions = { ...(cfg.outputDescriptions || {}), [name]: value };
}

ensureString(cfg, 'operation', 'insert');
if (variant.value === 'dbInsert') cfg.operation = 'insert';
if (variant.value === 'dbUpdate') cfg.operation = 'update';
if (variant.value === 'dbDelete') cfg.operation = 'delete';
if (variant.value === 'dbQuery') cfg.operation = 'query';
if (variant.value === 'dbSql') cfg.operation = 'sql';
if (!cfg.table || typeof cfg.table !== 'object') cfg.table = null;
if (!cfg.dataSource || typeof cfg.dataSource !== 'object') cfg.dataSource = null;
ensureArray(cfg, 'conditionRows', [{ logic: 'AND', conditions: [{ left: '', operator: 'equals', right: '' }] }]);
if (!Array.isArray(cfg.assignments) || !cfg.assignments.length) cfg.assignments = [{ name: '', value: '' }];
ensureString(cfg, 'orderBy', '');
ensureNumber(cfg, 'limit', 10);
ensureString(cfg, 'sql', '');
ensureSettingOnError(cfg);

const outputRows = computed(() => {
  if (variant.value === 'dbInsert') {
    return [
      { name: 'outputList', typeLabel: 'Array<Object>', hasBrace: true, removable: true },
      { name: 'rowNum', typeLabel: 'Integer', hasBrace: false, removable: true },
    ];
  }
  if (variant.value === 'dbQuery') {
    return [
      { name: 'outputList', typeLabel: 'Array<Object>', hasBrace: true, removable: true },
      { name: 'rowNum', typeLabel: 'Integer', hasBrace: false, removable: true },
    ];
  }
  if (variant.value === 'dbDelete' || variant.value === 'dbUpdate') {
    return [
      { name: 'rowNum', typeLabel: 'Integer', hasBrace: false, removable: true },
    ];
  }
  return [
    { name: 'result', typeLabel: 'Array<Object>', hasBrace: true, removable: true },
  ];
});

const selectedKind = computed(() => (cfg.table?.kind === 'bucket' ? 'bucket' : 'table'));

function onSelectResource(resource: DatabasePickerSelection) {
  cfg.table = {
    id: resource.id,
    name: resource.name,
    description: resource.description,
    kind: resource.kind || 'table',
  };
  cfg.collection = resource.id;
  cfg.dataSource = {
    id: resource.dataSourceId,
    name: resource.dataSourceName,
    provider: resource.provider,
  };
}

function clearTable() {
  cfg.table = null;
  cfg.collection = '';
  cfg.dataSource = null;
}

function removeOutput(index: number) {
  // output definitions are fixed for database nodes in Coze; keep visual minus non-destructive
  void index;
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
  color: rgba(6, 7, 9, 0.82);
  font-size: 12px;
}
.np-kb-ico,
.np-source-ico {
  display: inline-grid;
  place-items: center;
  flex: 0 0 auto;
  width: 20px;
  height: 20px;
  border-radius: 4px;
  background: #fe9f50;
  color: #fff;
  overflow: hidden;
}
.np-source-ico {
  background: transparent;
}
.np-selected-target {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 1px;
}
.np-selected-target > span:first-child {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.np-selected-source {
  color: #86909c;
  font-size: 11px;
  line-height: 15px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.np-kb-ico svg {
  width: 13px;
  height: 13px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.4;
  stroke-linecap: round;
  stroke-linejoin: round;
}
.np-db-output-cols,
.np-db-output-row {
  display: grid;
  grid-template-columns: minmax(0, 1.1fr) 31% 24px 26px 20px;
  gap: 6px;
  align-items: center;
}
.np-db-output-cols {
  margin-bottom: 8px;
  color: #86909c;
  font-size: 12px;
}
.np-db-output-row {
  min-height: 26px;
  margin-bottom: 0;
}
.np-plain-name {
  color: rgba(6, 7, 9, 0.82);
  font-size: 12px;
}
.np-db-type {
  display: inline-flex;
  align-items: center;
  width: fit-content;
  max-width: 100%;
  height: 20px;
  padding: 0 6px;
  border-radius: 4px;
  background: #f2f3f5;
  color: #4e5969;
  font-size: 11px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.np-brace-btn {
  font-size: 11px;
  color: #4e5969;
}
</style>
