<template>
  <section class="data-source-panel">
    <div class="ds-header">
      <div>
        <div class="ds-title">{{ t('datasources.title') }}</div>
        <div class="ds-subtitle">{{ t('datasources.subtitle') }}</div>
      </div>
      <n-space :wrap="false">
        <n-button secondary :loading="loading" @click="load">{{ t('datasources.refresh') }}</n-button>
        <n-button type="primary" @click="openPicker">{{ t('datasources.add') }}</n-button>
      </n-space>
    </div>

    <n-alert v-if="loadError" type="error" :show-icon="false" class="ds-alert">{{ t('datasources.loadFailed') }}</n-alert>

    <n-spin :show="loading">
      <div v-if="!loading && !loadError && !dataSources.length" class="ds-empty">
        <div class="ds-empty-icon" aria-hidden="true">
          <svg viewBox="0 0 24 24" width="32" height="32" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
            <ellipse cx="12" cy="5.5" rx="7.5" ry="3" />
            <path d="M4.5 5.5v6c0 1.7 3.4 3 7.5 3s7.5-1.3 7.5-3v-6" />
            <path d="M4.5 11.5v6c0 1.7 3.4 3 7.5 3s7.5-1.3 7.5-3v-6" />
          </svg>
        </div>
        <div class="ds-empty-title">{{ t('datasources.emptyTitle') }}</div>
        <div class="ds-empty-desc">{{ t('datasources.emptyDescription') }}</div>
        <n-button type="primary" @click="openPicker">{{ t('datasources.add') }}</n-button>
      </div>

      <div v-else-if="dataSources.length" class="ds-list">
        <article v-for="item in dataSources" :key="item.id" class="ds-row">
          <span class="ds-row-icon"><DataSourceIcon :provider="item.provider" :size="26" /></span>
          <div class="ds-row-copy">
            <div class="ds-row-title-line">
              <span class="ds-row-name">{{ item.name }}</span>
              <n-tag size="small" round :bordered="false" :type="item.enabled ? 'success' : 'default'">
                {{ item.enabled ? t('datasources.enabled') : t('datasources.disabled') }}
              </n-tag>
            </div>
            <div class="ds-row-meta">
              <span>{{ providerName(item) }}</span>
              <span class="ds-meta-dot" aria-hidden="true">·</span>
              <span>{{ t('datasources.updatedAt') }} {{ formatTime(item.updatedAt) }}</span>
            </div>
          </div>
          <n-space :wrap="false" class="ds-row-actions">
            <n-button quaternary size="small" @click="openEdit(item)">{{ t('datasources.edit') }}</n-button>
            <n-button quaternary size="small" @click="toggleEnabled(item)">{{ item.enabled ? t('datasources.disable') : t('datasources.enable') }}</n-button>
            <n-button quaternary size="small" type="error" @click="confirmDelete(item)">{{ t('datasources.delete') }}</n-button>
          </n-space>
        </article>
      </div>
    </n-spin>

    <n-modal :show="pickerVisible" :mask-closable="true" @update:show="(value: boolean) => (pickerVisible = value)">
      <div class="ds-modal ds-picker" role="dialog" aria-modal="true">
        <header class="ds-picker-header">
          <div>
            <h2 class="ds-picker-title">{{ t('datasources.availableTitle') }}</h2>
            <p class="ds-picker-subtitle">{{ t('datasources.availableSubtitle') }}</p>
          </div>
          <button class="ds-close" type="button" :aria-label="t('datasources.close')" @click="pickerVisible = false">×</button>
        </header>
        <div class="ds-picker-toolbar">
          <n-input
            v-model:value="searchKeyword"
            class="ds-picker-search"
            clearable
            :placeholder="t('datasources.searchPlaceholder')"
          >
            <template #prefix>
              <svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round">
                <circle cx="7" cy="7" r="4.5" />
                <path d="m10.4 10.4 3.2 3.2" />
              </svg>
            </template>
          </n-input>
        </div>
        <div v-if="filteredProviders.length" class="ds-provider-grid">
          <button
            v-for="provider in filteredProviders"
            :key="provider.key"
            type="button"
            class="ds-provider-card"
            @click="chooseProvider(provider.key)"
          >
            <span class="ds-provider-card-icon"><DataSourceIcon :provider="provider.key" :size="24" /></span>
            <span class="ds-provider-card-copy">
              <span class="ds-provider-card-name">{{ provider.name }}</span>
              <span class="ds-provider-card-desc">{{ t(provider.descKey) }}</span>
            </span>
          </button>
        </div>
        <div v-else class="ds-picker-empty">{{ t('datasources.searchEmpty') }}</div>
      </div>
    </n-modal>

    <n-modal :show="editorVisible" :mask-closable="false" @update:show="(value: boolean) => (editorVisible = value)">
      <div class="ds-modal ds-editor" role="dialog" aria-modal="true">
        <header class="ds-editor-header">
          <span v-if="activeProvider" class="ds-editor-icon"><DataSourceIcon :provider="activeProvider.key" :size="30" /></span>
          <div class="ds-editor-heading">
            <h2 class="ds-editor-title">{{ editingItem ? t('datasources.editTitle') : t('datasources.addTitle') }}</h2>
            <p v-if="activeProvider" class="ds-editor-desc">{{ activeProvider.name }} · {{ t(activeProvider.descKey) }}</p>
          </div>
          <button class="ds-close" type="button" :aria-label="t('datasources.close')" @click="editorVisible = false">×</button>
        </header>

        <n-form class="ds-editor-form" label-placement="top" :show-feedback="false" @submit.prevent="save">
          <div class="ds-form-grid">
            <n-form-item :label="t('datasources.nameLabel')" required class="ds-form-item-full">
              <n-input v-model:value="form.name" :placeholder="t('datasources.namePlaceholder')" :maxlength="100" />
            </n-form-item>
            <n-form-item
              v-for="field in activeFields"
              :key="field.key"
              :label="t(field.labelKey)"
              :required="isFieldRequired(field)"
            >
              <n-input
                v-model:value="form.config[field.key]"
                :type="field.secret ? 'password' : 'text'"
                :show-password-on="field.secret ? 'click' : undefined"
                :placeholder="fieldPlaceholder(field)"
              />
            </n-form-item>
          </div>

          <div class="ds-enabled-row">
            <div>
              <div class="ds-enabled-title">{{ t('datasources.enabledLabel') }}</div>
              <div class="ds-enabled-help">{{ t('datasources.enabledHelp') }}</div>
            </div>
            <n-switch v-model:value="form.enabled" />
          </div>
        </n-form>

        <n-alert v-if="testResult" :type="testResult.ok ? 'success' : 'error'" :show-icon="false" class="ds-test-result">
          {{ testResult.message }}
        </n-alert>

        <footer class="ds-editor-footer">
          <n-button :loading="testing" :disabled="saving" @click="testConnection">
            {{ testing ? t('datasources.testing') : t('datasources.test') }}
          </n-button>
          <div class="ds-editor-footer-actions">
            <n-button :disabled="testing" @click="editorVisible = false">{{ t('datasources.cancel') }}</n-button>
            <n-button type="primary" :loading="saving" :disabled="testing" @click="save">{{ t('datasources.save') }}</n-button>
          </div>
        </footer>
      </div>
    </n-modal>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue';
import { NAlert, NButton, NForm, NFormItem, NInput, NModal, NSpace, NSpin, NSwitch, NTag, useDialog, useMessage } from 'naive-ui';
import { t, useLocale } from '@/composables/i18n';
import {
  createDataSource,
  deleteDataSource,
  fetchDataSources,
  testDataSourceConnection,
  updateDataSource,
  updateDataSourceStatus,
  type DataSourceItem,
} from '@/api/data-sources';
import { localizedServerText } from '@/utils/serverText';
import DataSourceIcon from './DataSourceIcon.vue';
import {
  dataSourceProviders,
  findDataSourceProvider,
  type DataSourceFieldOption,
} from './dataSourceCatalog';

const message = useMessage();
const dialog = useDialog();
const { locale } = useLocale();

const dataSources = ref<DataSourceItem[]>([]);
const loading = ref(false);
const loadError = ref(false);
const saving = ref(false);
const testing = ref(false);
const testResult = ref<{ ok: boolean; message: string } | null>(null);

const pickerVisible = ref(false);
const searchKeyword = ref('');
const editorVisible = ref(false);
const editingItem = ref<DataSourceItem | null>(null);
const selectedProviderKey = ref('');
const form = reactive({
  name: '',
  enabled: true,
  config: {} as Record<string, string>,
});

const activeProvider = computed(() => findDataSourceProvider(selectedProviderKey.value) || null);
const activeFields = computed<DataSourceFieldOption[]>(() => activeProvider.value?.fields || []);
const filteredProviders = computed(() => {
  const query = searchKeyword.value.trim().toLowerCase();
  if (!query) return dataSourceProviders;
  return dataSourceProviders.filter((provider) => {
    const haystack = [provider.name, provider.key, t(provider.descKey)].join(' ').toLowerCase();
    return haystack.includes(query);
  });
});

function providerName(item: DataSourceItem): string {
  return findDataSourceProvider(item.provider)?.name || item.providerLabel || item.provider;
}

function formatTime(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString(locale.value === 'en-US' ? 'en-US' : 'zh-CN', { hour12: false });
}

function errorText(error: unknown, fallback: string): string {
  const detail = (error as { response?: { data?: { detail?: unknown; message?: unknown } } })?.response?.data?.detail
    ?? (error as { response?: { data?: { message?: unknown } } })?.response?.data?.message;
  if (typeof detail === 'string' && detail.trim()) return detail;
  if (Array.isArray(detail) && detail.length) return detail.map((entry: any) => entry?.msg || String(entry)).join('；');
  if (error instanceof Error && error.message) return error.message;
  return fallback;
}

async function load() {
  loading.value = true;
  loadError.value = false;
  try {
    dataSources.value = await fetchDataSources();
  } catch {
    loadError.value = true;
  } finally {
    loading.value = false;
  }
}

function openPicker() {
  searchKeyword.value = '';
  pickerVisible.value = true;
}

function resetForm(item: DataSourceItem | null) {
  testResult.value = null;
  form.name = item?.name || '';
  form.enabled = item?.enabled ?? true;
  const next: Record<string, string> = {};
  for (const field of activeFields.value) {
    const existing = item?.config?.[field.key];
    next[field.key] = field.secret ? '' : (existing ?? '');
  }
  if (item) {
    for (const [key, value] of Object.entries(item.config || {})) {
      if (!(key in next)) next[key] = value;
    }
  }
  form.config = next;
}

function chooseProvider(providerKey: string) {
  pickerVisible.value = false;
  editingItem.value = null;
  selectedProviderKey.value = providerKey;
  resetForm(null);
  editorVisible.value = true;
}

function openEdit(item: DataSourceItem) {
  editingItem.value = item;
  selectedProviderKey.value = item.provider;
  resetForm(item);
  editorVisible.value = true;
}

function isFieldRequired(field: DataSourceFieldOption): boolean {
  if (!field.required) return false;
  if (field.secret && editingItem.value?.secrets?.[field.key]) return false;
  return true;
}

function fieldPlaceholder(field: DataSourceFieldOption): string {
  const savedMask = editingItem.value?.secrets?.[field.key];
  if (field.secret && savedMask) return t('datasources.secretKept', { masked: savedMask });
  if (field.default) return field.default;
  return t('datasources.enterField', { field: t(field.labelKey) });
}

function validateForm(): string | null {
  if (!form.name.trim()) return t('datasources.nameRequired');
  const missing: string[] = [];
  for (const field of activeFields.value) {
    if (!field.required) continue;
    const value = String(form.config[field.key] ?? '').trim();
    if (field.secret) {
      const saved = editingItem.value?.secrets?.[field.key];
      if (!value && !saved) missing.push(t(field.labelKey));
    } else if (!value && !field.default) {
      missing.push(t(field.labelKey));
    }
  }
  if (missing.length) return t('datasources.fieldsRequired', { fields: missing.join('、') });
  const requireAny = activeProvider.value?.requireAnyOf || [];
  if (requireAny.length) {
    const provided = requireAny.some((key) => String(form.config[key] ?? '').trim() || editingItem.value?.secrets?.[key]);
    if (!provided) {
      const labels = requireAny.map((key) => {
        const field = activeFields.value.find((item) => item.key === key);
        return field ? t(field.labelKey) : key;
      });
      return t('datasources.requireAnyOf', { fields: labels.join(' / ') });
    }
  }
  return null;
}

function buildConfig(): Record<string, string> {
  const config: Record<string, string> = {};
  for (const field of activeFields.value) {
    config[field.key] = String(form.config[field.key] ?? '').trim();
  }
  return config;
}

async function testConnection() {
  const validationError = validateForm();
  if (validationError) {
    message.error(validationError);
    return;
  }
  testing.value = true;
  testResult.value = null;
  try {
    const result = await testDataSourceConnection({
      provider: selectedProviderKey.value,
      config: buildConfig(),
      dataSourceId: editingItem.value?.id,
    });
    const fallback = result.ok ? t('datasources.testSuccess') : t('datasources.testFailed');
    testResult.value = { ok: result.ok, message: localizedServerText(result.message, fallback) };
  } catch (error) {
    testResult.value = { ok: false, message: errorText(error, t('datasources.testFailed')) };
  } finally {
    testing.value = false;
  }
}

async function save() {
  const validationError = validateForm();
  if (validationError) {
    message.error(validationError);
    return;
  }
  const name = form.name.trim();
  const payload = {
    name,
    provider: selectedProviderKey.value,
    enabled: form.enabled,
    config: buildConfig(),
  };

  saving.value = true;
  try {
    const editing = editingItem.value;
    const saved = editing
      ? await updateDataSource(editing.id, payload)
      : await createDataSource(payload);
    if (editing) {
      dataSources.value = dataSources.value.map((item) => (item.id === saved.id ? saved : item));
      message.success(t('datasources.saved'));
    } else {
      dataSources.value = [saved, ...dataSources.value];
      message.success(t('datasources.created'));
    }
    editorVisible.value = false;
  } catch (error) {
    message.error(errorText(error, t('datasources.saveFailed')));
  } finally {
    saving.value = false;
  }
}

async function toggleEnabled(item: DataSourceItem) {
  try {
    const saved = await updateDataSourceStatus(item.id, !item.enabled);
    dataSources.value = dataSources.value.map((current) => (current.id === saved.id ? saved : current));
    message.success(saved.enabled ? t('datasources.enabledToast') : t('datasources.disabledToast'));
  } catch (error) {
    message.error(errorText(error, t('datasources.statusFailed')));
  }
}

function confirmDelete(item: DataSourceItem) {
  dialog.warning({
    title: t('datasources.deleteTitle'),
    content: t('datasources.deleteConfirm', { name: item.name }),
    positiveText: t('datasources.delete'),
    negativeText: t('datasources.cancel'),
    async onPositiveClick() {
      try {
        await deleteDataSource(item.id);
        dataSources.value = dataSources.value.filter((current) => current.id !== item.id);
        message.success(t('datasources.deleted'));
      } catch (error) {
        message.error(errorText(error, t('datasources.deleteFailed')));
      }
    },
  });
}

onMounted(load);
</script>

<style scoped>
.data-source-panel {
  min-height: 100%;
}

.ds-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
  padding-bottom: 18px;
  border-bottom: 1px solid #eef1f6;
}

.ds-title {
  font-size: 22px;
  font-weight: 700;
  color: #172033;
}

.ds-subtitle {
  margin-top: 4px;
  color: #667085;
  font-size: 13px;
}

.ds-alert {
  margin-top: 16px;
}

.ds-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  padding: 78px 24px;
  gap: 10px;
}

.ds-empty-icon {
  width: 64px;
  height: 64px;
  border-radius: 18px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #4f7cff;
  background: #eef4ff;
  margin-bottom: 6px;
}

.ds-empty-title {
  font-size: 16px;
  font-weight: 600;
  color: #172033;
}

.ds-empty-desc {
  color: #667085;
  font-size: 13px;
  margin-bottom: 10px;
}

.ds-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding-top: 18px;
}

.ds-row {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 15px 16px;
  border: 1px solid #e6eaf2;
  border-radius: 10px;
  background: #fff;
  transition: border-color 0.15s ease, box-shadow 0.15s ease;
}

.ds-row:hover {
  border-color: #cfdaf0;
  box-shadow: 0 3px 12px rgba(15, 23, 42, 0.05);
}

.ds-row-icon {
  width: 42px;
  height: 42px;
  border-radius: 10px;
  border: 1px solid #edf1f7;
  background: #f8fafc;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.ds-row-copy {
  min-width: 0;
  flex: 1;
}

.ds-row-title-line {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.ds-row-name {
  font-size: 14px;
  font-weight: 600;
  color: #172033;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ds-row-meta {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 4px;
  color: #7a8599;
  font-size: 12px;
}

.ds-meta-dot {
  opacity: 0.6;
}

.ds-row-actions {
  flex-shrink: 0;
}

.ds-modal {
  border-radius: 14px;
  background: #fff;
  box-shadow: 0 24px 70px rgba(15, 23, 42, 0.28);
  overflow: hidden;
}

.ds-picker {
  width: min(1180px, calc(100vw - 48px));
  height: min(760px, calc(100vh - 64px));
  display: flex;
  flex-direction: column;
}

.ds-picker-header,
.ds-editor-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding: 22px 24px 16px;
}

.ds-picker-title,
.ds-editor-title {
  margin: 0;
  font-size: 20px;
  font-weight: 700;
  color: #172033;
}

.ds-picker-subtitle,
.ds-editor-desc {
  margin: 5px 0 0;
  color: #7a8599;
  font-size: 13px;
}

.ds-close {
  width: 30px;
  height: 30px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: #7a8599;
  font-size: 22px;
  line-height: 1;
  cursor: pointer;
  flex-shrink: 0;
}

.ds-close:hover {
  background: #f1f5f9;
  color: #172033;
}

.ds-picker-toolbar {
  padding: 0 24px 14px;
}

.ds-picker-search {
  max-width: 320px;
}

.ds-picker-empty {
  flex: 1;
  min-height: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  text-align: center;
  color: #7a8599;
  font-size: 13px;
}

.ds-provider-grid {
  flex: 1;
  min-height: 0;
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  align-content: start;
  gap: 12px;
  padding: 4px 24px 24px;
  overflow: auto;
}

.ds-provider-card {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  min-height: 84px;
  padding: 18px 16px;
  border: 1px solid #e4e9f2;
  border-radius: 8px;
  background: #fff;
  text-align: left;
  cursor: pointer;
  transition: border-color 0.15s ease, background 0.15s ease, transform 0.15s ease;
}

.ds-provider-card:hover {
  border-color: #7ba2ff;
  background: #f5f8ff;
  transform: translateY(-1px);
}

.ds-provider-card-icon {
  width: 24px;
  height: 24px;
  flex-shrink: 0;
  margin-top: 1px;
}

.ds-provider-card-copy {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.ds-provider-card-name {
  font-size: 14px;
  font-weight: 600;
  color: #172033;
  line-height: 1.35;
}

.ds-provider-card-desc {
  font-size: 12px;
  line-height: 1.5;
  color: #7a8599;
}

.ds-editor {
  width: min(660px, calc(100vw - 48px));
  max-height: calc(100vh - 64px);
  display: flex;
  flex-direction: column;
}

.ds-editor-header {
  justify-content: flex-start;
  border-bottom: 1px solid #eef1f6;
}

.ds-editor-heading {
  flex: 1;
  min-width: 0;
}

.ds-editor-icon {
  margin-top: 2px;
}

.ds-editor-form {
  padding: 18px 24px 6px;
  overflow: auto;
}

.ds-form-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 6px 16px;
}

.ds-form-item-full {
  grid-column: 1 / -1;
}

.ds-enabled-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 14px 0 4px;
}

.ds-enabled-title {
  font-size: 13px;
  font-weight: 600;
  color: #172033;
}

.ds-enabled-help {
  margin-top: 3px;
  font-size: 12px;
  color: #7a8599;
}

.ds-test-result {
  margin: 0 24px 4px;
}

.ds-editor-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  padding: 14px 24px 20px;
}

.ds-editor-footer-actions {
  display: flex;
  gap: 10px;
}

html.dark .ds-header {
  border-bottom-color: #263044;
}

html.dark .ds-title,
html.dark .ds-empty-title,
html.dark .ds-row-name,
html.dark .ds-picker-title,
html.dark .ds-editor-title,
html.dark .ds-provider-card-name,
html.dark .ds-enabled-title {
  color: #f4f4f5;
}

html.dark .ds-subtitle,
html.dark .ds-empty-desc,
html.dark .ds-row-meta,
html.dark .ds-picker-subtitle,
html.dark .ds-editor-desc,
html.dark .ds-provider-card-desc,
html.dark .ds-enabled-help {
  color: #a1a1aa;
}

html.dark .ds-empty-icon {
  background: rgba(54, 106, 255, 0.16);
  color: #93c5fd;
}

html.dark .ds-row {
  border-color: #263044;
  background: #111827;
}

html.dark .ds-row:hover {
  border-color: #3b82f6;
}

html.dark .ds-row-icon {
  border-color: #263044;
  background: #0f172a;
}

html.dark .ds-modal {
  background: #18181b;
  box-shadow: 0 24px 70px rgba(0, 0, 0, 0.6);
}

html.dark .ds-picker-header,
html.dark .ds-editor-header {
  border-bottom-color: #2c2c32;
}

html.dark .ds-provider-card {
  border-color: #2c2c32;
  background: #18181b;
}

html.dark .ds-picker-empty {
  color: #a1a1aa;
}

html.dark .ds-provider-card:hover {
  border-color: #3b82f6;
  background: #1e293b;
}

html.dark .ds-close:hover {
  background: #27272a;
  color: #f4f4f5;
}

@media (max-width: 1080px) {
  .ds-provider-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 640px) {
  .ds-form-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .ds-row {
    flex-wrap: wrap;
  }

  .ds-provider-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
