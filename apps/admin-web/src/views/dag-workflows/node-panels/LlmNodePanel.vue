<template>
  <div class="np-stack">
    <div class="np-section">
      <div class="np-segmented">
        <button type="button" :class="{ active: cfg.batchMode !== 'batch' }" @click="cfg.batchMode = 'single'">{{ t('dagWorkflows.npSingle') }}</button>
        <button type="button" :class="{ active: cfg.batchMode === 'batch' }" @click="cfg.batchMode = 'batch'">{{ t('dagWorkflows.npBatchMode') }}</button>
      </div>
    </div>

    <FormSection :title="t('dagWorkflows.npModel')" :tooltip="t('dagWorkflows.npModelTip')">
      <div class="np-model-row">
        <ModelSelect v-model="cfg.modelInstanceId" />
        <button class="np-icon-btn" type="button" :title="t('dagWorkflows.npSettings')">
          <svg viewBox="0 0 16 16" width="15" height="15" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.3"><circle cx="8" cy="8" r="2.2" /><path d="M8 1.8v1.7M8 12.5v1.7M1.8 8h1.7M12.5 8h1.7M3.6 3.6l1.2 1.2M11.2 11.2l1.2 1.2M12.4 3.6l-1.2 1.2M4.8 11.2l-1.2 1.2" /></svg>
        </button>
      </div>
    </FormSection>

    <InputsParametersField
      v-if="cfg.batchMode === 'batch'"
      v-model="cfg.batch.inputLists"
      :title="t('dagWorkflows.npBatchMode')"
      :tooltip="t('dagWorkflows.npBatchInputsTip')"
      add-name-prefix="item"
      :min-items="0"
    >
      <template #actions>
        <BatchSettingsPopover v-model="batchSettings">
          <button class="np-action-icon-btn" type="button" :title="t('dagWorkflows.npBatchSettingsTitle')">
            <svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="2.2" /><path d="M8 1.8v1.7M8 12.5v1.7M1.8 8h1.7M12.5 8h1.7M3.6 3.6l1.2 1.2M11.2 11.2l1.2 1.2M12.4 3.6l-1.2 1.2M4.8 11.2l-1.2 1.2" /></svg>
          </button>
        </BatchSettingsPopover>
      </template>
    </InputsParametersField>

    <FormSection :title="t('dagWorkflows.npSkills')">
      <template #action>
        <button class="np-add-btn" type="button" :title="t('dagWorkflows.npAdd')" @click="skillPickerOpen = true">
          <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 3.2v9.6M3.2 8h9.6" /></svg>
        </button>
      </template>
      <EmptyState v-if="!cfg.skills.length" :text="t('dagWorkflows.npSkillsEmpty')" />
      <div v-else class="np-skill-list">
        <div v-for="(skill, index) in cfg.skills" :key="skill.id || index" class="np-skill-card">
          <span class="np-skill-ico" :class="skillTone(skill)">
            <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
              <path :d="skillIconPath(skill)" />
            </svg>
          </span>
          <div class="np-skill-copy">
            <div class="np-skill-title">{{ skill.title }}</div>
            <div class="np-skill-desc">{{ skill.desc }}</div>
          </div>
          <button class="np-skill-remove" type="button" :title="t('dagWorkflows.npDelete')" @click="removeSkill(index)">−</button>
        </div>
      </div>
    </FormSection>

    <InputsParametersField
      v-model="cfg.inputParameters"
      :title="t('dagWorkflows.npInput')"
      :tooltip="t('dagWorkflows.npLlmInputTip')"
      :add-title="t('dagWorkflows.npAddInput')"
    />

    <FormSection :title="t('dagWorkflows.npVisionInput')" :tooltip="t('dagWorkflows.npVisionInputTip')">
      <template #action>
        <button class="np-add-btn" type="button" :title="t('dagWorkflows.npAdd')" @click="addVisionInput">
          <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 3.2v9.6M3.2 8h9.6" /></svg>
        </button>
      </template>
      <div class="np-columns">
        <span>{{ t('dagWorkflows.npVariableName') }}</span>
        <span>{{ t('dagWorkflows.npVariableValue') }}</span>
        <span />
      </div>
      <div v-for="(row, index) in cfg.visionInputs" :key="index" class="np-param-row">
        <n-input v-model:value="row.name" size="small" :placeholder="t('dagWorkflows.npInputParamName')" />
        <VariableValueInput v-model="row.value" :type-value="row.type || 'string'" @update:type-value="(value: string) => (row.type = value)" />
        <button class="np-minus-btn" type="button" @click="cfg.visionInputs.splice(index, 1)">−</button>
      </div>
    </FormSection>

    <FormSection :title="t('dagWorkflows.npSystemPrompt')" :tooltip="t('dagWorkflows.npSystemPromptTip')">
      <template #action>
        <div class="np-prompt-toolbar">
          <button type="button" :title="t('dagWorkflows.npPromptInsertVariable')">
            <svg viewBox="0 0 16 16"><circle cx="8" cy="8" r="5.4" /><path d="M5.7 8h4.6M8 5.7v4.6" /></svg>
          </button>
          <button type="button" :title="t('dagWorkflows.npPromptSuggestions')">
            <svg viewBox="0 0 16 16"><path d="M4.5 9.2c0 2 1.4 3.3 3.5 3.3s3.5-1.3 3.5-3.3V7.8a4 4 0 0 0-7 0v1.4z" /><path d="M6.5 12.5h3M8 2v1.6M3.2 4.4l1.1 1.1M12.8 4.4l-1.1 1.1" /></svg>
          </button>
          <button type="button" :title="t('dagWorkflows.npPromptImprove')">
            <svg viewBox="0 0 16 16"><path d="M8 2.2a3.2 3.2 0 0 0-2 5.7c.3.3.4.7.4 1.1v.6h3.2V9c0-.4.1-.8.4-1.1a3.2 3.2 0 0 0-2-5.7zM6.6 12.2h2.8" /></svg>
          </button>
          <button
            type="button"
            class="np-prompt-expand"
            :class="{ active: promptExpanded }"
            :title="promptExpanded ? t('dagWorkflows.npCollapse') : t('dagWorkflows.npExpand')"
            @click="promptExpanded = !promptExpanded"
          >
            <svg v-if="promptExpanded" viewBox="0 0 16 16"><path d="M2.7 9.3h4v4M13.3 6.7h-4v-4M2 14l4.7-4.7M14 2 9.3 6.7" /></svg>
            <svg v-else viewBox="0 0 16 16"><path d="M9.5 3H13v3.5M6.5 13H3V9.5M13 3 8.8 7.2M3 13l4.2-4.2" /></svg>
          </button>
          <button
            type="button"
            class="np-prompt-ai"
            :class="{ loading: optimizingPrompt }"
            :disabled="optimizingPrompt"
            :title="t('dagWorkflows.npOptimizePrompt')"
            @click="optimizeSystemPrompt"
          >
            <span v-if="optimizingPrompt" class="np-prompt-spinner" aria-hidden="true" />
            <svg v-else viewBox="0 0 16 16">
              <path d="M9.3 2.1 10.2 4.6 12.7 5.5 10.2 6.4 9.3 8.9 8.4 6.4 5.9 5.5 8.4 4.6 9.3 2.1z" />
              <path d="M4.2 9.6l.6 1.5 1.5.6-1.5.6-.6 1.5-.6-1.5-1.5-.6 1.5-.6.6-1.5zM12.6 10.9l.4 1 1 .4-1 .4-.4 1-.4-1-1-.4 1-.4.4-1z" />
            </svg>
          </button>
        </div>
      </template>
      <div class="np-system-prompt-box" :class="{ collapsed: !promptExpanded }">
        <textarea
          class="np-system-textarea"
          :value="cfg.systemPrompt"
          :rows="promptExpanded ? systemPromptRows : 4"
          :placeholder="t('dagWorkflows.npSystemPromptPlaceholder')"
          @input="cfg.systemPrompt = ($event.target as HTMLTextAreaElement).value"
        />
        <div v-if="!promptExpanded" class="np-prompt-fade" aria-hidden="true" />
      </div>
    </FormSection>

    <FormSection :title="t('dagWorkflows.npUserPrompt')" :tooltip="t('dagWorkflows.npUserPromptTip')">
      <textarea
        class="np-prompt-textarea"
        :value="cfg.prompt"
        :rows="userPromptRows"
        :placeholder="t('dagWorkflows.npUserPromptPlaceholder')"
        @input="cfg.prompt = ($event.target as HTMLTextAreaElement).value"
      />
    </FormSection>

    <FormSection :title="t('dagWorkflows.npOutput')" :tooltip="t('dagWorkflows.npLlmOutputTip')">
      <template #action>
        <n-dropdown trigger="click" placement="bottom-end" :options="formatDropdownOptions" @select="onResponseFormatChange">
          <button class="np-output-format-btn" type="button" :title="t('dagWorkflows.npResponseFormatTip')">
            <svg class="np-output-format-info" viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="6" /><path d="M8 7.2v4M8 4.9h.01" /></svg>
            <span class="np-output-format-label">{{ t('dagWorkflows.npOutputFormat') }}{{ formatLabel }}</span>
            <svg class="np-output-format-chevron" viewBox="0 0 12 12" aria-hidden="true"><path d="m2.5 4.5 3.5 3.5 3.5-3.5" /></svg>
          </button>
        </n-dropdown>
        <template v-if="isStructuredJson">
          <button class="np-action-icon-btn" type="button" :title="t('dagWorkflows.npImport')" @click="openOutputJsonIde">
            <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 2.6v7.2M5.2 7.2 8 10l2.8-2.8M3.2 12.8h9.6" /></svg>
          </button>
          <button class="np-add-btn" type="button" :title="t('dagWorkflows.npAddOutput')" @click="addOutput">
            <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 3.2v9.6M3.2 8h9.6" /></svg>
          </button>
        </template>
      </template>

      <div
        v-if="cfg.outputs.length"
        class="np-columns np-columns-schema"
        :class="{ 'np-columns-json-tree': isStructuredJson }"
      >
        <template v-if="isStructuredJson"><span /></template>
        <span>{{ t('dagWorkflows.npVariableName') }}</span>
        <span>{{ t('dagWorkflows.npVariableType') }}</span>
        <span />
        <span />
        <span v-if="isStructuredJson" />
      </div>

      <template v-if="isStructuredJson">
        <div
          v-for="(row, index) in cfg.outputs"
          :key="index"
          class="np-json-output-item"
        >
          <div class="np-schema-item" :class="{ expanded: isOutputExpanded(index) }">
            <div class="np-schema-main np-schema-main-tree">
              <button
                v-if="isObjectLike(row)"
                class="np-json-children-toggle"
                type="button"
                :title="isChildrenOpen(index) ? t('dagWorkflows.npCollapse') : t('dagWorkflows.npExpand')"
                @click.stop="toggleChildren(index)"
              >
                <svg :class="{ open: isChildrenOpen(index) }" viewBox="0 0 12 12" aria-hidden="true">
                  <path d="m3 4.5 3 3 3-3" />
                </svg>
              </button>
              <span v-else class="np-json-tree-spacer" />
              <n-input
                :value="row.name"
                size="small"
                :placeholder="t('dagWorkflows.npVariableName')"
                @update:value="(value: string) => updateOutput(index, { name: value })"
              />
              <TypeSelect
                :value="row.type || 'string'"
                :options="OUTPUT_TYPE_OPTIONS"
            :compact="false"
            :allow-file="false"
                @update:value="(value: string) => onOutputTypeChange(index, value)"
              />
              <ExpandToggle
                :expanded="isOutputExpanded(index)"
                @toggle="toggleOutputExpanded(index)"
              />
              <button
                v-if="isObjectLike(row)"
                class="np-add-child-btn"
                type="button"
                :title="t('dagWorkflows.npAddSubItem')"
                @click.stop="addChild(index)"
              >
                <svg viewBox="0 0 16 16" aria-hidden="true">
                  <circle cx="4.4" cy="4.4" r="2.2" />
                  <path d="M4.4 6.6v4.2h3.4M10.6 9.2v4.2M8.5 11.3h4.2" />
                </svg>
              </button>
              <span v-else class="np-add-child-spacer" />
              <button class="np-minus-btn" type="button" :disabled="cfg.outputs.length <= 1" @click="removeOutput(index)">−</button>
            </div>
            <div v-if="isOutputExpanded(index)" class="np-schema-desc">
              <div class="np-schema-desc-label">{{ t('dagWorkflows.npDescription') }}</div>
              <n-input
                :value="row.description || ''"
                size="small"
                :placeholder="t('dagWorkflows.npOutputDescPlaceholder')"
                @update:value="(value: string) => updateOutput(index, { description: value })"
              />
            </div>
          </div>

          <div
            v-if="isObjectLike(row) && isChildrenOpen(index) && (row.children || []).length"
            class="np-json-children"
          >
            <div
              v-for="(child, childIndex) in (row.children || [])"
              :key="childIndex"
              class="np-json-child-wrap"
              :class="{ expanded: isOutputExpanded(`child-${index}-${childIndex}`) }"
            >
              <div class="np-json-child-row">
                <span class="np-json-child-indent" />
                <n-input
                  :value="child.name"
                  size="small"
                  :placeholder="t('dagWorkflows.npInputParamName')"
                  @update:value="(value: string) => updateChild(index, childIndex, { name: value })"
                />
                <TypeSelect
                  :value="child.type || 'string'"
                  :options="OUTPUT_TYPE_OPTIONS"
            :compact="false"
            :allow-file="false"
                  @update:value="(value: string) => updateChild(index, childIndex, { type: value })"
                />
                <ExpandToggle
                  :expanded="isOutputExpanded(`child-${index}-${childIndex}`)"
                  @toggle="toggleOutputExpanded(`child-${index}-${childIndex}`)"
                />
                <span class="np-add-child-spacer" />
                <button class="np-minus-btn" type="button" @click="removeChild(index, childIndex)">−</button>
              </div>
              <div v-if="isOutputExpanded(`child-${index}-${childIndex}`)" class="np-schema-desc np-json-child-desc">
                <div class="np-schema-desc-label">{{ t('dagWorkflows.npDescription') }}</div>
                <n-input
                  :value="child.description || ''"
                  size="small"
                  :placeholder="t('dagWorkflows.npOutputDescPlaceholder')"
                  @update:value="(value: string) => updateChild(index, childIndex, { description: value })"
                />
              </div>
            </div>
          </div>
        </div>
      </template>
      <template v-else>
        <div class="np-schema-item" :class="{ expanded: isOutputExpanded(0) }">
          <div class="np-schema-main np-schema-main-fixed">
            <n-input
              :value="cfg.outputs[0]?.name || 'output'"
              size="small"
              :placeholder="t('dagWorkflows.npVariableName')"
              @update:value="(value: string) => updateOutput(0, { name: value })"
            />
            <span class="np-fixed-type-chip">String</span>
            <ExpandToggle :expanded="isOutputExpanded(0)" @toggle="toggleOutputExpanded(0)" />
            <button class="np-minus-btn" type="button" disabled>−</button>
          </div>
          <div v-if="isOutputExpanded(0)" class="np-schema-desc">
            <div class="np-schema-desc-label">{{ t('dagWorkflows.npDescription') }}</div>
            <n-input
              :value="cfg.outputs[0]?.description || ''"
              size="small"
              :placeholder="t('dagWorkflows.npOutputDescPlaceholder')"
              @update:value="(value: string) => updateOutput(0, { description: value })"
            />
          </div>
        </div>
      </template>

      <div v-if="showReasoningContent" class="np-reasoning-row">
        <span class="np-reasoning-name">reasoning_content</span>
        <InfoTip :text="t('dagWorkflows.npReasoningContentTip')" />
        <span class="np-fixed-type-chip">String</span>
      </div>

      <div class="np-support-row">
        <span>{{ t('dagWorkflows.npSupportContinuation') }}<InfoTip :text="t('dagWorkflows.npSupportContinuationTip')" /></span>
        <n-switch v-model:value="cfg.supportContinuation" size="small" />
      </div>
    </FormSection>

    <LlmSkillPickerModal v-model:show="skillPickerOpen" @select="onSelectSkill" />

    <CodeIdeOverlay
      v-if="outputIdeOpen"
      mode="json"
      :code="outputJsonDraft"
      :title="node.title || t('dagWorkflows.nodeLlm')"
      @update:code="(value: string) => (outputJsonDraft = value)"
      @apply="applyImportedOutputs"
      @close="outputIdeOpen = false"
    />

    <ExceptionSettings v-model="cfg.settingOnError" :show-first-response="true" :default-timeout="600" />
  </div>
</template>

<script setup lang="ts">
import { computed, h, ref } from 'vue';
import { useMessage } from 'naive-ui';
import { optimizeDagPrompt } from '@/api/dag-workflows';
import { t } from '@/composables/i18n';
import type { DagPanelProps } from './types';
import EmptyState from './EmptyState.vue';
import ExceptionSettings from './ExceptionSettings.vue';
import FormSection from './FormSection.vue';
import InfoTip from './InfoTip.vue';
import InputsParametersField from './InputsParametersField.vue';
import ModelSelect from './ModelSelect.vue';
import TypeSelect from './TypeSelect.vue';
import ValueExpressionInput from './ValueExpressionInput.vue';
import VariableValueInput from './VariableValueInput.vue';
import { OUTPUT_TYPE_OPTIONS } from './constants';
import ExpandToggle from './ExpandToggle.vue';
import LlmSkillPickerModal from './LlmSkillPickerModal.vue';
import BatchSettingsPopover from './BatchSettingsPopover.vue';
import CodeIdeOverlay from './CodeIdeOverlay.vue';
import { parseLooseJson } from './looseJson';
import {
  ensureArray,
  ensureInputParameters,
  ensureNumber,
  ensureObject,
  ensureOutputs,
  ensureSettingOnError,
  ensureString,
} from './helpers';

const props = defineProps<DagPanelProps>();
const cfg = props.node.config;

function childCategory(item: any): string {
  const title = String(item?.title || item?.name || '');
  if (/知识库/.test(title)) return 'knowledge';
  if (/流程|工作流/.test(title)) return 'flow';
  if (/MCP/i.test(title)) return 'mcp';
  if (/Skill/i.test(title)) return 'skill';
  return 'plugin';
}

ensureString(cfg, 'modelInstanceId', '');
ensureString(cfg, 'systemPrompt', '');
ensureString(cfg, 'prompt', '');
ensureString(cfg, 'outputKey', 'output');
ensureNumber(cfg, 'temperature', 0.7);
ensureNumber(cfg, 'maxTokens', 2000);
if (typeof cfg.parseJson !== 'boolean') cfg.parseJson = false;
ensureString(cfg, 'responseFormat', cfg.parseJson ? 'json' : 'text');
if (!['text', 'markdown', 'json'].includes(cfg.responseFormat)) {
  cfg.responseFormat = cfg.parseJson ? 'json' : 'text';
}
ensureString(cfg, 'batchMode', 'single');
if (!['single', 'batch'].includes(cfg.batchMode)) cfg.batchMode = 'single';
const batch = ensureObject<{ inputLists: any[]; maxRuns?: number; concurrency?: number }>(cfg, 'batch', { inputLists: [] });
ensureArray(batch, 'inputLists', []);
if (typeof batch.maxRuns !== 'number' || !Number.isFinite(batch.maxRuns)) batch.maxRuns = 100;
if (typeof batch.concurrency !== 'number' || !Number.isFinite(batch.concurrency)) batch.concurrency = 10;
const batchSettings = computed({
  get: () => ({
    maxRuns: Number(batch.maxRuns ?? 100),
    concurrency: Number(batch.concurrency ?? 10),
  }),
  set: (value: { maxRuns: number; concurrency: number }) => {
    batch.maxRuns = value.maxRuns;
    batch.concurrency = value.concurrency;
  },
});
if (!batch.inputLists.length && cfg.batchMode === 'batch') {
  batch.inputLists = [{ name: 'item1', value: '', type: 'string' }];
}
if (!Array.isArray(cfg.skills)) cfg.skills = [];
cfg.skills = cfg.skills.map((item: any, index: number) => (typeof item === 'string'
  ? { id: `skill_${index}`, category: 'plugin', title: item, desc: '', tags: [] }
  : {
      id: String(item?.id || `skill_${index}`),
      category: String(item?.category || (item?.badge === 'robot' ? 'plugin' : childCategory(item))),
      title: String(item?.title || item?.name || ''),
      desc: String(item?.desc || item?.description || ''),
      tags: Array.isArray(item?.tags) ? item.tags : [],
      badge: item?.badge || '',
    }));
ensureInputParameters(cfg, [{ name: 'book', value: '', type: 'string' }]);
if (!Array.isArray(cfg.visionInputs)) cfg.visionInputs = [];
ensureOutputs(cfg, [{ name: cfg.outputKey || 'output', type: cfg.parseJson ? 'object' : 'string' }]);
if (typeof cfg.supportContinuation !== 'boolean') cfg.supportContinuation = false;
ensureSettingOnError(cfg);

const skillPickerOpen = ref(false);
const isStructuredJson = computed(() => cfg.responseFormat === 'json');
const formatLabel = computed(() => {
  if (cfg.responseFormat === 'json') return t('dagWorkflows.npResponseFormatJson');
  if (cfg.responseFormat === 'markdown') return t('dagWorkflows.npResponseFormatMarkdown');
  return t('dagWorkflows.npResponseFormatText');
});
function formatOptionIcon(selected: boolean) {
  if (!selected) return h('span', { class: 'np-type-check' });
  return h('span', { class: 'np-type-check' }, [
    h('svg', { viewBox: '0 0 16 16', width: '14', height: '14' }, [
      h('path', {
        d: 'M3.2 8.3l3 3 6.6-6.8',
        fill: 'none',
        stroke: 'currentColor',
        'stroke-width': '1.8',
        'stroke-linecap': 'round',
        'stroke-linejoin': 'round',
      }),
    ]),
  ]);
}

const formatDropdownOptions = computed(() => {
  const current = String(cfg.responseFormat || 'text');
  return [
    { label: t('dagWorkflows.npResponseFormatText'), key: 'text', icon: () => formatOptionIcon(current === 'text') },
    { label: t('dagWorkflows.npResponseFormatMarkdown'), key: 'markdown', icon: () => formatOptionIcon(current === 'markdown') },
    { label: t('dagWorkflows.npResponseFormatJson'), key: 'json', icon: () => formatOptionIcon(current === 'json') },
  ];
});

const message = useMessage();
const promptExpanded = ref(true);
function approximatePromptRows(text: string, minRows: number): number {
  if (!text) return minRows;
  let rows = 0;
  for (const line of text.split('\n')) {
    let units = 0;
    for (const char of line) units += /[\u0000-\u00ff]/.test(char) ? 0.55 : 1;
    rows += Math.max(1, Math.ceil(units / 25));
  }
  return Math.max(minRows, rows);
}
const systemPromptRows = computed(() => approximatePromptRows(String(cfg.systemPrompt || ''), 8));
const userPromptRows = computed(() => approximatePromptRows(String(cfg.prompt || ''), 4));
const optimizingPrompt = ref(false);

async function optimizeSystemPrompt() {
  if (optimizingPrompt.value) return;
  const current = String(cfg.systemPrompt || '').trim();
  if (!current) {
    message.warning(t('dagWorkflows.npPromptEmptyWarning'));
    return;
  }
  optimizingPrompt.value = true;
  try {
    const result = await optimizeDagPrompt(current, String(cfg.modelInstanceId || ''));
    if (result?.prompt) {
      cfg.systemPrompt = result.prompt;
      promptExpanded.value = true;
      message.success(t('dagWorkflows.npPromptOptimized'));
    }
  } catch (error: any) {
    const detail = error?.response?.data?.detail;
    message.error(typeof detail === 'string' && detail ? detail : t('dagWorkflows.npPromptOptimizeFailed'));
  } finally {
    optimizingPrompt.value = false;
  }
}

const expandedOutputs = ref<Record<string, boolean>>({});
const collapsedChildren = ref<Record<number, boolean>>({});
const showReasoningContent = computed(() => !isStructuredJson.value || cfg.outputs.some((row: any) => isObjectLike(row)));

function isOutputExpanded(key: number | string): boolean {
  return Boolean(expandedOutputs.value[String(key)]);
}
function toggleOutputExpanded(key: number | string) {
  const name = String(key);
  expandedOutputs.value = { ...expandedOutputs.value, [name]: !expandedOutputs.value[name] };
}
function isObjectLikeValue(type: any): boolean {
  const value = String(type || '').toLowerCase();
  return value === 'object' || value === 'array' || value === 'array<object>';
}
function isObjectLike(row: any): boolean {
  return isObjectLikeValue(row?.type);
}
function isChildrenOpen(index: number): boolean {
  return !collapsedChildren.value[index];
}
function toggleChildren(index: number) {
  collapsedChildren.value = { ...collapsedChildren.value, [index]: !collapsedChildren.value[index] };
}
function onOutputTypeChange(index: number, type: string) {
  const row = cfg.outputs[index] || {};
  const patch: Record<string, any> = { type };
  if (isObjectLikeValue(type) && !Array.isArray(row.children)) patch.children = [];
  updateOutput(index, patch);
}
function addChild(index: number) {
  const row = cfg.outputs[index];
  if (!row) return;
  if (!Array.isArray(row.children)) row.children = [];
  row.children.push({ name: '', type: 'string', description: '' });
  collapsedChildren.value = { ...collapsedChildren.value, [index]: false };
}
function updateChild(index: number, childIndex: number, patch: Record<string, any>) {
  const row = cfg.outputs[index];
  if (!row || !Array.isArray(row.children)) return;
  row.children[childIndex] = { ...(row.children[childIndex] || {}), ...patch };
}
function removeChild(index: number, childIndex: number) {
  const row = cfg.outputs[index];
  if (!row || !Array.isArray(row.children)) return;
  row.children.splice(childIndex, 1);
}

function onSelectSkill(item: any) {
  if (!item) return;
  const exists = cfg.skills.some((skill: any) => skill.id === item.id || skill.title === item.title);
  if (exists) {
    message.info(t('dagWorkflows.npSkillAlreadyAdded'));
    return;
  }
  cfg.skills.push({
    id: item.id,
    category: item.category,
    title: item.title,
    desc: item.desc,
    tags: item.tags || [],
  });
}
function removeSkill(index: number) {
  cfg.skills.splice(index, 1);
}
const SKILL_ICON_PATHS: Record<string, string> = {
  skill: 'M12 3l1.9 4.7L18.8 9.6l-4.9 1.9L12 16.3l-1.9-4.8L5.2 9.6l4.9-1.9L12 3zM18.5 15l.8 2 2 .8-2 .8-.8 2-.8-2-2-.8 2-.8.8-2z',
  plugin: 'M12 3l8 4.5v9L12 21l-8-4.5v-9L12 3zm-8 4.5 8 4.5 8-4.5M12 12v9',
  mcp: 'M8 7h8a3 3 0 0 1 3 3v4a3 3 0 0 1-3 3H8a3 3 0 0 1-3-3v-4a3 3 0 0 1 3-3zM4 10H2v4h2M20 10h2v4h-2M8 10v4M12 10v4M16 10v4',
  flow: 'M5 4h5v5H5zM14 15h5v5h-5zM10 6.5h2a2 2 0 0 1 2 2V15',
  knowledge: 'M6 4h9a2 2 0 0 1 2 2v14H8a2 2 0 0 1-2-2V4zM9 8h5M9 12h5M17 8h1a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-1',
};
const ROBOT_ICON = 'M12 5a7 7 0 0 0-7 7c0 2.4 1.2 4.2 3.2 5.2V19h7.6v-1.8c2-1 3.2-2.8 3.2-5.2a7 7 0 0 0-7-7zM9.5 11h.01M14.5 11h.01M9.5 14.5c1.5 1 3.5 1 5 0M12 3.5V5';
function skillTone(skill: any): string {
  if (skill?.badge === 'robot' || /头条|browse/i.test(String(skill?.title || ''))) return 'robot';
  if (/必应|bing/i.test(String(skill?.title || ''))) return 'bing';
  const category = String(skill?.category || childCategory(skill));
  return ['skill', 'plugin', 'mcp', 'flow', 'knowledge'].includes(category) ? category : 'plugin';
}
function skillIconPath(skill: any): string {
  const tone = skillTone(skill);
  if (tone === 'robot') return ROBOT_ICON;
  if (tone === 'bing') return 'M7 5.5v13l6-4.2 5 3.7V9.5L7 5.5z';
  return SKILL_ICON_PATHS[tone] || SKILL_ICON_PATHS.plugin;
}
function addVisionInput() {
  cfg.visionInputs.push({ name: `image_${cfg.visionInputs.length + 1}`, value: '', type: 'string' });
}
function updateOutput(index: number, patch: Record<string, any>) {
  cfg.outputs[index] = { ...(cfg.outputs[index] || {}), ...patch };
  if (index === 0 && patch.name) cfg.outputKey = patch.name;
}
function addOutput() {
  cfg.outputs.push({ name: `output_${cfg.outputs.length + 1}`, type: 'string', description: '' });
}
const outputIdeOpen = ref(false);
const outputJsonDraft = ref('');

function isPlainObject(value: any): boolean {
  return Boolean(value) && typeof value === 'object' && !Array.isArray(value);
}

function defaultJsonValueForType(rawType: any, children: any[] = []): any {
  const type = String(rawType || 'string').toLowerCase();
  if (type.startsWith('array')) {
    const element = type.includes('<') ? type.slice(type.indexOf('<') + 1, type.lastIndexOf('>')).trim() : 'object';
    if (element === 'object') {
      const example = buildObjectExample(children);
      return Object.keys(example).length ? [example] : [{}];
    }
    return [defaultJsonValueForType(element, [])];
  }
  if (type === 'object') return buildObjectExample(children);
  if (type === 'integer' || type === 'number') return 0;
  if (type === 'boolean') return false;
  return '';
}

function buildObjectExample(children: any[] = []): Record<string, any> {
  const output: Record<string, any> = {};
  for (const child of children || []) {
    const name = String(child?.name || '').trim();
    if (!name) continue;
    output[name] = defaultJsonValueForType(child?.type, Array.isArray(child?.children) ? child.children : []);
  }
  return output;
}

function outputsToJsonExample(rows: any[]): string {
  const example: Record<string, any> = {};
  for (const row of rows || []) {
    const name = String(row?.name || '').trim();
    if (!name) continue;
    example[name] = defaultJsonValueForType(row?.type, Array.isArray(row?.children) ? row.children : []);
  }
  if (!Object.keys(example).length) example[String(cfg.outputKey || 'output')] = '';
  return JSON.stringify(example, null, 2);
}

function inferPrimitiveType(value: any): string {
  if (typeof value === 'boolean') return 'boolean';
  if (typeof value === 'number') return Number.isInteger(value) ? 'integer' : 'number';
  return 'string';
}

function inferObjectChildren(objects: any[]): any[] {
  const keys: string[] = [];
  const seen = new Set<string>();
  for (const obj of objects.slice(0, 30)) {
    if (!isPlainObject(obj)) continue;
    for (const key of Object.keys(obj)) {
      if (!seen.has(key)) {
        seen.add(key);
        keys.push(key);
      }
    }
  }
  return keys.map((name) => {
    const samples = objects.map((obj) => (isPlainObject(obj) ? obj[name] : undefined)).filter((item) => item !== undefined && item !== null);
    const inferred = inferJsonType(samples[0]);
    return { name, type: inferred.type, children: inferred.children || [], description: '' };
  });
}

function inferJsonType(value: any): { type: string; children?: any[] } {
  if (Array.isArray(value)) {
    if (!value.length) return { type: 'array<string>', children: [] };
    const sample = value.find((item) => item !== null && item !== undefined) ?? value[0];
    if (isPlainObject(sample)) {
      return { type: 'array<object>', children: inferObjectChildren(value.filter(isPlainObject)) };
    }
    if (Array.isArray(sample)) return { type: 'array<string>', children: [] };
    return { type: `array<${inferPrimitiveType(sample)}>`, children: [] };
  }
  if (isPlainObject(value)) {
    return { type: 'object', children: inferObjectChildren([value]) };
  }
  return { type: inferPrimitiveType(value), children: [] };
}

function mergePreservedSchemas(inferredRows: any[], existingRows: any[]): any[] {
  const existingByName = new Map<string, any>();
  for (const row of existingRows || []) {
    const name = String(row?.name || '').trim();
    if (name) existingByName.set(name, row);
  }
  return inferredRows.map((row) => {
    const existing = existingByName.get(row.name);
    if (!existing) {
      return row;
    }
    const merged: any = { ...row };
    if (existing.description) merged.description = existing.description;
    if (merged.type === 'string' && existing.type === 'time') merged.type = 'time';
    if (Array.isArray(merged.children) && merged.children.length) {
      merged.children = mergePreservedSchemas(merged.children, existing.children || []);
    }
    return merged;
  });
}

function openOutputJsonIde() {
  outputJsonDraft.value = outputsToJsonExample(cfg.outputs || []);
  outputIdeOpen.value = true;
}

function applyImportedOutputs(text: string) {
  let parsed: any;
  try {
    parsed = parseLooseJson(String(text || '').trim());
  } catch {
    message.error(t('dagWorkflows.jsonInvalid'));
    return;
  }
  let rows: any[] = [];
  if (Array.isArray(parsed)) {
    const first = (cfg.outputs && cfg.outputs[0]) || { name: cfg.outputKey || 'output' };
    const inferred = inferJsonType(parsed);
    rows = [{
      name: String(first.name || cfg.outputKey || 'output'),
      type: inferred.type,
      children: inferred.children || [],
      description: String(first.description || ''),
    }];
  } else if (isPlainObject(parsed)) {
    const entries = Object.entries(parsed);
    if (!entries.length) {
      message.error(t('dagWorkflows.jsonInvalid'));
      return;
    }
    rows = entries.map(([name, value]) => {
      const inferred = inferJsonType(value);
      return { name, type: inferred.type, children: inferred.children || [], description: '' };
    });
  } else {
    message.error(t('dagWorkflows.jsonInvalid'));
    return;
  }
  rows = mergePreservedSchemas(rows, cfg.outputs || []);
  cfg.outputs = rows;
  cfg.outputKey = String(rows[0]?.name || 'output');
  cfg.responseFormat = 'json';
  cfg.parseJson = true;
  outputIdeOpen.value = false;
  message.success(t('dagWorkflows.npImportSuccess'));
}
function removeOutput(index: number) {
  if (cfg.outputs.length <= 1) return;
  cfg.outputs.splice(index, 1);
}
function onResponseFormatChange(value: string) {
  cfg.responseFormat = value === 'markdown' || value === 'json' ? value : 'text';
  cfg.parseJson = cfg.responseFormat === 'json';
  if (!Array.isArray(cfg.outputs) || !cfg.outputs.length) {
    cfg.outputs = [{ name: cfg.outputKey || 'output', type: 'string', description: '' }];
  }
  if (cfg.responseFormat === 'json' && cfg.outputs[0] && !cfg.outputs[0].type) {
    cfg.outputs[0].type = 'string';
  }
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
.np-prompt-toolbar {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}
.np-prompt-toolbar button {
  display: inline-grid;
  place-items: center;
  width: 22px;
  height: 22px;
  padding: 0;
  border: none;
  border-radius: 4px;
  background: transparent;
  color: #4e5969;
  cursor: pointer;
}
.np-prompt-toolbar button:hover {
  background: rgba(6, 7, 9, 0.06);
}
.np-prompt-toolbar button.np-prompt-ai {
  color: #4e40e5;
}
.np-prompt-toolbar button.np-prompt-expand.active {
  background: #e0e3fd;
  color: #4e40e5;
}
.np-prompt-toolbar button:disabled {
  cursor: wait;
  opacity: 0.7;
}
.np-prompt-spinner {
  width: 13px;
  height: 13px;
  border: 1.5px solid rgba(78, 64, 229, 0.25);
  border-top-color: #4e40e5;
  border-radius: 50%;
  animation: np-prompt-spin 0.8s linear infinite;
}
@keyframes np-prompt-spin {
  to { transform: rotate(360deg); }
}
.np-system-prompt-box {
  position: relative;
}
.np-system-textarea,
.np-prompt-textarea {
  display: block;
  box-sizing: border-box;
  width: 100%;
  padding: 6px 8px;
  border: 1px solid rgba(6, 7, 9, 0.15);
  border-radius: 8px;
  outline: none;
  background: #fff;
  color: rgba(6, 7, 9, 0.82);
  font-family: inherit;
  font-size: 12px;
  line-height: 18px;
  resize: none;
  overflow-y: hidden;
  transition: height 0.18s ease, border-color 0.12s ease, box-shadow 0.12s ease;
}
.np-system-textarea:focus,
.np-prompt-textarea:focus {
  border-color: #4e40e5;
  box-shadow: 0 0 0 2px rgba(81, 71, 255, 0.1);
}
.np-system-textarea::placeholder,
.np-prompt-textarea::placeholder {
  color: rgba(28, 29, 35, 0.35);
}
.np-system-prompt-box.collapsed {
  height: 86px;
  overflow: hidden;
  border-radius: 8px;
}
.np-system-prompt-box.collapsed .np-system-textarea {
  height: 86px;
  overflow-y: auto;
}
.np-prompt-fade {
  position: absolute;
  right: 1px;
  bottom: 1px;
  left: 1px;
  height: 34px;
  border-radius: 0 0 8px 8px;
  background: linear-gradient(180deg, rgba(252, 252, 255, 0), #fcfcff 82%);
  pointer-events: none;
}
.np-prompt-toolbar svg {
  width: 14px;
  height: 14px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.3;
  stroke-linecap: round;
  stroke-linejoin: round;
}
.np-skill-ico {
  background: #eef4ff;
  color: #2f7cf6;
}
.np-skill-ico.robot {
  background: #1f4fa8;
  color: #9fd3ff;
  border-radius: 50%;
}
.np-support-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 10px;
  color: rgba(6, 7, 9, 0.82);
  font-size: 12px;
}
.np-support-row > span {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.np-output-format-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 28px;
  padding: 0 8px;
  border: 1px solid #e5e6eb;
  border-radius: 6px;
  background: #fff;
  color: #4e5969;
  font-size: 12px;
  line-height: 16px;
  white-space: nowrap;
  cursor: pointer;
}
.np-output-format-btn:hover {
  border-color: rgba(6, 7, 9, 0.25);
  color: #1d2129;
}
.np-output-format-info {
  flex: 0 0 auto;
  width: 15px;
  height: 15px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.25;
  stroke-linecap: round;
  stroke-linejoin: round;
}
.np-output-format-label {
  font-size: 12px;
  line-height: 16px;
}
.np-output-format-chevron {
  flex: 0 0 auto;
  width: 11px;
  height: 11px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.5;
  stroke-linecap: round;
  stroke-linejoin: round;
}
.np-fixed-type-chip {
  display: inline-flex;
  align-items: center;
  justify-self: start;
  height: 22px;
  padding: 0 8px;
  border-radius: 4px;
  background: #f2f3f5;
  color: #4e5969;
  font-size: 12px;
  line-height: 22px;
}
.np-reasoning-row {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 10px;
  color: rgba(6, 7, 9, 0.82);
  font-size: 13px;
  line-height: 20px;
}
.np-skill-card {
  position: relative;
}
.np-skill-remove {
  flex: 0 0 auto;
  width: 22px;
  height: 22px;
  padding: 0;
  border: none;
  border-radius: 5px;
  background: transparent;
  color: #86909c;
  font-size: 15px;
  line-height: 1;
  cursor: pointer;
  opacity: 0;
  transition: opacity 0.12s ease;
}
.np-skill-card:hover .np-skill-remove {
  opacity: 1;
}
.np-skill-remove:hover {
  background: rgba(6, 7, 9, 0.06);
  color: #1d2129;
}
.np-skill-ico.skill { background: #efe9ff; color: #7b61ff; }
.np-skill-ico.plugin { background: #eef4ff; color: #3b7bf6; }
.np-skill-ico.mcp { background: #e8f8f5; color: #00a6a6; }
.np-skill-ico.flow { background: #ebf9ee; color: #4fbf63; }
.np-skill-ico.knowledge { background: #fff3e8; color: #fe9f50; }
.np-skill-ico.bing { background: #eef4ff; color: #2f7cf6; }

.np-columns-json-tree {
  grid-template-columns: 16px minmax(0, 1fr) 118px 24px 24px 20px;
}
.np-schema-main-tree {
  display: grid;
  grid-template-columns: 16px minmax(0, 1fr) 118px 24px 24px 20px;
  gap: 6px;
  align-items: center;
}
.np-json-children-toggle {
  display: inline-grid;
  place-items: center;
  width: 16px;
  height: 24px;
  padding: 0;
  border: none;
  background: transparent;
  color: #4e5969;
  cursor: pointer;
}
.np-json-children-toggle svg {
  width: 11px;
  height: 11px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.5;
  stroke-linecap: round;
  stroke-linejoin: round;
  transform: rotate(-90deg);
  transition: transform 0.15s ease;
}
.np-json-children-toggle svg.open {
  transform: rotate(0deg);
}
.np-json-tree-spacer,
.np-add-child-spacer {
  display: block;
  width: 16px;
}
.np-add-child-btn {
  display: inline-grid;
  place-items: center;
  width: 24px;
  height: 24px;
  padding: 0;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: #4e5969;
  cursor: pointer;
}
.np-add-child-btn:hover {
  background: rgba(6, 7, 9, 0.06);
  color: #1d2129;
}
.np-add-child-btn svg {
  width: 15px;
  height: 15px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.35;
  stroke-linecap: round;
  stroke-linejoin: round;
}
.np-json-children {
  position: relative;
  margin-top: 2px;
  padding-bottom: 2px;
}
.np-json-children::before {
  content: '';
  position: absolute;
  top: 0;
  bottom: 15px;
  left: 8px;
  width: 1px;
  background: #e5e6eb;
}
.np-json-child-wrap {
  position: relative;
  margin-bottom: 6px;
  border-radius: 6px;
}
.np-json-child-wrap:last-child {
  margin-bottom: 0;
}
.np-json-child-wrap::before {
  content: '';
  position: absolute;
  top: 50%;
  left: 8px;
  width: 23px;
  height: 1px;
  background: #e5e6eb;
  pointer-events: none;
}
.np-json-child-row {
  display: grid;
  grid-template-columns: 31px minmax(0, 1fr) 118px 24px 24px 20px;
  gap: 6px;
  align-items: center;
}
.np-json-child-indent {
  display: block;
}
.np-json-child-wrap.expanded {
  margin-left: -6px;
  margin-right: -6px;
  padding: 6px 6px 8px;
  background: #f6f6fc;
}
.np-json-child-wrap.expanded::before {
  left: 2px;
  width: 29px;
}
.np-json-child-wrap.expanded .np-json-child-row {
  margin-left: -6px;
  margin-right: -6px;
  padding-left: 6px;
  padding-right: 6px;
  box-sizing: border-box;
}
.np-json-child-wrap.expanded .np-json-child-desc {
  margin-left: 31px;
}
</style>
