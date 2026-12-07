<template>
  <div class="workflow-page">
    <header class="page-head">
      <div>
        <h1>{{ t('workflows.title') }}</h1>
        <p>{{ t('workflows.subtitle') }}</p>
      </div>
      <n-space>
        <n-button :loading="loading" @click="loadDefinitions">{{ t('workflows.refresh') }}</n-button>
        <n-button type="primary" @click="createDraft">{{ t('workflows.new') }}</n-button>
      </n-space>
    </header>

    <div class="studio-grid">
      <aside class="definition-column">
        <div class="column-head">
          <span>{{ t('workflows.definitions') }}</span>
          <n-tag size="small" round>{{ definitions.length }}</n-tag>
        </div>
        <n-input v-model:value="keyword" clearable :placeholder="t('workflows.search')" size="small" />
        <div class="definition-list">
          <button
            v-for="item in filteredDefinitions"
            :key="item.id"
            type="button"
            class="definition-item"
            :class="{ active: item.id === selectedId }"
            @click="selectDefinition(item.id)"
          >
            <span class="definition-name">{{ item.name }}</span>
            <span class="definition-meta">
              {{ t('workflows.stageCount', { count: item.graph?.stages?.length || 0 }) }}
              <template v-if="item.graphStale"> · {{ t('workflows.script') }}</template>
            </span>
            <span v-if="item.description" class="definition-desc">{{ item.description }}</span>
          </button>
          <n-empty v-if="filteredDefinitions.length === 0 && !loading" :description="t('workflows.emptyDefinitions')" size="small" />
        </div>
      </aside>

      <section v-if="draft" class="editor-area">
        <n-card size="small" class="editor-card">
          <div class="editor-head">
            <div class="editor-title">{{ isNew ? t('workflows.new') : draft.name || t('workflows.untitled') }}</div>
            <n-space>
              <n-button v-if="!isNew" size="small" @click="duplicateDefinition">{{ t('workflows.duplicate') }}</n-button>
              <n-button v-if="!isNew" size="small" type="error" secondary @click="removeDefinition">{{ t('workflows.delete') }}</n-button>
              <n-button size="small" type="primary" :loading="saving" @click="saveDefinition">{{ t('workflows.save') }}</n-button>
            </n-space>
          </div>

          <div class="meta-grid">
            <n-input v-model:value="draft.name" :placeholder="t('workflows.name')" />
            <n-input v-model:value="draft.description" :placeholder="t('workflows.description')" />
            <n-input v-model:value="draft.whenToUse" :placeholder="t('workflows.whenToUse')" />
          </div>

          <n-tabs v-model:value="activeTab" type="line" animated>
            <n-tab-pane name="visual" :tab="t('workflows.visual')">
              <n-alert v-if="draft.graphStale" type="warning" :bordered="false" class="stale-alert">
                <div>{{ t('workflows.graphStale') }}</div>
                <div class="stale-help">{{ t('workflows.graphStaleHelp') }}</div>
                <n-button size="tiny" type="warning" secondary @click="resetGraphFromScript">
                  {{ t('workflows.useVisual') }}
                </n-button>
              </n-alert>
              <WorkflowStageEditor
                :stages="draft.graph?.stages || []"
                @update:stages="updateStages"
              />
              <div class="result-row">
                <span>{{ t('workflows.resultMode') }}</span>
                <n-select v-model:value="resultMode" :options="resultOptions" size="small" class="result-select" />
              </div>
              <div class="preview-block">
                <div class="preview-title">{{ t('workflows.compilePreview') }}</div>
                <pre class="preview-code">{{ compiledScript }}</pre>
              </div>
            </n-tab-pane>

            <n-tab-pane name="script" :tab="t('workflows.script')">
              <div class="script-help">{{ t('workflows.scriptModeHelp') }}</div>
              <div class="script-editor">
                <PythonCodeEditor v-model="draft.script" language="javascript" :placeholder="t('workflows.script')" />
              </div>
            </n-tab-pane>
          </n-tabs>
        </n-card>

        <n-card size="small" class="run-card">
          <WorkflowRunPanel
            :definition="selectedDefinition"
            :disabled-reason="runDisabledReason"
          />
        </n-card>
      </section>

      <section v-else class="empty-area">
        <n-empty :description="t('workflows.noDefinition')" />
      </section>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useDialog, useMessage } from 'naive-ui'
import { t } from '@/composables/i18n'
import {
  createWorkflowDefinition,
  deleteWorkflowDefinition,
  listWorkflowDefinitions,
  updateWorkflowDefinition,
  type WorkflowDefinition,
  type WorkflowDefinitionInput,
  type WorkflowGraph,
  type WorkflowStage,
} from '@/api/dsh-workflows'
import { compileWorkflowGraph, workflowStageProblems } from './workflowCompiler'
import WorkflowStageEditor from './WorkflowStageEditor.vue'
import WorkflowRunPanel from './WorkflowRunPanel.vue'
import PythonCodeEditor from '@/components/PythonCodeEditor.vue'

const message = useMessage()
const dialog = useDialog()

const definitions = ref<WorkflowDefinition[]>([])
const selectedId = ref<string | null>(null)
const draft = ref<WorkflowDefinition | null>(null)
const keyword = ref('')
const loading = ref(false)
const saving = ref(false)
const activeTab = ref<'visual' | 'script'>('visual')
const baseline = ref('')

const filteredDefinitions = computed(() => {
  const needle = keyword.value.trim().toLowerCase()
  if (!needle) return definitions.value
  return definitions.value.filter((item) =>
    `${item.name} ${item.description}`.toLowerCase().includes(needle))
})

const selectedDefinition = computed(() =>
  definitions.value.find((item) => item.id === selectedId.value) || null)

const isNew = computed(() => Boolean(draft.value) && !selectedId.value)

const compiledScript = computed(() => compileWorkflowGraph(
  draft.value?.graph,
  {
    name: draft.value?.name || '',
    description: draft.value?.description || '',
    whenToUse: draft.value?.whenToUse || '',
  },
))

const graphProblems = computed(() => {
  const stages = draft.value?.graph?.stages ?? []
  return stages.flatMap((stage) => workflowStageProblems(stage))
})

const dirty = computed(() => Boolean(draft.value) && signature(draft.value) !== baseline.value)

const runDisabledReason = computed(() => {
  if (!selectedId.value) return t('workflows.saveFirst')
  if (dirty.value) return t('workflows.unsavedChanges')
  // Script-mode definitions are expected to diverge from the visual compiler;
  // only a stale visual graph is unsafe to run as authored.
  if (selectedDefinition.value?.graphStale && selectedDefinition.value.mode === 'visual') {
    return t('workflows.graphStale')
  }
  return ''
})

const resultOptions = computed(() => [
  { label: t('workflows.resultObject'), value: 'object' },
  { label: t('workflows.resultArray'), value: 'array' },
  { label: t('workflows.resultLast'), value: 'last' },
])

const resultMode = computed({
  get: () => draft.value?.graph?.result?.mode || 'object',
  set: (value: 'object' | 'array' | 'last') => {
    if (!draft.value) return
    const graph = ensureGraph(draft.value)
    draft.value.graph = { ...graph, result: { mode: value } }
  },
})

function ensureGraph(definition: WorkflowDefinition): WorkflowGraph {
  return definition.graph || {
    version: 1,
    stages: [newStage()],
    result: { mode: 'object' },
  }
}

function newStage(): WorkflowStage {
  return {
    id: `stage_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`,
    kind: 'agent',
    title: '',
    detail: '',
    runIf: '',
    prompt: '',
    fallbackPrompt: '',
    agents: [],
  }
}

function signature(value: WorkflowDefinition | null): string {
  if (!value) return ''
  return JSON.stringify({
    name: value.name,
    description: value.description,
    whenToUse: value.whenToUse,
    graph: value.graph,
    script: value.script,
    graphStale: value.graphStale,
  })
}

function setDraft(definition: WorkflowDefinition) {
  const clone = structuredClone(definition)
  clone.graph = ensureGraph(clone)
  if (!clone.script) clone.script = compileWorkflowGraph(clone.graph, clone)
  draft.value = clone
  baseline.value = signature(clone)
  // A script-mode definition must reopen on the script tab. Defaulting to the
  // visual tab would silently replace the administrator's script with the
  // compiled preview on the next save.
  activeTab.value = clone.mode === 'script' ? 'script' : 'visual'
}

function setBaseline() {
  if (!draft.value) return
  baseline.value = signature(draft.value)
}

async function loadDefinitions() {
  if (dirty.value && !window.confirm(t('workflows.discardConfirm'))) return
  loading.value = true
  try {
    definitions.value = await listWorkflowDefinitions()
    if (selectedId.value) {
      const current = definitions.value.find((item) => item.id === selectedId.value)
      if (current) setDraft(current)
      else clearSelection()
    }
  } catch (error) {
    message.error(errorText(error, t('workflows.loadError')))
  } finally {
    loading.value = false
  }
}

function selectDefinition(id: string) {
  if (dirty.value && !window.confirm(t('workflows.discardConfirm'))) return
  selectedId.value = id
  const found = definitions.value.find((item) => item.id === id)
  if (found) setDraft(found)
}

function clearSelection() {
  selectedId.value = null
  draft.value = null
  baseline.value = ''
}

function createDraft() {
  if (dirty.value && !window.confirm(t('workflows.discardConfirm'))) return
  selectedId.value = null
  draft.value = {
    id: '',
    name: '',
    description: '',
    whenToUse: '',
    mode: 'visual',
    graph: { version: 1, stages: [newStage()], result: { mode: 'object' } },
    script: '',
    graphStale: false,
    createdBy: '',
    createdAt: null,
    updatedAt: null,
  }
  draft.value.script = compileWorkflowGraph(draft.value.graph, draft.value)
  baseline.value = ''
  activeTab.value = 'visual'
}

function updateStages(stages: WorkflowStage[]) {
  if (!draft.value) return
  draft.value.graph = { ...ensureGraph(draft.value), version: 1, stages }
}

function resetGraphFromScript() {
  if (!draft.value) return
  draft.value.mode = 'visual'
  draft.value.graphStale = false
  draft.value.script = compiledScript.value
  message.success(t('workflows.compiled'))
}

function payload(): WorkflowDefinitionInput | null {
  if (!draft.value) return null
  const visual = activeTab.value === 'visual'
  const script = visual ? compiledScript.value : draft.value.script
  const graphStale = visual ? false : script !== compiledScript.value
  return {
    name: draft.value.name,
    description: draft.value.description,
    whenToUse: draft.value.whenToUse,
    mode: visual ? 'visual' : 'script',
    graph: draft.value.graph,
    script,
    graphStale,
  }
}

async function saveDefinition() {
  if (!draft.value) return
  if (!draft.value.name.trim()) {
    message.warning(t('workflows.nameRequired'))
    return
  }
  if (activeTab.value === 'visual' && graphProblems.value.length > 0) {
    message.warning(t('workflows.invalidGraph'))
    return
  }
  if (activeTab.value === 'script' && !draft.value.script.trim()) {
    message.warning(t('workflows.scriptRequired'))
    return
  }
  const data = payload()
  if (!data) return
  saving.value = true
  try {
    if (selectedId.value) {
      const updated = await updateWorkflowDefinition(selectedId.value, data)
      const index = definitions.value.findIndex((item) => item.id === updated.id)
      if (index >= 0) definitions.value[index] = updated
      selectedId.value = updated.id
      setDraft(updated)
    } else {
      const created = await createWorkflowDefinition(data)
      definitions.value = [created, ...definitions.value]
      selectedId.value = created.id
      setDraft(created)
    }
    setBaseline()
    message.success(t('workflows.saveSuccess'))
  } catch (error) {
    message.error(errorText(error, t('workflows.error')))
  } finally {
    saving.value = false
  }
}

async function duplicateDefinition() {
  const source = selectedDefinition.value
  if (!source) return
  try {
    const created = await createWorkflowDefinition({
      name: `${source.name}${t('workflows.copySuffix')}`,
      description: source.description,
      whenToUse: source.whenToUse,
      mode: source.mode,
      graph: source.graph,
      script: source.script,
      graphStale: source.graphStale,
    })
    definitions.value = [created, ...definitions.value]
    selectedId.value = created.id
    setDraft(created)
    message.success(t('workflows.saveSuccess'))
  } catch (error) {
    message.error(errorText(error, t('workflows.error')))
  }
}

function removeDefinition() {
  const target = selectedDefinition.value
  if (!target) return
  dialog.warning({
    title: t('workflows.delete'),
    content: t('workflows.deleteConfirm', { name: target.name }),
    positiveText: t('workflows.delete'),
    negativeText: t('workflows.cancel'),
    onPositiveClick: async () => {
      try {
        await deleteWorkflowDefinition(target.id)
        definitions.value = definitions.value.filter((item) => item.id !== target.id)
        clearSelection()
        message.success(t('workflows.deleteSuccess'))
      } catch (error) {
        message.error(errorText(error, t('workflows.error')))
      }
    },
  })
}

function errorText(error: unknown, fallback: string) {
  const detail = (error as any)?.response?.data?.detail
  return typeof detail === 'string' ? detail : (error as Error)?.message || fallback
}

onMounted(() => { void loadDefinitions() })
</script>

<style scoped>
.workflow-page { display: flex; flex-direction: column; gap: 16px; padding: 18px; box-sizing: border-box; }
.page-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; flex-wrap: wrap; }
.page-head h1 { margin: 0 0 4px; font-size: 22px; }
.page-head p { margin: 0; opacity: 0.66; max-width: 760px; line-height: 1.5; }
.studio-grid {
  display: grid; grid-template-columns: minmax(220px, 280px) minmax(0, 1fr);
  gap: 16px; align-items: start;
}
.definition-column {
  display: flex; flex-direction: column; gap: 10px; padding: 12px;
  border: 1px solid #e6ebf5; border-radius: 14px;
  background: #fff; box-shadow: 0 6px 20px rgba(16, 38, 84, 0.05);
  position: sticky; top: 12px;
  max-height: calc(100vh - 100px);
}
.column-head { display: flex; align-items: center; justify-content: space-between; font-weight: 600; }
.definition-list { display: flex; flex-direction: column; gap: 6px; overflow: auto; min-height: 80px; }
.definition-item {
  display: flex; flex-direction: column; gap: 2px; text-align: left; width: 100%;
  padding: 9px 10px; border-radius: 8px; border: 1px solid transparent;
  background: transparent; color: inherit; cursor: pointer;
}
.definition-item:hover { background: rgba(59, 130, 246, 0.1); }
.definition-item.active { border-color: #3b82f6; background: rgba(59, 130, 246, 0.16); }
.definition-name { font-size: 13px; font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.definition-meta { font-size: 11px; opacity: 0.6; }
.definition-desc {
  font-size: 11px; opacity: 0.68; overflow: hidden; text-overflow: ellipsis;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical;
}
.editor-area {
  display: grid; grid-template-columns: minmax(0, 1fr) minmax(300px, 360px);
  gap: 16px; align-items: start;
}
.editor-card { min-width: 0; }
.editor-head { display: flex; justify-content: space-between; align-items: center; gap: 12px; margin-bottom: 12px; flex-wrap: wrap; }
.editor-title { font-size: 16px; font-weight: 600; overflow: hidden; text-overflow: ellipsis; }
.meta-grid { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.4fr) minmax(0, 1.2fr); gap: 8px; margin-bottom: 10px; }
.stale-alert { margin-bottom: 12px; }
.stale-help { opacity: 0.75; margin: 4px 0 8px; font-size: 12px; }
.result-row { display: flex; align-items: center; gap: 10px; margin-top: 12px; }
.result-select { max-width: 220px; }
.preview-block { margin-top: 14px; }
.preview-title { font-size: 12px; opacity: 0.65; margin-bottom: 6px; }
.preview-code {
  margin: 0; padding: 12px; max-height: 240px; overflow: auto; border-radius: 8px;
  background: #0b1220; border: 1px solid #26344f; font-size: 12px; white-space: pre-wrap;
}
.script-help { font-size: 12px; opacity: 0.68; margin-bottom: 8px; }
.script-editor { height: 420px; border-radius: 8px; overflow: hidden; border: 1px solid #26344f; }
.run-card { position: sticky; top: 12px; }
.empty-area {
  display: grid; place-items: center; min-height: 320px; border-radius: 12px;
  border: 1px dashed #d9e2f0;
}
@media (max-width: 1180px) {
  .editor-area { grid-template-columns: minmax(0, 1fr); }
  .run-card { position: static; }
}
@media (max-width: 860px) {
  .studio-grid { grid-template-columns: minmax(0, 1fr); }
  .definition-column { position: static; max-height: 260px; }
  .meta-grid { grid-template-columns: minmax(0, 1fr); }
}
</style>
