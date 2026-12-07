<template>
  <div class="run-panel">
    <div class="run-head">
      <div>
        <div class="run-title">{{ t('workflows.runTitle') }}</div>
        <div class="run-hint">{{ t('workflows.runHint') }}</div>
      </div>
      <n-button size="small" quaternary :loading="loadingConversations" @click="loadConversations">
        {{ t('workflows.refresh') }}
      </n-button>
    </div>

    <n-select
      v-model:value="conversationId"
      :options="conversationOptions"
      :placeholder="t('workflows.selectConversation')"
      filterable
      clearable
      :loading="loadingConversations"
    />

    <n-input
      v-model:value="argsText"
      type="textarea"
      :autosize="{ minRows: 2, maxRows: 8 }"
      :placeholder="t('workflows.args')"
    />
    <div class="run-hint">{{ t('workflows.argsHelp') }}</div>

    <n-alert type="warning" :bordered="false" :show-icon="false">
      {{ t('workflows.securityWarning') }}
    </n-alert>

    <div class="run-actions">
      <n-button
        type="primary"
        :disabled="!canRun"
        :loading="starting"
        @click="startRun"
      >
        {{ starting ? t('workflows.starting') : t('workflows.run') }}
      </n-button>
      <n-button
        v-if="run && isActive(run.status)"
        type="error"
        secondary
        :loading="cancelling"
        @click="cancelRun"
      >
        {{ t('workflows.cancel') }}
      </n-button>
      <span v-if="disabledReason" class="run-disabled">{{ disabledReason }}</span>
    </div>

    <div v-if="run" class="run-box">
      <div class="run-summary">
        <n-tag :type="statusType(run.status)" size="small">{{ statusLabel(run.status) }}</n-tag>
        <span class="mono">{{ run.runId }}</span>
      </div>
      <div class="run-meta">
        <span>{{ t('workflows.startedAt') }}: {{ formatTime(run.startedAt) }}</span>
        <span>{{ t('workflows.endedAt') }}: {{ formatTime(run.endedAt) }}</span>
        <span>{{ t('workflows.agentsStarted') }}: {{ run.agentsStarted }}</span>
      </div>
      <n-alert v-if="run.error" type="error" :bordered="false">{{ run.error }}</n-alert>
      <div v-if="run.result !== null && run.result !== undefined" class="run-section">
        <div class="run-section-title">{{ t('workflows.result') }}</div>
        <pre class="json-box">{{ pretty(run.result) }}</pre>
      </div>

      <div class="run-section">
        <div class="run-section-title">{{ t('workflows.timeline') }}</div>
        <div v-if="run.events.length === 0" class="run-hint">{{ t('workflows.noRuns') }}</div>
        <div class="timeline">
          <div v-for="event in run.events" :key="`${event.seq}-${event.type}`" class="timeline-row">
            <span class="timeline-time mono">{{ formatClock(event.time) }}</span>
            <n-tag size="tiny" :type="eventType(event.type)">{{ eventLabel(event) }}</n-tag>
            <span class="timeline-data">{{ eventDetail(event) }}</span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useMessage } from 'naive-ui'
import { t } from '@/composables/i18n'
import {
  cancelWorkflowRun,
  getWorkflowRun,
  listAutomationConversations,
  listWorkflowRuns,
  startWorkflowRun,
  type AutomationConversation,
  type WorkflowDefinition,
  type WorkflowRun,
  type WorkflowRunEvent,
} from '@/api/dsh-workflows'

const props = defineProps<{
  definition: WorkflowDefinition | null
  disabledReason?: string
}>()
const emit = defineEmits<{ (event: 'started', run: WorkflowRun): void }>()
const message = useMessage()

const conversations = ref<AutomationConversation[]>([])
const conversationId = ref<string | null>(null)
const loadingConversations = ref(false)
const argsText = ref('{}')
const starting = ref(false)
const cancelling = ref(false)
const run = ref<WorkflowRun | null>(null)
let pollTimer: ReturnType<typeof setTimeout> | null = null

const conversationOptions = computed(() => conversations.value.map((item) => {
  const marks: string[] = []
  if (item.activeTurn === 'running') marks.push(t('workflows.activeTurn'))
  if (item.hasActiveWorkflow) marks.push(t('workflows.activeWorkflow'))
  return {
    label: marks.length ? `${item.title} · ${marks.join(' / ')}` : item.title,
    value: item.conversationId,
    disabled: item.activeTurn === 'running' || item.hasActiveWorkflow,
  }
}))

const canRun = computed(() =>
  Boolean(props.definition && conversationId.value && !props.disabledReason && !isActive(run.value?.status)))

async function loadConversations() {
  loadingConversations.value = true
  try {
    conversations.value = await listAutomationConversations('', 100)
  } catch (error) {
    message.error(errorText(error, t('workflows.loadError')))
  } finally {
    loadingConversations.value = false
  }
}

async function loadRecentRun() {
  if (!props.definition) return
  try {
    const runs = await listWorkflowRuns({ definitionId: props.definition.id, limit: 1 })
    run.value = runs[0] ?? null
    if (run.value && isActive(run.value.status)) schedulePoll()
  } catch {
    // A missing history is not an error for the editor.
  }
}

async function startRun() {
  if (!props.definition || !conversationId.value) {
    message.warning(t('workflows.noSelectionForRun'))
    return
  }
  let args: unknown = null
  const text = argsText.value.trim()
  if (text) {
    try {
      args = JSON.parse(text)
    } catch {
      message.error(t('workflows.invalidArgs'))
      return
    }
  }
  const targetConversation = conversationId.value
  starting.value = true
  try {
    const started = await startWorkflowRun({
      conversationId: targetConversation,
      definitionId: props.definition.id,
      args,
    })
    run.value = started
    message.success(t('workflows.runStarted'))
    emit('started', started)
    schedulePoll()
  } catch (error) {
    message.error(errorText(error, t('workflows.error')))
  } finally {
    starting.value = false
  }
}

async function cancelRun() {
  if (!run.value) return
  cancelling.value = true
  try {
    run.value = await cancelWorkflowRun(run.value.runId)
    message.success(t('workflows.cancelRequested'))
    schedulePoll()
  } catch (error) {
    message.error(errorText(error, t('workflows.error')))
  } finally {
    cancelling.value = false
  }
}

function schedulePoll() {
  if (pollTimer) clearTimeout(pollTimer)
  pollTimer = setTimeout(poll, 1500)
}

async function poll() {
  if (!run.value) return
  try {
    run.value = await getWorkflowRun(run.value.runId)
    if (isActive(run.value.status)) schedulePoll()
  } catch {
    // Keep the last snapshot; the watcher on the server owns terminal state.
  }
}

function isActive(status?: string) {
  return status === 'starting' || status === 'running'
}

type TagType = 'default' | 'error' | 'primary' | 'info' | 'success' | 'warning'

function statusType(status: string): TagType {
  if (status === 'completed') return 'success'
  if (status === 'failed' || status === 'interrupted') return 'error'
  if (status === 'cancelled') return 'warning'
  return 'info'
}

function statusLabel(status: string) {
  const key = `workflows.${status}`
  const labels: Record<string, string> = {
    starting: t('workflows.starting'),
    running: t('workflows.running'),
    completed: t('workflows.completed'),
    failed: t('workflows.failed'),
    cancelled: t('workflows.cancelled'),
    interrupted: t('workflows.interrupted'),
  }
  return labels[status] || t(key)
}

function eventType(type: string): TagType {
  if (type === 'end' || type === 'agent-end') return 'success'
  if (type === 'agent-start') return 'info'
  return 'default'
}

function eventLabel(event: WorkflowRunEvent) {
  const labels: Record<string, string> = {
    start: t('workflows.runTitle'),
    phase: t('workflows.phase'),
    log: t('workflows.log'),
    'agent-start': t('workflows.agentStarted'),
    'agent-end': t('workflows.agentCompleted'),
    end: t('workflows.status'),
  }
  return labels[event.type] || event.type
}

function eventDetail(event: WorkflowRunEvent) {
  const data = event.data || {}
  if (event.type === 'phase') return String(data.title || '')
  if (event.type === 'log') return String(data.message || '')
  if (event.type === 'agent-start' || event.type === 'agent-end') {
    const suffix = data.phase ? ` · ${data.phase}` : ''
    const outcome = data.outcome ? ` · ${data.outcome}` : ''
    return `${data.label || data.childId || ''}${suffix}${outcome}`
  }
  if (event.type === 'end') return `${data.stopReason || ''}${data.error ? ` · ${data.error}` : ''}`
  if (event.type === 'start') return data.meta?.name || ''
  return ''
}

function formatTime(value: string | null | undefined) {
  if (!value) return '—'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? String(value) : date.toLocaleString()
}

function formatClock(value: number) {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '' : date.toLocaleTimeString()
}

function pretty(value: unknown) {
  try {
    return JSON.stringify(value, null, 2)
  } catch {
    return String(value)
  }
}

function errorText(error: unknown, fallback: string) {
  const detail = (error as any)?.response?.data?.detail
  return typeof detail === 'string' ? detail : (error as Error)?.message || fallback
}

watch(() => props.definition?.id, () => {
  run.value = null
  void loadRecentRun()
}, { immediate: true })

onMounted(() => { void loadConversations() })
onBeforeUnmount(() => { if (pollTimer) clearTimeout(pollTimer) })
</script>

<style scoped>
.run-panel { display: flex; flex-direction: column; gap: 10px; }
.run-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 8px; }
.run-title { font-weight: 600; }
.run-hint { font-size: 12px; opacity: 0.62; }
.run-actions { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.run-disabled { font-size: 12px; color: #fbbf24; }
.run-box { display: flex; flex-direction: column; gap: 10px; margin-top: 4px; }
.run-summary { display: flex; align-items: center; gap: 8px; }
.run-meta { display: flex; gap: 14px; flex-wrap: wrap; font-size: 12px; opacity: 0.75; }
.run-section { display: flex; flex-direction: column; gap: 6px; }
.run-section-title { font-size: 13px; font-weight: 600; }
.json-box {
  margin: 0; padding: 10px; max-height: 260px; overflow: auto; border-radius: 8px;
  background: #0b1220; border: 1px solid #26344f; font-size: 12px; white-space: pre-wrap;
}
.timeline { display: flex; flex-direction: column; gap: 5px; max-height: 280px; overflow: auto; }
.timeline-row { display: flex; align-items: center; gap: 8px; font-size: 12px; }
.timeline-time { opacity: 0.6; width: 72px; flex: 0 0 auto; }
.timeline-data { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 11px; opacity: 0.75; }
</style>
