<template>
  <Teleport to="#dag-canvas-area">
    <div class="code-ide-overlay" @keydown.esc="emit('close')">
      <header class="code-ide-head">
        <div class="code-ide-head-left">
          <span class="code-ide-logo" aria-hidden="true">
            <svg viewBox="0 0 24 24"><path d="M8.5 8 4 12l4.5 4M15.5 8 20 12l-4.5 4M13.5 6l-3 12" /></svg>
          </span>
          <span class="code-ide-title">{{ title || t('dagWorkflows.npCode') }}</span>
          <n-dropdown v-if="mode !== 'json'" trigger="click" placement="bottom-start" :options="languageOptions" @select="onSelectLanguage">
            <button class="code-ide-lang" type="button">
              <span class="code-ide-lang-prefix">{{ t('dagWorkflows.npLanguage') }}</span>
              <span class="code-ide-lang-value">{{ languageLabel }}</span>
              <svg class="code-ide-chevron" viewBox="0 0 12 12" aria-hidden="true"><path d="m2.5 4.5 3.5 3.5 3.5-3.5" /></svg>
            </button>
          </n-dropdown>
          <span v-else class="code-ide-lang code-ide-lang-static">
            <span class="code-ide-lang-prefix">{{ t('dagWorkflows.npLanguage') }}</span>
            <span class="code-ide-lang-value">JSON</span>
          </span>
        </div>
        <div class="code-ide-head-right">
          <button v-if="mode === 'json'" class="code-ide-test code-ide-import" type="button" @click="emit('apply', code)">
            <svg viewBox="0 0 16 16" aria-hidden="true">
              <path d="M8 2.5v7M5.4 7l2.6 2.6L10.6 7M3 12.5h10" />
            </svg>
            {{ t('dagWorkflows.npImport') }}
          </button>
          <button v-else class="code-ide-test" type="button" @click="testCode">
            <svg viewBox="0 0 16 16" aria-hidden="true">
              <circle cx="8" cy="8" r="6" />
              <path d="M6.5 5.2 10.8 8l-4.3 2.8z" />
            </svg>
            {{ t('dagWorkflows.npTestCode') }}
          </button>
          <button class="code-ide-exit" type="button" :title="t('dagWorkflows.exitIde')" @click="emit('close')">
            <svg viewBox="0 0 20 20" aria-hidden="true">
              <path d="M3.5 5h11M3.5 10h9M3.5 15h11" />
              <path d="m15.5 7 2.5 3-2.5 3" />
            </svg>
          </button>
        </div>
      </header>
      <div class="code-ide-editor">
        <PythonCodeEditor
          :key="mode === 'json' ? 'json' : normalizedLanguage"
          :model-value="code"
          :language="mode === 'json' ? 'javascript' : normalizedLanguage"
          theme="dark"
          @update:model-value="onCodeInput"
        />
      </div>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted } from 'vue';
import { useMessage } from 'naive-ui';
import { t } from '@/composables/i18n';
import PythonCodeEditor from '@/components/PythonCodeEditor.vue';
import { CODE_LANGUAGE_DROPDOWN_OPTIONS, CODE_LANGUAGE_LABELS, normalizeCodeLanguage } from './codeLanguages';

const props = withDefaults(defineProps<{
  code?: string;
  language?: string;
  title?: string;
  mode?: 'code' | 'json';
}>(), {
  code: '',
  language: 'python',
  title: '',
  mode: 'code',
});

const emit = defineEmits<{
  (event: 'update:code', value: string): void;
  (event: 'update:language', value: string): void;
  (event: 'apply', value: string): void;
  (event: 'close'): void;
}>();

const message = useMessage();

const normalizedLanguage = computed(() => normalizeCodeLanguage(props.language));

const languageLabel = computed(() => CODE_LANGUAGE_LABELS[normalizedLanguage.value]);

const languageOptions = CODE_LANGUAGE_DROPDOWN_OPTIONS;

function onSelectLanguage(value: string) {
  emit('update:language', normalizeCodeLanguage(value));
}

function onCodeInput(value: string) {
  emit('update:code', value);
}

function testCode() {
  message.info(t('dagWorkflows.codeTestPending'));
}

function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape') emit('close');
}

onMounted(() => {
  window.addEventListener('keydown', onKeydown);
});
onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeydown);
});
</script>

<style scoped>
.code-ide-overlay {
  position: absolute;
  inset: 0;
  z-index: 30;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  background: #fcfcff;
  outline: none;
}

.code-ide-head {
  flex: 0 0 46px;
  height: 46px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 16px 0 12px;
  background: #fcfcff;
}

.code-ide-head-left {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.code-ide-logo {
  display: inline-grid;
  place-items: center;
  flex: 0 0 auto;
  width: 24px;
  height: 24px;
  border-radius: 4px;
  background: #00b2b2;
  color: #fff;
}

.code-ide-logo svg {
  width: 15px;
  height: 15px;
  fill: none;
  stroke: currentColor;
  stroke-width: 2.2;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.code-ide-title {
  overflow: hidden;
  color: #1d2129;
  font-size: 15px;
  font-weight: 500;
  line-height: 22px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.code-ide-lang {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 30px;
  margin-left: 4px;
  padding: 0 8px 0 10px;
  border: 1px solid #e5e6eb;
  border-radius: 6px;
  background: #fff;
  font-size: 12px;
  line-height: 28px;
  cursor: pointer;
}

.code-ide-lang:hover {
  border-color: rgba(6, 7, 9, 0.25);
}

.code-ide-lang-prefix {
  color: #86909c;
}

.code-ide-lang-value {
  color: #4e5969;
}
.code-ide-lang-static {
  cursor: default;
}

.code-ide-chevron {
  width: 11px;
  height: 11px;
  fill: none;
  stroke: #4e5969;
  stroke-width: 1.4;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.code-ide-head-right {
  display: flex;
  align-items: center;
  gap: 10px;
  flex: 0 0 auto;
}

.code-ide-test {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 30px;
  padding: 0 10px;
  border: none;
  border-radius: 6px;
  background: #efedff;
  color: #4e40e5;
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
}

.code-ide-test:hover {
  background: #e5e2ff;
}

.code-ide-test svg {
  width: 14px;
  height: 14px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.3;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.code-ide-test svg path {
  fill: currentColor;
  stroke: none;
}
.code-ide-test.code-ide-import svg path {
  fill: none;
  stroke: currentColor;
  stroke-width: 1.5;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.code-ide-exit {
  display: inline-grid;
  place-items: center;
  width: 26px;
  height: 26px;
  padding: 0;
  border: none;
  border-radius: 5px;
  background: transparent;
  color: #1d2129;
  cursor: pointer;
}

.code-ide-exit:hover {
  background: #f2f3f5;
}

.code-ide-exit svg {
  width: 19px;
  height: 19px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.7;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.code-ide-editor {
  flex: 1;
  min-height: 0;
  overflow: hidden;
  background: #1e1e1e;
}

.code-ide-editor :deep(.python-code-editor) {
  height: 100%;
}
</style>
