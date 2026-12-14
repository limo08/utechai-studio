<template>
  <div class="page-stack dag-page">
    <div class="metrics-row">
      <n-card v-for="item in metricCards" :key="item.key" class="metric-card" :bordered="false" size="small">
        <div class="metric-main">
          <span class="metric-icon" :class="`metric-icon-${item.key}`">{{ item.icon }}</span>
          <div class="metric-body">
            <div class="metric-label">{{ item.label }}</div>
            <div class="metric-value">{{ item.value }}</div>
          </div>
        </div>
        <div class="metric-note">{{ item.note }}</div>
      </n-card>
    </div>

    <n-card class="list-card shell-card" :bordered="false" size="large">
      <div class="list-filter-row">
        <div class="filter-toolbar">
          <n-space align="center" :size="10" class="filter-left">
            <n-input
              v-model:value="keyword"
              clearable
              :placeholder="t('dagWorkflows.search')"
              class="keyword-input"
            />
            <n-select
              v-model:value="statusFilter"
              clearable
              :options="statusOptions"
              :placeholder="t('dagWorkflows.allStatuses')"
              style="width: 150px"
            />
          </n-space>
          <n-space :size="10" class="filter-right">
            <n-button secondary :loading="importing" :title="t('dagWorkflows.importFlowHint')" @click="triggerImport">{{ t('dagWorkflows.importFlow') }}</n-button>
            <n-button secondary :loading="loading" @click="reload">{{ t('dagWorkflows.refresh') }}</n-button>
            <n-button type="primary" strong @click="showCreate = true">{{ t('dagWorkflows.new') }}</n-button>
          </n-space>
        </div>
      </div>

      <div class="list-body">
        <n-spin :show="loading">
          <div v-if="filtered.length" class="workflow-grid">
            <article
              v-for="row in filtered"
              :key="row.id"
              class="workflow-card"
              role="button"
              tabindex="0"
              @click="edit(row)"
              @keydown.enter="edit(row)"
            >
              <div class="card-head">
                <n-space align="center" :size="6">
                  <n-tag size="small" :bordered="false" :type="statusType(row.status)">
                    {{ statusLabel(row.status) }}
                  </n-tag>
                  <n-tag v-if="row.hasDraft" size="small" :bordered="false" type="warning">
                    {{ t('dagWorkflows.hasDraft') }}
                  </n-tag>
                </n-space>
                <span class="version-badge">v{{ row.version }}</span>
              </div>

              <div class="card-title">{{ row.name }}</div>
              <div class="card-desc">{{ row.description || row.whenToUse || '—' }}</div>

              <div class="tag-row">
                <code class="tool-chip">{{ row.toolName || `dagflow_${row.slug}` }}</code>
                <n-tag v-if="row.timeoutMs" size="small" :bordered="false" class="meta-tag">
                  {{ Math.round(row.timeoutMs / 1000) }}s
                </n-tag>
              </div>

              <div class="card-footrow">
                <span class="card-footnote">
                  {{ t('dagWorkflows.updatedAt') }} {{ dateText(row.updatedAt) }}
                </span>
                <div class="card-actions" @click.stop @keydown.enter.stop>
                  <n-button size="small" quaternary @click="edit(row)">
                    {{ t('dagWorkflows.edit') }}
                  </n-button>
                  <n-button
                    size="small"
                    quaternary
                    :title="t('dagWorkflows.exportFlow')"
                    :disabled="!row.editorGraph && !row.graph"
                    @click="exportFlow(row)"
                  >
                    <template #icon>
                      <svg class="export-icon" viewBox="0 0 24 24" aria-hidden="true">
                        <path d="M12 20V8M7 13l5-5 5 5M4 4h16" />
                      </svg>
                    </template>
                  </n-button>
                  <n-button
                    v-if="row.status === 'draft' || row.hasDraft"
                    size="small"
                    type="primary"
                    secondary
                    @click="publish(row)"
                  >
                    {{ t('dagWorkflows.publish') }}
                  </n-button>
                  <n-button
                    v-if="row.status === 'published'"
                    size="small"
                    secondary
                    @click="disable(row)"
                  >
                    {{ t('dagWorkflows.disable') }}
                  </n-button>
                  <n-button
                    v-if="row.status === 'disabled'"
                    size="small"
                    secondary
                    @click="enable(row)"
                  >
                    {{ t('dagWorkflows.enable') }}
                  </n-button>
                  <n-button
                    v-if="row.status !== 'published'"
                    size="small"
                    quaternary
                    type="error"
                    @click="remove(row)"
                  >
                    {{ t('dagWorkflows.delete') }}
                  </n-button>
                </div>
              </div>
            </article>
          </div>

          <div v-else class="empty-shell">
            <div class="empty-visual">
              <span>DAG</span>
              <span>LLM</span>
              <span>TOOL</span>
            </div>
            <div class="empty-title">{{ t('dagWorkflows.empty') }}</div>
            <div class="empty-desc">{{ t('dagWorkflows.emptyDesc') }}</div>
            <n-space justify="center">
              <n-button type="primary" @click="showCreate = true">{{ t('dagWorkflows.new') }}</n-button>
              <n-button secondary :loading="importing" :title="t('dagWorkflows.importFlowHint')" @click="triggerImport">{{ t('dagWorkflows.importFlow') }}</n-button>
              <n-button secondary @click="reload">{{ t('dagWorkflows.refresh') }}</n-button>
            </n-space>
          </div>
        </n-spin>
      </div>
    </n-card>

    <n-modal
      v-model:show="showCreate"
      preset="card"
      :title="t('dagWorkflows.createTitle')"
      style="width: min(620px, calc(100vw - 32px))"
    >
      <n-form label-placement="top">
        <n-alert type="info" :bordered="false" class="create-hint">{{ t('dagWorkflows.createHint') }}</n-alert>
        <n-form-item :label="t('dagWorkflows.name')" required>
          <n-input v-model:value="draft.name" maxlength="120" show-count />
        </n-form-item>
        <n-form-item :label="t('dagWorkflows.description')">
          <n-input v-model:value="draft.description" type="textarea" :autosize="{ minRows: 2, maxRows: 4 }" />
        </n-form-item>
        <n-form-item :label="t('dagWorkflows.whenToUse')">
          <n-input v-model:value="draft.whenToUse" type="textarea" :autosize="{ minRows: 2, maxRows: 4 }" />
        </n-form-item>
        <n-form-item :label="t('dagWorkflows.timeout')">
          <n-input-number v-model:value="draft.timeoutMs" :min="1000" :max="1800000" :step="30000" class="full" />
        </n-form-item>
      </n-form>
      <template #footer>
        <n-space justify="end">
          <n-button @click="showCreate = false">{{ t('dagWorkflows.cancel') }}</n-button>
          <n-button
            type="primary"
            :loading="creating"
            :disabled="!draft.name.trim()"
            @click="create"
          >
            {{ t('dagWorkflows.create') }}
          </n-button>
        </n-space>
      </template>
    </n-modal>

    <input
      ref="importInputRef"
      class="import-file-input"
      type="file"
      accept="application/json,.json,.zip,application/zip,application/x-zip-compressed,.yml,.yaml,application/yaml,text/yaml,text/x-yaml"
      @change="onImportFile"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useDialog, useMessage } from 'naive-ui'
import { t } from '@/composables/i18n'
import {
  createDagWorkflow,
  deleteDagWorkflow,
  disableDagWorkflow,
  enableDagWorkflow,
  listDagWorkflows,
  publishDagWorkflow,
  type DagWorkflow,
} from '@/api/dag-workflows'
import {
  buildDagFlowFile,
  downloadTextFile,
  flowNameFromPath,
  loadStoredPositions,
  safeDagFlowFileName,
  saveStoredPositions,
  type ParsedDagFlow,
} from './dagFlowFile'
import { MAX_IMPORT_FLOWS, parseWorkflowFileBytes } from './workflowFileImport'

const router = useRouter()
const message = useMessage()
const dialog = useDialog()
const loading = ref(false)
const creating = ref(false)
const importing = ref(false)
const keyword = ref('')
const statusFilter = ref<DagWorkflow['status'] | null>(null)
const rows = ref<DagWorkflow[]>([])
const showCreate = ref(false)
const importInputRef = ref<HTMLInputElement | null>(null)
const draft = reactive({ name: '', description: '', whenToUse: '', timeoutMs: 300000 })

const statusOptions = computed(() => [
  { label: t('dagWorkflows.statusDraft'), value: 'draft' },
  { label: t('dagWorkflows.statusPublished'), value: 'published' },
  { label: t('dagWorkflows.statusDisabled'), value: 'disabled' },
])

const filtered = computed(() => {
  const text = keyword.value.trim().toLowerCase()
  return rows.value.filter((row) => {
    if (statusFilter.value && row.status !== statusFilter.value) return false
    if (!text) return true
    return [row.name, row.description, row.whenToUse, row.slug, row.toolName]
      .some((value) => String(value || '').toLowerCase().includes(text))
  })
})

const metricCards = computed(() => {
  const total = rows.value.length
  const published = rows.value.filter((row) => row.status === 'published').length
  const draftCount = rows.value.filter((row) => row.status === 'draft' || row.hasDraft).length
  const disabled = rows.value.filter((row) => row.status === 'disabled').length
  return [
    {
      key: 'total',
      icon: '∑',
      label: t('dagWorkflows.metricTotal'),
      value: total,
      note: t('dagWorkflows.metricTotalNote'),
    },
    {
      key: 'published',
      icon: '✓',
      label: t('dagWorkflows.metricPublished'),
      value: published,
      note: total
        ? t('dagWorkflows.metricPublishedNote', { count: Math.round((published / total) * 100) })
        : t('dagWorkflows.metricPublishedEmpty'),
    },
    {
      key: 'draft',
      icon: '✎',
      label: t('dagWorkflows.metricDraft'),
      value: draftCount,
      note: t('dagWorkflows.metricDraftNote'),
    },
    {
      key: 'disabled',
      icon: '■',
      label: t('dagWorkflows.metricDisabled'),
      value: disabled,
      note: t('dagWorkflows.metricDisabledNote'),
    },
  ]
})

function statusLabel(status: DagWorkflow['status']): string {
  return t(status === 'published' ? 'dagWorkflows.statusPublished'
    : status === 'disabled' ? 'dagWorkflows.statusDisabled' : 'dagWorkflows.statusDraft')
}

function statusType(status: DagWorkflow['status']) {
  return status === 'published' ? 'success' : status === 'disabled' ? 'default' : 'warning'
}

function dateText(value: string | null): string {
  if (!value) return '—'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '—' : date.toLocaleString()
}

function errorText(error: unknown): string {
  const detail = (error as any)?.response?.data?.detail
  return typeof detail === 'string' && detail ? detail : t('dagWorkflows.actionFailed')
}

async function reload() {
  loading.value = true
  try { rows.value = await listDagWorkflows() }
  catch (error) { message.error(errorText(error) || t('dagWorkflows.loadFailed')) }
  finally { loading.value = false }
}

async function create() {
  if (!draft.name.trim()) return
  creating.value = true
  try {
    const created = await createDagWorkflow({
      name: draft.name.trim(),
      description: draft.description,
      whenToUse: draft.whenToUse,
      timeoutMs: draft.timeoutMs,
    })
    showCreate.value = false
    draft.name = ''
    draft.description = ''
    draft.whenToUse = ''
    await router.push(`/dag-workflows/${created.id}/edit`)
  } catch (error) { message.error(errorText(error) || t('dagWorkflows.createFailed')) }
  finally { creating.value = false }
}

function edit(row: DagWorkflow) { router.push(`/dag-workflows/${row.id}/edit`) }

function triggerImport() {
  const input = importInputRef.value
  if (!input) return
  input.value = ''
  input.click()
}

async function readImportFlows(file: File): Promise<ParsedDagFlow[]> {
  const bytes = new Uint8Array(await file.arrayBuffer())
  return parseWorkflowFileBytes(bytes, flowNameFromPath(file.name))
}

async function onImportFile(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) return
  importing.value = true
  try {
    let flows: ParsedDagFlow[] = []
    try {
      flows = await readImportFlows(file)
    } catch {
      flows = []
    }
    if (!flows.length) {
      message.error(t('dagWorkflows.importInvalid'))
      return
    }
    const fileBase = flowNameFromPath(file.name)
    const createdIds: string[] = []
    let failed = 0
    let lastError: unknown = null
    for (const flow of flows.slice(0, MAX_IMPORT_FLOWS)) {
      const name = (flow.name || fileBase).trim().slice(0, 120)
      if (!name) {
        failed += 1
        continue
      }
      try {
        const created = await createDagWorkflow({
          name,
          description: flow.description,
          whenToUse: flow.whenToUse,
          timeoutMs: flow.timeoutMs,
          graph: flow.graph,
        })
        if (Object.keys(flow.positions).length) {
          saveStoredPositions(created.id, flow.positions)
        }
        createdIds.push(created.id)
      } catch (error) {
        failed += 1
        lastError = error
      }
    }
    if (!createdIds.length) {
      message.error(errorText(lastError) || t('dagWorkflows.importInvalid'))
      return
    }
    if (failed) {
      message.warning(t('dagWorkflows.importPartial', { ok: createdIds.length, failed }))
    }
    if (createdIds.length === 1) {
      message.success(t('dagWorkflows.imported'))
      await router.push(`/dag-workflows/${createdIds[0]}/edit`)
      return
    }
    message.success(t('dagWorkflows.importedCount', { count: createdIds.length }))
    await reload()
  } finally {
    importing.value = false
  }
}

function exportFlow(row: DagWorkflow) {
  const graph = row.editorGraph || row.graph
  if (!graph) {
    message.error(t('dagWorkflows.exportEmpty'))
    return
  }
  try {
    const content = buildDagFlowFile({
      name: row.name,
      description: row.description,
      whenToUse: row.whenToUse,
      timeoutMs: row.timeoutMs,
      graph,
      positions: loadStoredPositions(row.id),
    })
    downloadTextFile(safeDagFlowFileName(row.name), content)
    message.success(t('dagWorkflows.exported'))
  } catch (error) {
    message.error(errorText(error) || t('dagWorkflows.actionFailed'))
  }
}

async function publish(row: DagWorkflow) {
  try { await publishDagWorkflow(row.id); message.success(t('dagWorkflows.published')); await reload() }
  catch (error) { message.error(errorText(error)) }
}

async function disable(row: DagWorkflow) {
  try { await disableDagWorkflow(row.id); message.success(t('dagWorkflows.disabled')); await reload() }
  catch (error) { message.error(errorText(error)) }
}

async function enable(row: DagWorkflow) {
  try { await enableDagWorkflow(row.id); message.success(t('dagWorkflows.enabled')); await reload() }
  catch (error) { message.error(errorText(error)) }
}

function remove(row: DagWorkflow) {
  dialog.warning({
    title: t('dagWorkflows.delete'),
    content: t('dagWorkflows.deleteConfirm', { name: row.name }),
    positiveText: t('dagWorkflows.delete'),
    negativeText: t('dagWorkflows.cancel'),
    onPositiveClick: async () => {
      try { await deleteDagWorkflow(row.id); message.success(t('dagWorkflows.deleted')); await reload() }
      catch (error) { message.error(errorText(error)) }
    },
  })
}

onMounted(reload)
</script>

<style scoped>
.dag-page {
  height: calc(100vh - 92px);
  min-height: 0;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.shell-card {
  border-radius: 14px;
  border: 1px solid #e6ebf5;
  background: #fff;
  box-shadow: 0 6px 20px rgba(16, 38, 84, 0.05);
}

.metrics-row {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  padding: 12px;
}

.metric-card,
.list-card {
  border-radius: 8px;
}

.list-card {
  width: calc(100% - 24px);
  margin: -16px 12px 0;
  flex: 1;
  min-height: 0;
  overflow: hidden;
}

.list-card :deep(.n-card__content) {
  height: 100%;
  display: flex;
  flex-direction: column;
}

.metric-card {
  border: 1px solid #e6ebf5;
  background: #fff;
  box-shadow: 0 4px 12px rgba(29, 54, 110, 0.04);
}

.metric-main {
  display: flex;
  align-items: flex-start;
  gap: 12px;
}

.metric-body {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.metric-icon {
  width: 44px;
  height: 44px;
  border-radius: 50%;
  display: grid;
  place-items: center;
  font-size: 18px;
  font-weight: 700;
}

.metric-icon-total {
  color: #2d63ff;
  background: #eaf0ff;
}

.metric-icon-published {
  color: #0f9964;
  background: #e8f8ef;
}

.metric-icon-draft {
  color: #d9860a;
  background: #fff2df;
}

.metric-icon-disabled {
  color: #7456e0;
  background: #f0ebff;
}

.metric-label {
  color: #606f8a;
  font-size: 12px;
  line-height: 1.3;
}

.metric-value {
  color: #0f1f45;
  font-size: 24px;
  font-weight: 600;
  line-height: 1.1;
}

.metric-note {
  margin-top: 6px;
  color: #708099;
  font-size: 12px;
}

.list-filter-row {
  padding: 0 44px 12px;
  margin: 0 -44px 12px;
  border-bottom: 1px solid #edf1f7;
}

.filter-toolbar {
  align-items: center;
  display: flex;
  justify-content: space-between;
  gap: 14px;
}

.filter-left {
  flex-wrap: wrap;
}

.filter-right {
  flex-wrap: wrap;
}

.keyword-input {
  width: 360px;
}

.list-body {
  flex: 1;
  min-height: 0;
  overflow: auto;
}

.workflow-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: 12px;
}

.workflow-card {
  min-height: 208px;
  padding: 14px;
  border: 1px solid rgba(28, 45, 82, 0.08);
  border-radius: 8px;
  background: #fff;
  box-shadow:
    0 8px 18px rgba(15, 31, 69, 0.06),
    0 1px 2px rgba(15, 31, 69, 0.04);
  display: flex;
  flex-direction: column;
  gap: 10px;
  cursor: pointer;
  outline: none;
  transition:
    border-color 0.2s ease,
    box-shadow 0.2s ease,
    transform 0.2s ease;
}

.workflow-card:hover,
.workflow-card:focus-visible {
  border-color: rgba(54, 106, 255, 0.36);
  box-shadow:
    0 14px 34px rgba(33, 58, 126, 0.14),
    0 4px 10px rgba(33, 58, 126, 0.08);
  transform: translateY(-2px);
}

.card-head,
.card-footrow {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.version-badge {
  flex: 0 0 auto;
  padding: 2px 8px;
  border-radius: 999px;
  background: #f1f5f9;
  color: #5f6f85;
  font-size: 12px;
  font-weight: 600;
}

.card-title {
  color: #17233d;
  font-size: 16px;
  font-weight: 800;
}

.card-desc {
  color: #5f6f85;
  font-size: 13px;
  line-height: 1.55;
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 3;
  overflow: hidden;
}

.tag-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  min-height: 24px;
}

.tool-chip {
  padding: 2px 8px;
  border-radius: 6px;
  background: #f4f7ff;
  color: #366aff;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 12px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 100%;
}

.meta-tag {
  background: #f1f5f9;
  color: #5f6f85;
}

.card-footrow {
  margin-top: auto;
  min-height: 28px;
}

.card-footnote {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: #7a8797;
  font-size: 12px;
}

.card-actions {
  display: inline-flex;
  flex: 0 0 auto;
  align-items: center;
  gap: 6px;
  margin-left: auto;
}

.empty-shell {
  min-height: 320px;
  border: 1px dashed #d8e2f2;
  border-radius: 12px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 12px;
  text-align: center;
  background: linear-gradient(180deg, #fbfdff, #fff);
}

.empty-visual {
  display: flex;
  gap: 8px;
}

.empty-visual span {
  width: 54px;
  height: 36px;
  border-radius: 10px;
  border: 1px solid #d8e2f2;
  background: #fff;
  color: #2d63ff;
  display: grid;
  place-items: center;
  font-weight: 700;
  font-size: 12px;
}

.empty-title {
  color: #101c3d;
  font-size: 24px;
  line-height: 1.2;
  font-weight: 800;
}

.empty-desc {
  color: #65748c;
  font-size: 14px;
}

.create-hint {
  margin-bottom: 16px;
}

.import-file-input {
  display: none;
}

.export-icon {
  width: 16px;
  height: 16px;
  fill: none;
  stroke: currentColor;
  stroke-width: 2;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.full {
  width: 100%;
}

@media (max-width: 1200px) {
  .metrics-row,
  .workflow-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 768px) {
  .dag-page {
    height: auto;
  }

  .metrics-row,
  .workflow-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .list-card {
    margin-top: 0;
    width: 100%;
  }

  .filter-toolbar {
    flex-direction: column;
    align-items: stretch;
  }

  .keyword-input {
    width: 100%;
  }

  .card-actions {
    flex-wrap: wrap;
    justify-content: flex-end;
  }
}
</style>
