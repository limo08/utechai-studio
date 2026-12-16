<template>
  <div class="np-stack">
    <FormSection :title="t('dagWorkflows.npModel')" :tooltip="t('dagWorkflows.npModelTip')">
      <div class="np-model-row">
        <ModelSelect v-model="cfg.modelInstanceId" />
        <button class="np-icon-btn" type="button" :title="t('dagWorkflows.npSettings')">
          <svg viewBox="0 0 16 16" width="15" height="15" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.3"><circle cx="8" cy="8" r="2.2" /><path d="M8 1.8v1.7M8 12.5v1.7M1.8 8h1.7M12.5 8h1.7M3.6 3.6l1.2 1.2M11.2 11.2l1.2 1.2M12.4 3.6l-1.2 1.2M4.8 11.2l-1.2 1.2" /></svg>
        </button>
      </div>
    </FormSection>

    <FormSection :title="t('dagWorkflows.npInput')" :tooltip="t('dagWorkflows.npQuestionInputTip')">
      <template #action>
        <button class="np-add-btn" type="button" :title="t('dagWorkflows.npAddInput')" @click="addInput">
          <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 3.2v9.6M3.2 8h9.6" /></svg>
        </button>
      </template>
      <template v-if="cfg.inputParameters.length">
        <div class="np-columns">
          <span>{{ t('dagWorkflows.npVariableName') }}</span>
          <span>{{ t('dagWorkflows.npVariableValue') }}</span>
          <span />
        </div>
        <div v-for="(row, index) in cfg.inputParameters" :key="index" class="np-param-row">
          <n-input
            :value="row.name"
            size="small"
            :placeholder="t('dagWorkflows.npInputParamName')"
            @update:value="(value: string) => updateInput(index, { name: value })"
          />
          <VariableValueInput
            :model-value="row.value"
            :type-value="row.type || 'string'"
            @update:model-value="(value: string) => updateInput(index, { value })"
            @update:type-value="(value: string) => updateInput(index, { type: value })"
          />
          <button class="np-minus-btn" type="button" :disabled="cfg.inputParameters.length <= 1" @click="removeInput(index)">−</button>
        </div>
      </template>
      <EmptyState v-else :text="t('dagWorkflows.npParamsEmpty')" />
    </FormSection>

    <FormSection :title="t('dagWorkflows.npQuestionContent')" :tooltip="t('dagWorkflows.npQuestionContentTip')">
      <ValueExpressionInput
        v-model="cfg.question"
        multiline
        :min-rows="4"
        :max-rows="10"
        :show-variable-button="false"
        :placeholder="t('dagWorkflows.npQuestionContentPlaceholder')"
      />
      <div class="np-question-answer-type">{{ t('dagWorkflows.npQuestionAnswerType') }}</div>
      <div class="np-radio-cards">
        <button class="np-radio-card" :class="{ active: cfg.answerType !== 'option' }" type="button" @click="onAnswerTypeChange('text')">
          <span class="np-radio-circle" />{{ t('dagWorkflows.npQuestionAnswerText') }}
        </button>
        <button class="np-radio-card" :class="{ active: cfg.answerType === 'option' }" type="button" @click="onAnswerTypeChange('option')">
          <span class="np-radio-circle" />{{ t('dagWorkflows.npQuestionAnswerOption') }}
        </button>
      </div>
      <template v-if="cfg.answerType === 'option'">
        <div class="np-sub-label">{{ t('dagWorkflows.npQuestionOptions') }}</div>
        <div v-for="(option, index) in cfg.options" :key="index" class="np-intent-row">
          <span class="np-drag-dots" aria-hidden="true"><i /><i /><i /><i /><i /><i /></span>
          <n-input
            :value="option"
            size="small"
            :placeholder="t('dagWorkflows.npQuestionOptionPlaceholder')"
            @update:value="(value: string) => updateOption(index, value)"
          />
          <button class="np-minus-btn" type="button" :disabled="cfg.options.length <= 1" @click="removeOption(index)">−</button>
        </div>
        <div class="np-intent-other">{{ t('dagWorkflows.npQuestionOther') }}</div>
        <button class="np-add-group-btn" type="button" @click="addOption">+ {{ t('dagWorkflows.npQuestionAddOption') }}</button>
      </template>
    </FormSection>

    <FormSection :title="t('dagWorkflows.npOutput')" :tooltip="t('dagWorkflows.npQuestionOutputTip')">
      <template #action>
        <div class="np-extract-toggle">
          <n-checkbox v-model:checked="cfg.extractFields" size="small">{{ t('dagWorkflows.npExtractFields') }}</n-checkbox>
          <InfoTip :text="t('dagWorkflows.npExtractFieldsTip')" />
        </div>
      </template>
      <div class="np-question-output-cols">
        <span>{{ t('dagWorkflows.npVariableName') }}</span>
        <span>{{ t('dagWorkflows.npVariableType') }}</span>
        <span class="center">{{ t('dagWorkflows.npRequired') }}</span>
        <span />
        <span />
      </div>
      <template v-for="(row, index) in cfg.outputs" :key="index">
        <div class="np-schema-item" :class="{ expanded: isExpanded(`row-${index}`) }">
          <div class="np-question-output-row">
            <n-input
              :value="row.name"
              size="small"
              :placeholder="t('dagWorkflows.npVariableName')"
              @update:value="(value: string) => updateOutput(index, { name: value })"
            />
            <TypeSelect
              :value="row.type || 'string'"
              :options="INPUT_TYPE_OPTIONS"
            :compact="false"
            :allow-file="false"
              @update:value="(value: string) => updateOutputType(index, value)"
            />
            <span class="np-start-check"><n-checkbox size="small" :checked="!!row.required" @update:checked="(value: boolean) => updateOutput(index, { required: value })" /></span>
            <ExpandToggle
              :expanded="isExpanded(`row-${index}`)"
              @toggle="toggleExpanded(`row-${index}`)"
            />
            <button class="np-minus-btn" type="button" :disabled="cfg.outputs.length <= 1" @click="removeOutput(index)">−</button>
          </div>
          <div v-if="isExpanded(`row-${index}`)" class="np-schema-desc">
            <div class="np-schema-desc-label">{{ t('dagWorkflows.npDescription') }}</div>
            <n-input
              :value="row.description || ''"
              size="small"
              :placeholder="t('dagWorkflows.npOutputDescPlaceholder')"
              @update:value="(value: string) => updateOutput(index, { description: value })"
            />
          </div>
        </div>
        <div v-if="isObjectOutputType(row.type)" class="np-question-children">
          <div
            v-for="(child, childIndex) in (row.children || [])"
            :key="childIndex"
            class="np-schema-item"
            :class="{ expanded: isExpanded(`child-${index}-${childIndex}`) }"
          >
            <div class="np-question-output-row child">
              <n-input
                :value="child.name"
                size="small"
                :placeholder="t('dagWorkflows.npVariableName')"
                @update:value="(value: string) => updateChild(index, childIndex, { name: value })"
              />
              <TypeSelect
                :value="child.type || 'string'"
                :options="INPUT_TYPE_OPTIONS"
            :compact="false"
            :allow-file="false"
                @update:value="(value: string) => updateChild(index, childIndex, { type: value })"
              />
              <span class="np-start-check"><n-checkbox size="small" :checked="!!child.required" @update:checked="(value: boolean) => updateChild(index, childIndex, { required: value })" /></span>
              <ExpandToggle
                :expanded="isExpanded(`child-${index}-${childIndex}`)"
                @toggle="toggleExpanded(`child-${index}-${childIndex}`)"
              />
              <button class="np-minus-btn" type="button" @click="removeChild(index, childIndex)">−</button>
            </div>
            <div v-if="isExpanded(`child-${index}-${childIndex}`)" class="np-schema-desc">
              <div class="np-schema-desc-label">{{ t('dagWorkflows.npDescription') }}</div>
              <n-input
                :value="child.description || ''"
                size="small"
                :placeholder="t('dagWorkflows.npOutputDescPlaceholder')"
                @update:value="(value: string) => updateChild(index, childIndex, { description: value })"
              />
            </div>
          </div>
          <button class="np-question-add-child" type="button" @click="addChild(index)">
            + {{ t('dagWorkflows.npAddSubItem') }}
          </button>
        </div>
      </template>
    </FormSection>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue';
import { t } from '@/composables/i18n';
import type { DagPanelProps } from './types';
import EmptyState from './EmptyState.vue';
import FormSection from './FormSection.vue';
import InfoTip from './InfoTip.vue';
import ModelSelect from './ModelSelect.vue';
import TypeSelect from './TypeSelect.vue';
import ValueExpressionInput from './ValueExpressionInput.vue';
import VariableValueInput from './VariableValueInput.vue';
import { INPUT_TYPE_OPTIONS, isObjectOutputType } from './constants';
import { ensureString } from './helpers';
import ExpandToggle from './ExpandToggle.vue';

const props = defineProps<DagPanelProps>();
const cfg = props.node.config;
const expandedRows = ref<Record<string, boolean>>({});
function isExpanded(key: string): boolean {
  return Boolean(expandedRows.value[key]);
}
function toggleExpanded(key: string) {
  expandedRows.value = { ...expandedRows.value, [key]: !expandedRows.value[key] };
}

ensureString(cfg, 'modelInstanceId', '');
ensureString(cfg, 'question', '');
if (!Array.isArray(cfg.inputParameters)) cfg.inputParameters = [];
ensureString(cfg, 'answerType', 'text');
if (!['text', 'option'].includes(cfg.answerType)) cfg.answerType = 'text';
ensureString(cfg, 'optionType', 'static');
if (!Array.isArray(cfg.options) || !cfg.options.length) cfg.options = [''];
if (typeof cfg.extractFields !== 'boolean') cfg.extractFields = false;
if (!Array.isArray(cfg.outputs) || !cfg.outputs.length) {
  cfg.outputs = [
    {
      name: 'USER_RESPONSE',
      type: 'string',
      required: true,
      children: [],
    },
    {
      name: 'QUESTION_DATA',
      type: 'array',
      required: true,
      children: [
        { name: 'content_type', type: 'string', required: false },
        { name: 'content', type: 'string', required: false },
      ],
    },
  ];
}

function updateInput(index: number, patch: Record<string, any>) {
  cfg.inputParameters[index] = { ...cfg.inputParameters[index], ...patch };
}
function addInput() {
  cfg.inputParameters.push({ name: `input_${cfg.inputParameters.length + 1}`, value: '', type: 'string' });
}
function removeInput(index: number) {
  if (cfg.inputParameters.length <= 1) return;
  cfg.inputParameters.splice(index, 1);
}
function onAnswerTypeChange(value: string) {
  cfg.answerType = value === 'option' ? 'option' : 'text';
}
function updateOption(index: number, value: string) {
  cfg.options[index] = value;
}
function addOption() {
  cfg.options.push('');
}
function removeOption(index: number) {
  if (cfg.options.length <= 1) return;
  cfg.options.splice(index, 1);
}
function updateOutput(index: number, patch: Record<string, any>) {
  cfg.outputs[index] = { ...cfg.outputs[index], ...patch };
}
function updateOutputType(index: number, type: string) {
  const row = cfg.outputs[index] || {};
  const patch: Record<string, any> = { type };
  if (isObjectOutputType(type) && !Array.isArray(row.children)) patch.children = [];
  updateOutput(index, patch);
}
function addChild(index: number) {
  const row = cfg.outputs[index];
  if (!row) return;
  if (!Array.isArray(row.children)) row.children = [];
  row.children.push({ name: '', type: 'string', required: false, description: '' });
}
function removeOutput(index: number) {
  if (cfg.outputs.length <= 1) return;
  cfg.outputs.splice(index, 1);
}
function updateChild(index: number, childIndex: number, patch: Record<string, any>) {
  const row = cfg.outputs[index];
  if (!Array.isArray(row.children)) row.children = [];
  row.children[childIndex] = { ...row.children[childIndex], ...patch };
}
function removeChild(index: number, childIndex: number) {
  const row = cfg.outputs[index];
  if (!Array.isArray(row.children)) return;
  row.children.splice(childIndex, 1);
}
</script>

<style scoped>
.np-model-row {
  display: flex;
  align-items: center;
  gap: 8px;
}
.np-model-row > :first-child {
  flex: 1;
  min-width: 0;
}
.np-question-answer-type {
  margin: 12px 0 0;
  color: rgba(6, 7, 9, 0.82);
  font-size: 13px;
}
.np-extract-toggle {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: rgba(6, 7, 9, 0.82);
  font-size: 13px;
  font-weight: 500;
}
.np-question-output-cols,
.np-question-output-row {
  display: grid;
  grid-template-columns: minmax(0, 1.1fr) 31% 26px 24px 20px;
  gap: 5px;
  align-items: center;
}
.np-question-output-cols {
  margin-bottom: 8px;
  color: #86909c;
  font-size: 12px;
}
.np-question-output-cols .center,
.np-start-check {
  display: flex;
  justify-content: center;
}
.np-question-output-row {
  margin-bottom: 0;
}
.np-question-children {
  margin: -2px 0 8px 8px;
  padding-left: 14px;
  border-left: 1px solid #e5e6eb;
}
.np-question-children .np-schema-item.expanded {
  margin-left: -6px;
  margin-right: -6px;
}

.np-question-add-child {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  height: 28px;
  margin-top: 6px;
  border: 1px dashed #d9dde6;
  border-radius: 6px;
  background: transparent;
  color: #4e40e5;
  font-size: 11px;
  cursor: pointer;
}
.np-question-add-child:hover {
  border-color: #b9bdf5;
  background: rgba(78, 64, 229, 0.06);
}
</style>
