<template>
  <div class="np-stack">
    <template v-if="variant === 'knowledgeWrite'">
      <FormSection :title="t('dagWorkflows.npInput')" :tooltip="t('dagWorkflows.npKnowledgeWriteInputTip')">
        <div class="np-columns">
          <span>{{ t('dagWorkflows.npVariableName') }}</span>
          <span>{{ t('dagWorkflows.npVariableValue') }}</span>
          <span />
        </div>
        <div class="np-param-row">
          <div class="np-name-with-type">
            <span class="np-plain-name">knowledge<i class="np-name-star">*</i></span>
            <span class="np-type-pill">File/Do...</span>
          </div>
          <div class="np-file-input">
            <button class="np-upload-btn" type="button">
              <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 10V3M5 6l3-3 3 3M3 12.5h10" /></svg>
            </button>
            <n-input v-model:value="cfg.fileName" size="small" :placeholder="t('dagWorkflows.npUploadFile')" />
            <button class="np-ref-btn" type="button">
              <svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="5.3" /><circle cx="8" cy="8" r="2.2" /><path d="M8 1.2v1.4M8 13.4v1.4M1.2 8h1.4M13.4 8h1.4" /></svg>
            </button>
          </div>
          <button class="np-minus-btn" type="button">−</button>
        </div>
      </FormSection>

      <FormSection :title="t('dagWorkflows.npKnowledgeBase')" :tooltip="t('dagWorkflows.npKnowledgeWriteTip')">
        <div class="np-target-head">
          <span>{{ t('dagWorkflows.npTargetKnowledge') }}</span>
          <button class="np-add-btn" type="button" @click="addDataset">
            <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 3.2v9.6M3.2 8h9.6" /></svg>
          </button>
        </div>
        <div v-if="!cfg.datasets.length" class="np-knowledge-empty">
          <EmptyState :text="t('dagWorkflows.npKnowledgeWriteEmpty')" />
        </div>
        <div v-else class="np-knowledge-list">
          <div v-for="(item, index) in cfg.datasets" :key="index" class="np-known-kb-row">
            <span class="np-kb-ico"><svg viewBox="0 0 16 16"><path d="M3.5 4h8a1 1 0 0 1 1 1v8h-8a1 1 0 0 1-1-1V4zM5.5 7h5M5.5 10h4" /></svg></span>
            <span>{{ item }}</span>
            <button class="np-minus-btn" type="button" @click="cfg.datasets.splice(index, 1)">−</button>
          </div>
        </div>
      </FormSection>

      <OutputListField
        :rows="[
          { name: 'documentId', type: 'string' },
          { name: 'fileName', type: 'string' },
          { name: 'fileUrl', type: 'string' },
        ]"
        :title="t('dagWorkflows.npOutput')"
        :tooltip="t('dagWorkflows.npKnowledgeOutputTip')"
      />
    </template>

    <template v-else-if="variant === 'knowledgeDelete'">
      <FormSection :title="t('dagWorkflows.npInput')" :tooltip="t('dagWorkflows.npKnowledgeWriteInputTip')">
        <div class="np-columns">
          <span>{{ t('dagWorkflows.npVariableName') }}</span>
          <span>{{ t('dagWorkflows.npVariableValue') }}</span>
          <span />
        </div>
        <div class="np-param-row">
          <div class="np-name-with-type">
            <span class="np-plain-name">documentId<i class="np-name-star">*</i></span>
            <span class="np-type-pill">String</span>
          </div>
          <VariableValueInput
            :model-value="cfg.documentId || ''"
            @update:model-value="(value: string) => (cfg.documentId = value)"
          />
          <button class="np-minus-btn" type="button">−</button>
        </div>
      </FormSection>
      <FormSection :title="t('dagWorkflows.npKnowledgeBase')" :tooltip="t('dagWorkflows.npKnowledgeBaseTip')">
        <div class="np-target-head">
          <span>{{ t('dagWorkflows.npTargetKnowledge') }}</span>
          <button class="np-add-btn" type="button" @click="addDataset">
            <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 3.2v9.6M3.2 8h9.6" /></svg>
          </button>
        </div>
        <EmptyState v-if="!cfg.datasets.length" :text="t('dagWorkflows.npKnowledgeWriteEmpty')" />
      </FormSection>
      <OutputListField
        :rows="[{ name: 'isSuccess', type: 'boolean' }]"
        :title="t('dagWorkflows.npOutput')"
        :tooltip="t('dagWorkflows.npKnowledgeOutputTip')"
      />
    </template>

    <template v-else>
      <FormSection :title="t('dagWorkflows.npInput')" :tooltip="t('dagWorkflows.npKnowledgeQueryTip')">
        <div class="np-columns">
          <span>{{ t('dagWorkflows.npVariableName') }}</span>
          <span>{{ t('dagWorkflows.npVariableValue') }}</span>
          <span />
        </div>
        <div class="np-param-row">
          <div class="np-name-with-type">
            <span class="np-plain-name">Query<i class="np-name-star">*</i></span>
            <span class="np-type-pill">String</span>
          </div>
          <VariableValueInput
            v-model="cfg.query"
            @update:type-value="() => undefined"
          />
          <button class="np-minus-btn" type="button">−</button>
        </div>
      </FormSection>

      <FormSection :title="t('dagWorkflows.npKnowledgeBase')" :tooltip="t('dagWorkflows.npKnowledgeBaseTip')">
        <div class="np-field-label np-mb-8"><span>{{ t('dagWorkflows.npKnowledgeSource') }}</span></div>
        <div class="np-kb-source-select">
          <span class="np-kb-ico"><svg viewBox="0 0 16 16"><path d="M3.5 4h8a1 1 0 0 1 1 1v8h-8a1 1 0 0 1-1-1V4zM5.5 7h5M5.5 10h4" /></svg></span>
          <n-select v-model:value="cfg.source" size="small" :options="sourceOptions" class="np-full" />
        </div>
        <div class="np-target-head np-mt-8">
          <span>{{ t('dagWorkflows.npTargetKnowledge') }}</span>
          <button class="np-add-btn" type="button" @click="addDataset">
            <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 3.2v9.6M3.2 8h9.6" /></svg>
          </button>
        </div>
        <div v-if="!cfg.datasets.length" class="np-knowledge-empty">
          <EmptyState :text="t('dagWorkflows.npKnowledgeSearchEmpty')" />
        </div>
        <div v-else class="np-knowledge-list">
          <div v-for="(item, index) in cfg.datasets" :key="index" class="np-known-kb-row">
            <span class="np-kb-ico"><svg viewBox="0 0 16 16"><path d="M3.5 4h8a1 1 0 0 1 1 1v8h-8a1 1 0 0 1-1-1V4zM5.5 7h5M5.5 10h4" /></svg></span>
            <span>{{ item }}</span>
            <button class="np-minus-btn" type="button" @click="cfg.datasets.splice(index, 1)">−</button>
          </div>
        </div>
      </FormSection>

      <FormSection :title="t('dagWorkflows.npOutput')" :tooltip="t('dagWorkflows.npKnowledgeOutputTip')">
        <div class="np-output-tree">
          <div class="np-tree-parent">
            <svg class="np-tree-caret" viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.4"><path d="m2.5 4.5 3.5 3.5 3.5-3.5" /></svg>
            <span>outputList</span>
            <span class="np-type-pill">Array&lt;Object&gt;</span>
          </div>
          <div class="np-tree-children">
            <div class="np-tree-leaf"><span>output</span><span class="np-type-pill">String</span></div>
            <div class="np-tree-leaf"><span>documentId</span><span class="np-type-pill">String</span></div>
          </div>
        </div>
      </FormSection>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { t } from '@/composables/i18n';
import type { DagPanelProps } from './types';
import EmptyState from './EmptyState.vue';
import FormSection from './FormSection.vue';
import OutputListField from './OutputListField.vue';
import VariableValueInput from './VariableValueInput.vue';
import { resolvePanelKey } from './nodeMeta';
import { ensureArray, ensureString } from './helpers';

const props = defineProps<DagPanelProps>();
const cfg = props.node.config;
const variant = computed(() => resolvePanelKey(props.node));

ensureString(cfg, 'query', '');
ensureString(cfg, 'source', 'TRAE轻量版知识库');
ensureArray(cfg, 'datasets', []);
if (!cfg.source) cfg.source = 'TRAE轻量版知识库';
ensureString(cfg, 'fileName', '');
if (variant.value === 'knowledgeWrite' && !cfg.kind) cfg.kind = 'write';
if (variant.value === 'knowledgeDelete' && !cfg.kind) cfg.kind = 'delete';
if (variant.value === 'knowledgeSearch' && !cfg.kind) cfg.kind = 'search';

const sourceOptions = computed(() => [
  { label: 'TRAE轻量版知识库', value: 'TRAE轻量版知识库' },
]);

function addDataset() {
  const name = 'TRAE轻量版知识库';
  if (variant.value === 'knowledgeWrite') {
    cfg.datasets.splice(0, cfg.datasets.length, name);
  } else if (!cfg.datasets.includes(name)) {
    cfg.datasets.push(name);
  }
}
</script>

<style scoped>
.np-name-with-type {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
}
.np-plain-name {
  display: inline-flex;
  align-items: center;
  color: rgba(6, 7, 9, 0.82);
  font-size: 12px;
  white-space: nowrap;
}
.np-name-star {
  color: #f53f3f;
  font-style: normal;
  margin-left: 1px;
}
.np-upload-btn {
  display: inline-grid;
  place-items: center;
  width: 22px;
  height: 22px;
  padding: 0;
  border: none;
  border-radius: 4px;
  background: #f2f3f5;
  color: #4e5969;
  cursor: pointer;
}
.np-upload-btn svg {
  width: 13px;
  height: 13px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.4;
  stroke-linecap: round;
  stroke-linejoin: round;
}
.np-target-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 4px;
  color: rgba(6, 7, 9, 0.82);
  font-size: 12px;
}
.np-knowledge-empty {
  margin-top: -2px;
}
.np-known-kb-row {
  display: flex;
  align-items: center;
  gap: 8px;
  min-height: 32px;
  padding: 0 8px;
  border: 1px solid #e5e6eb;
  border-radius: 6px;
  background: #fff;
  color: rgba(6, 7, 9, 0.82);
  font-size: 12px;
}
.np-written-kb-row {
  flex: 1;
}
.np-kb-ico {
  display: inline-grid;
  place-items: center;
  flex: 0 0 auto;
  width: 18px;
  height: 18px;
  border-radius: 4px;
  background: #4e6cff;
  color: #fff;
}
.np-kb-ico svg {
  width: 12px;
  height: 12px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.3;
  stroke-linecap: round;
  stroke-linejoin: round;
}
.np-kb-source-select {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 0 6px;
  border: 1px solid rgba(6, 7, 9, 0.15);
  border-radius: 6px;
  background: #fff;
}
.np-kb-source-select .n-select {
  flex: 1;
}
.np-kb-source-select .n-base-selection {
  border: none !important;
  background: transparent !important;
  box-shadow: none !important;
}
</style>
