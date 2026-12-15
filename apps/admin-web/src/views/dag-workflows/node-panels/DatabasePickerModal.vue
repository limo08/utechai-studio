<template>
  <n-modal :show="show" :mask-closable="true" @update:show="(value: boolean) => emit('update:show', value)">
    <div class="db-picker-modal" @pointerdown.stop>
      <aside class="db-picker-side">
        <div class="db-picker-side-title">{{ t('dagWorkflows.npSelectDatabase') }}</div>
        <n-input v-model:value="sourceKeyword" size="small" clearable :placeholder="t('dagWorkflows.npSearchDataSource')" class="db-picker-search">
          <template #prefix>
            <svg viewBox="0 0 16 16" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.5"><circle cx="7" cy="7" r="4.5" /><path d="m10.5 10.5 3 3" /></svg>
          </template>
        </n-input>
        <div class="db-picker-source-list">
          <n-spin :show="loadingSources">
            <div v-if="sourceError" class="db-picker-side-empty">{{ sourceError }}</div>
            <div v-else-if="!loadingSources && !filteredSources.length" class="db-picker-side-empty">
              {{ t('dagWorkflows.npNoEnabledDataSources') }}
            </div>
            <button
              v-for="source in filteredSources"
              :key="source.id"
              class="db-picker-source"
              :class="{ active: activeSource?.id === source.id }"
              type="button"
              @click="selectSource(source)"
            >
              <span class="db-picker-source-ico"><DataSourceIcon :provider="source.provider" :size="20" /></span>
              <span class="db-picker-source-copy">
                <span class="db-picker-source-name">{{ source.name }}</span>
                <span class="db-picker-source-provider">{{ source.providerLabel || source.provider }}</span>
              </span>
            </button>
          </n-spin>
        </div>
      </aside>
      <main class="db-picker-main">
        <div class="db-picker-top">
          <div class="db-picker-heading">
            <div class="db-picker-heading-title">{{ activeSource ? activeSource.name : t('dagWorkflows.npSelectDatabase') }}</div>
            <div v-if="activeSource && resourceKind" class="db-picker-heading-sub">{{ resourceKindLabel }}</div>
          </div>
          <button class="db-picker-close" type="button" @click="emit('update:show', false)">×</button>
        </div>
        <div v-if="activeSource && !resourceError && resourceKind" class="db-picker-toolbar">
          <n-input v-model:value="resourceKeyword" size="small" clearable :placeholder="t('dagWorkflows.npSearchResource')">
            <template #prefix>
              <svg viewBox="0 0 16 16" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.5"><circle cx="7" cy="7" r="4.5" /><path d="m10.5 10.5 3 3" /></svg>
            </template>
          </n-input>
        </div>
        <div ref="listRef" class="db-picker-list">
          <n-spin :show="loadingResources || loadingSources">
            <div v-if="!activeSource && !loadingSources" class="db-picker-empty">{{ t('dagWorkflows.npNoEnabledDataSources') }}</div>
            <div v-else-if="resourceError" class="db-picker-error">{{ resourceError }}</div>
            <div v-else-if="activeSource && !loadingResources && !resourceKind" class="db-picker-empty">
              {{ t('dagWorkflows.npDataSourceUnsupported') }}
            </div>
            <div v-else-if="activeSource && !loadingResources && !filteredResources.length" class="db-picker-empty">
              {{ t('dagWorkflows.npDataSourceResourcesEmpty') }}
            </div>
            <template v-else>
              <div v-for="resource in pagedResources" :key="resource.id" class="db-picker-row">
                <span class="db-picker-row-ico" :class="{ bucket: resourceKind === 'bucket' }">
                  <svg v-if="resourceKind === 'bucket'" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">
                    <path d="M5 7.5 12 4l7 3.5v9L12 20l-7-3.5z" />
                    <path d="M5 7.5 12 11l7-3.5M12 11v9" />
                  </svg>
                  <svg v-else viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">
                    <ellipse cx="12" cy="6.5" rx="6.5" ry="2.6" />
                    <path d="M5.5 6.5v10c0 1.4 2.9 2.6 6.5 2.6s6.5-1.2 6.5-2.6v-10" />
                    <path d="M5.5 11.5c0 1.4 2.9 2.6 6.5 2.6s6.5-1.2 6.5-2.6" />
                  </svg>
                </span>
                <div class="db-picker-row-copy">
                  <div class="db-picker-row-title">{{ resource.name }}</div>
                  <div class="db-picker-row-desc">{{ resource.description || activeSource?.providerLabel || activeSource?.provider }}</div>
                </div>
                <button class="db-picker-add" type="button" @click="addResource(resource)">{{ t('dagWorkflows.npAdd') }}</button>
              </div>
              <div v-if="filteredResources.length > RESOURCE_PAGE_SIZE" class="db-picker-pagination">
                <n-pagination
                  :page="currentPage"
                  :page-size="RESOURCE_PAGE_SIZE"
                  :item-count="filteredResources.length"
                  :page-slot="7"
                  show-quick-jumper
                  @update:page="onPageChange"
                />
              </div>
            </template>
          </n-spin>
        </div>
      </main>
    </div>
  </n-modal>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { t } from '@/composables/i18n';
import {
  fetchDataSources,
  fetchDataSourceResources,
  type DataSourceItem,
  type DataSourceResource,
  type DataSourceResourceKind,
} from '@/api/data-sources';
import DataSourceIcon from '@/components/settings/DataSourceIcon.vue';
import type { DatabasePickerSelection } from './types';

const props = defineProps<{ show: boolean }>();
const emit = defineEmits<{
  (event: 'update:show', value: boolean): void;
  (event: 'select', resource: DatabasePickerSelection): void;
}>();

const sourceKeyword = ref('');
const sources = ref<DataSourceItem[]>([]);
const loadingSources = ref(false);
const sourceError = ref('');
const activeSourceId = ref('');
const resourceKeyword = ref('');
const resources = ref<DataSourceResource[]>([]);
const resourceKind = ref<DataSourceResourceKind>('');
const loadingResources = ref(false);
const resourceError = ref('');
const listRef = ref<HTMLElement | null>(null);
const currentPage = ref(1);
const RESOURCE_PAGE_SIZE = 100;
let sourceRequestToken = 0;
let resourceRequestToken = 0;

const enabledSources = computed(() => sources.value.filter((item) => item.enabled));
const filteredSources = computed(() => {
  const key = sourceKeyword.value.trim().toLowerCase();
  if (!key) return enabledSources.value;
  return enabledSources.value.filter((item) => `${item.name} ${item.providerLabel || ''} ${item.provider}`.toLowerCase().includes(key));
});
const activeSource = computed(() => enabledSources.value.find((item) => item.id === activeSourceId.value) || null);
const filteredResources = computed(() => {
  const key = resourceKeyword.value.trim().toLowerCase();
  if (!key) return resources.value;
  return resources.value.filter((item) => `${item.name} ${item.description || ''}`.toLowerCase().includes(key));
});
const pageCount = computed(() => Math.max(1, Math.ceil(filteredResources.value.length / RESOURCE_PAGE_SIZE)));
const pagedResources = computed(() => {
  const start = (currentPage.value - 1) * RESOURCE_PAGE_SIZE;
  return filteredResources.value.slice(start, start + RESOURCE_PAGE_SIZE);
});
const resourceKindLabel = computed(() => {
  if (resourceKind.value === 'bucket') return t('dagWorkflows.npDataBucket');
  if (resourceKind.value === 'table') return t('dagWorkflows.npDataTable');
  return '';
});

function errorMessage(error: unknown, fallback: string): string {
  const detail = (error as { response?: { data?: { detail?: unknown; message?: unknown } } })?.response?.data?.detail
    ?? (error as { response?: { data?: { message?: unknown } } })?.response?.data?.message;
  if (typeof detail === 'string' && detail.trim()) return detail;
  if (error instanceof Error && error.message) return error.message;
  return fallback;
}

async function loadResources(source: DataSourceItem) {
  activeSourceId.value = source.id;
  resourceKeyword.value = '';
  currentPage.value = 1;
  resources.value = [];
  resourceKind.value = '';
  resourceError.value = '';
  const token = ++resourceRequestToken;
  loadingResources.value = true;
  try {
    const result = await fetchDataSourceResources(source.id);
    if (token !== resourceRequestToken) return;
    resourceKind.value = result.kind;
    resources.value = result.items;
  } catch (error) {
    if (token !== resourceRequestToken) return;
    resourceError.value = errorMessage(error, t('dagWorkflows.npDataResourcesLoadFailed'));
  } finally {
    if (token === resourceRequestToken) loadingResources.value = false;
  }
}

function selectSource(source: DataSourceItem) {
  if (activeSourceId.value === source.id && !resourceError.value) return;
  void loadResources(source);
}

async function loadSources() {
  sourceKeyword.value = '';
  currentPage.value = 1;
  resources.value = [];
  resourceKind.value = '';
  resourceError.value = '';
  resourceKeyword.value = '';
  resourceRequestToken += 1;
  loadingResources.value = false;
  const token = ++sourceRequestToken;
  loadingSources.value = true;
  sourceError.value = '';
  try {
    const items = await fetchDataSources();
    if (token !== sourceRequestToken) return;
    sources.value = Array.isArray(items) ? items : [];
    const enabled = sources.value.filter((item) => item.enabled);
    const previous = enabled.find((item) => item.id === activeSourceId.value);
    const next = previous || enabled[0];
    if (next) {
      void loadResources(next);
    } else {
      activeSourceId.value = '';
      loadingResources.value = false;
    }
  } catch (error) {
    if (token !== sourceRequestToken) return;
    sources.value = [];
    activeSourceId.value = '';
    sourceError.value = errorMessage(error, t('dagWorkflows.npDataSourcesLoadFailed'));
  } finally {
    if (token === sourceRequestToken) loadingSources.value = false;
  }
}

function onPageChange(page: number) {
  currentPage.value = Math.min(Math.max(1, page), pageCount.value);
  if (listRef.value) listRef.value.scrollTop = 0;
}

function addResource(resource: DataSourceResource) {
  const source = activeSource.value;
  if (!source) return;
  emit('select', {
    id: resource.id,
    name: resource.name,
    description: resource.description || '',
    kind: resourceKind.value,
    dataSourceId: source.id,
    dataSourceName: source.name,
    provider: source.provider,
  });
  emit('update:show', false);
}

watch(resourceKeyword, () => {
  currentPage.value = 1;
});

watch(pageCount, (count) => {
  if (currentPage.value > count) currentPage.value = count;
});

watch(
  () => props.show,
  (show) => {
    if (show) void loadSources();
  },
);
</script>

<style scoped>
.db-picker-modal {
  display: flex;
  width: min(1132px, calc(100vw - 32px));
  height: min(789px, calc(100vh - 32px));
  overflow: hidden;
  border-radius: 6px;
  background: #fff;
  box-shadow: 0 18px 60px rgba(6, 7, 9, 0.18);
}
.db-picker-side {
  flex: 0 0 240px;
  width: 240px;
  padding: 20px 16px;
  border-right: 1px solid #eceef2;
  background: #f7f8fa;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}
.db-picker-side-title {
  margin-bottom: 16px;
  color: #1d2129;
  font-size: 17px;
  font-weight: 600;
}
.db-picker-search {
  margin-bottom: 12px;
}
.db-picker-source-list {
  flex: 1;
  min-height: 0;
  overflow: auto;
}
.db-picker-side-empty {
  padding: 24px 8px;
  color: #86909c;
  font-size: 12px;
  line-height: 18px;
  text-align: center;
}
.db-picker-source {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  min-height: 48px;
  padding: 6px 10px;
  margin-bottom: 4px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: #1d2129;
  font-size: 13px;
  text-align: left;
  cursor: pointer;
}
.db-picker-source:hover {
  background: #eceef2;
}
.db-picker-source.active {
  background: #e9ebef;
  font-weight: 500;
}
.db-picker-source-ico {
  display: inline-grid;
  place-items: center;
  flex: 0 0 auto;
  width: 24px;
  height: 24px;
  border-radius: 5px;
  background: #fff;
  overflow: hidden;
}
.db-picker-source-copy {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.db-picker-source-name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.db-picker-source-provider {
  color: #86909c;
  font-size: 11px;
  font-weight: 400;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.db-picker-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  background: #fbfbfc;
}
.db-picker-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  min-height: 62px;
  padding: 0 24px;
}
.db-picker-heading {
  min-width: 0;
}
.db-picker-heading-title {
  color: #1d2129;
  font-size: 15px;
  font-weight: 600;
  line-height: 22px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.db-picker-heading-sub {
  color: #86909c;
  font-size: 12px;
  line-height: 18px;
}
.db-picker-toolbar {
  padding: 0 24px 12px;
}
.db-picker-close {
  width: 28px;
  height: 28px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: #1d2129;
  font-size: 20px;
  line-height: 1;
  cursor: pointer;
}
.db-picker-close:hover {
  background: #eceef2;
}
.db-picker-list {
  flex: 1;
  overflow: auto;
  padding: 0 24px;
}
.db-picker-empty,
.db-picker-error {
  padding: 48px 12px;
  color: #86909c;
  font-size: 13px;
  line-height: 20px;
  text-align: center;
}
.db-picker-error {
  color: #d54941;
}
.db-picker-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px 0;
  border-top: 1px solid #e5e6eb;
}
.db-picker-row-ico {
  display: inline-grid;
  place-items: center;
  flex: 0 0 auto;
  width: 34px;
  height: 34px;
  border-radius: 8px;
  background: #ffb020;
  color: #fff;
}
.db-picker-row-ico.bucket {
  background: #4e40e5;
}
.db-picker-row-copy {
  flex: 1;
  min-width: 0;
}
.db-picker-row-title {
  color: #1d2129;
  font-size: 14px;
  font-weight: 500;
  line-height: 20px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.db-picker-row-desc {
  margin-top: 2px;
  color: #86909c;
  font-size: 12px;
  line-height: 18px;
}
.db-picker-add {
  flex: 0 0 auto;
  width: 84px;
  height: 34px;
  border: 1px solid #e5e6eb;
  border-radius: 6px;
  background: #f7f8fa;
  color: #1d2129;
  font-size: 13px;
  cursor: pointer;
}
.db-picker-add:hover {
  background: #eef0ff;
  border-color: #c7cbff;
  color: #4e40e5;
}
.db-picker-pagination {
  display: flex;
  justify-content: center;
  padding: 16px 0 24px;
}
</style>
