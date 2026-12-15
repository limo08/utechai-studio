<template>
  <div class="np-stack">
    <InputsParametersField
      v-model="cfg.inputParameters"
      :title="t('dagWorkflows.npInput')"
      :tooltip="t('dagWorkflows.npCodeInputTip')"
      :add-title="t('dagWorkflows.npAddInput')"
      add-name-prefix="auto_"
    />

    <FormSection :title="t('dagWorkflows.npCode')">
      <template #action>
        <n-dropdown trigger="click" placement="bottom-end" :options="languageMenuOptions" @select="onLanguageChange">
          <button class="np-code-lang-btn" type="button" :title="t('dagWorkflows.npLanguage')">
            <span>{{ languageLabel }}</span>
            <svg viewBox="0 0 12 12" aria-hidden="true"><path d="m2.5 4.5 3.5 3.5 3.5-3.5" /></svg>
          </button>
        </n-dropdown>
        <button class="np-action-text-btn" type="button" @click="ideOpen = true">
          <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M9.5 3.5 12.5 6.5M3.5 12.5l1-3 6.5-6.5a1.4 1.4 0 0 1 2 2L6.5 11.5l-3 1z" /></svg>
          {{ t('dagWorkflows.npEditInIde') }}
        </button>
      </template>
      <div class="np-code-editor">
        <PythonCodeEditor
          v-model="cfg.code"
          theme="dark"
          :language="cfg.language"
          :placeholder="t('dagWorkflows.npCodePlaceholder')"
        />
      </div>
    </FormSection>

    <SchemaOutputsField
      v-model="cfg.outputs"
      :title="t('dagWorkflows.npOutput')"
      :tooltip="t('dagWorkflows.npCodeOutputTip')"
      :add-title="t('dagWorkflows.npAddOutput')"
    />

    <ExceptionSettings v-model="cfg.settingOnError" :default-timeout="60" />

    <CodeIdeOverlay
      v-if="ideOpen"
      :code="cfg.code"
      :language="cfg.language"
      :title="node.title || t('dagWorkflows.npCode')"
      @update:code="(value: string) => (cfg.code = value)"
      @update:language="onLanguageChange"
      @close="ideOpen = false"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { t } from '@/composables/i18n';
import PythonCodeEditor from '@/components/PythonCodeEditor.vue';
import type { DagPanelProps } from './types';
import CodeIdeOverlay from './CodeIdeOverlay.vue';
import ExceptionSettings from './ExceptionSettings.vue';
import FormSection from './FormSection.vue';
import InputsParametersField from './InputsParametersField.vue';
import SchemaOutputsField from './SchemaOutputsField.vue';
import {
  CODE_LANGUAGE_LABELS,
  CODE_LANGUAGE_DROPDOWN_OPTIONS,
  CODE_TEMPLATES,
  codeForLanguage,
  normalizeCodeLanguage,
  type CodeLanguage,
} from './codeLanguages';
import { ensureInputParameters, ensureOutputs, ensureSettingOnError, ensureString } from './helpers';

const props = defineProps<DagPanelProps>();
const cfg = props.node.config;

const ideOpen = ref(false);
ensureString(cfg, 'language', 'python');
cfg.language = normalizeCodeLanguage(cfg.language);
if (typeof cfg.code !== 'string' || !cfg.code) {
  cfg.code = CODE_TEMPLATES[cfg.language as CodeLanguage];
}
ensureInputParameters(cfg, [{ name: 'content', value: '', type: 'string' }]);
ensureOutputs(cfg, [{ name: 'content', type: 'string' }]);
ensureSettingOnError(cfg);

const languageLabel = computed(() => CODE_LANGUAGE_LABELS[normalizeCodeLanguage(cfg.language)]);
const languageMenuOptions = CODE_LANGUAGE_DROPDOWN_OPTIONS;

function onLanguageChange(value: string) {
  const next = normalizeCodeLanguage(value);
  cfg.code = codeForLanguage(cfg.code, next);
  cfg.language = next;
}
</script>

<style scoped>
.np-code-lang-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 24px;
  padding: 0 6px 0 8px;
  border: 1px solid #e5e6eb;
  border-radius: 6px;
  background: #fff;
  color: #4e5969;
  font-size: 12px;
  line-height: 22px;
  cursor: pointer;
}
.np-code-lang-btn:hover {
  border-color: rgba(6, 7, 9, 0.25);
  color: #1d2129;
}
.np-code-lang-btn svg {
  width: 10px;
  height: 10px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.4;
  stroke-linecap: round;
  stroke-linejoin: round;
}
</style>
