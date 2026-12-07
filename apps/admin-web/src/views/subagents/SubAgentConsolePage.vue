<template>
  <div class="subagent-page">
    <header class="page-head">
      <div>
        <h1>{{ t('subAgents.title') }}</h1>
        <p>{{ t('subAgents.subtitle') }}</p>
      </div>
      <n-space align="center">
        <span class="auto-label">{{ t('subAgents.autoRefresh') }}</span>
        <n-switch v-model:value="autoRefresh" />
        <n-button :loading="loading" @click="reload">{{ t('subAgents.refresh') }}</n-button>
      </n-space>
    </header>

    <div class="toolbar">
      <n-select
        v-model:value="conversationId"
        :options="conversationOptions"
        :placeholder="t('subAgents.selectConversation')"
        :loading="loadingConversations"
        filterable
        clearable
        class="conversation-select"
        @update:value="onConversationChange"
      />
      <span v-if="selectedConversation" class="conversation-meta">
        <n-tag size="small">{{ selectedConversation.presetId }}</n-tag>
        <n-tag size="small" type="info">{{ selectedConversation.executionLocation }}</n-tag>
        <n-tag
          v-if="selectedConversation.activeTurn === 'running'"
          size="small"
          type="warning"
        >{{ t('workflows.activeTurn') }}</n-tag>
        <n-tag v-if="selectedConversation.hasActiveWorkflow" size="small" type="warning">
          {{ t('workflows.activeWorkflow') }}
        </n-tag>
      </span>
    </div>

    <n-card size="small">
      <template #header>
        <div class="card-head">
          <span>{{ t('subAgents.title') }}</span>
          <n-tag size="small" round>{{ subagents.length }}</n-tag>
        </div>
      </template>

      <n-data-table
        v-if="subagents.length > 0"
        :columns="columns"
        :data="subagents"
        :row-key="(row: DshSubAgent) => row.id"
        :bordered="false"
        size="small"
      />
      <n-empty
        v-else
        :description="conversationId ? t('subAgents.empty') : t('subAgents.noConversation')"
        class="empty-block"
      />
    </n-card>

    <n-card v-if="diagnostics.length > 0" size="small">
      <template #header>
        <div class="card-head">
          <span>{{ t('subAgents.diagnostics') }}</span>
          <n-tag size="small" type="warning" round>{{ diagnostics.length }}</n-tag>
        </div>
      </template>
      <n-data-table
        :columns="diagnosticColumns"
        :data="diagnostics"
        :row-key="(row: DshSubAgentDiagnostic) => `${row.parentId}:${row.id}`"
        :bordered="false"
        size="small"
      />
    </n-card>

    <n-modal v-model:show="sendVisible" preset="card" :title="sendTitle" class="send-modal">
      <div class="send-form">
        <n-radio-group v-model:value="sendDelivery">
          <n-space vertical>
            <n-radio value="queue">{{ t('subAgents.queue') }}</n-radio>
            <n-radio value="steer">{{ t('subAgents.steer') }}</n-radio>
          </n-space>
        </n-radio-group>
        <n-input
          v-model:value="sendText"
          type="textarea"
          :autosize="{ minRows: 4, maxRows: 12 }"
          :placeholder="t('subAgents.message')"
        />
      </div>
      <template #footer>
        <n-space justify="end">
          <n-button @click="sendVisible = false">{{ t('subAgents.cancel') }}</n-button>
          <n-button type="primary" :loading="sending" @click="submitMessage">{{ t('subAgents.sendNow') }}</n-button>
        </n-space>
      </template>
    </n-modal>
  </div>
</template>

<script setup lang="ts">
import { computed, h, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { NButton, NSpace, NTag, useDialog, useMessage } from 'naive-ui'
import { t } from '@/composables/i18n'
import {
  listAutomationConversations,
  type AutomationConversation,
} from '@/api/dsh-workflows'
import {
  interruptSubAgent,
  listSubAgents,
  promptSubAgent,
  type DshSubAgent,
  type DshSubAgentDiagnostic,
} from '@/api/dsh-subagents'

const message = useMessage()
const dialog = useDialog()

const conversations = ref<AutomationConversation[]>([])
const conversationId = ref<string | null>(null)
const loadingConversations = ref(false)
const loading = ref(false)
const autoRefresh = ref(true)
const subagents = ref<DshSubAgent[]>([])
const diagnostics = ref<DshSubAgentDiagnostic[]>([])
let timer: ReturnType<typeof setInterval> | null = null

const sendVisible = ref(false)
const sendTarget = ref<DshSubAgent | null>(null)
const sendText = ref('')
const sendDelivery = ref<'queue' | 'steer'>('queue')
const sending = ref(false)

const selectedConversation = computed(() =>
  conversations.value.find((item) => item.conversationId === conversationId.value) || null)

const conversationOptions = computed(() => conversations.value.map((item) => ({
  label: item.title || item.conversationId,
  value: item.conversationId,
})))

const sendTitle = computed(() => t('subAgents.sendTitle', {
  name: sendTarget.value?.label || sendTarget.value?.name || sendTarget.value?.id || '',
}))

const columns = computed(() => [
  {
    title: t('subAgents.name'),
    key: 'name',
    minWidth: 220,
    render: (row: DshSubAgent) => h('div', { class: 'name-cell' }, [
      h('div', { class: 'name-line' }, [
        h('strong', row.label || row.name || row.id),
        h(NTag, { size: 'tiny', type: row.activity === 'running' ? 'success' : 'default' }, {
          default: () => row.activity === 'running' ? t('subAgents.running') : t('subAgents.inactive'),
        }),
      ]),
      h('div', { class: 'path-line' }, row.path || row.id),
    ]),
  },
  {
    title: t('subAgents.mode'),
    key: 'mode',
    width: 110,
    render: (row: DshSubAgent) => t(`subAgents.${row.mode || 'unknown'}`),
  },
  {
    title: t('subAgents.depth'),
    key: 'depth',
    width: 70,
  },
  {
    title: t('subAgents.parent'),
    key: 'parentId',
    width: 160,
    render: (row: DshSubAgent) => h('span', { class: 'mono' }, row.parentId),
  },
  {
    title: t('subAgents.actions'),
    key: 'actions',
    width: 180,
    render: (row: DshSubAgent) => h(NSpace, { size: 6 }, {
      default: () => [
        h(NButton, {
          size: 'tiny',
          type: 'primary',
          secondary: true,
          onClick: () => openSend(row),
        }, { default: () => t('subAgents.send') }),
        h(NButton, {
          size: 'tiny',
          type: 'error',
          secondary: true,
          onClick: () => confirmInterrupt(row),
        }, { default: () => t('subAgents.interrupt') }),
      ],
    }),
  },
])

const diagnosticColumns = computed(() => [
  {
    title: t('subAgents.name'),
    key: 'id',
    minWidth: 180,
    render: (row: DshSubAgentDiagnostic) => h('span', { class: 'mono' }, row.id),
  },
  {
    title: t('subAgents.reason'),
    key: 'reason',
    width: 180,
    render: (row: DshSubAgentDiagnostic) => {
      const labels: Record<string, string> = {
        corrupt: 'subAgents.diagnosticCorrupt',
        unsupported: 'subAgents.diagnosticUnsupported',
        unavailable: 'subAgents.diagnosticUnavailable',
      }
      return t(labels[row.reason] || 'subAgents.unknown')
    },
  },
  { title: t('subAgents.depth'), key: 'depth', width: 70 },
  {
    title: t('subAgents.parent'),
    key: 'parentId',
    width: 160,
    render: (row: DshSubAgentDiagnostic) => h('span', { class: 'mono' }, row.parentId),
  },
])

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

async function reload() {
  if (!conversationId.value) {
    subagents.value = []
    diagnostics.value = []
    return
  }
  loading.value = true
  try {
    const data = await listSubAgents(conversationId.value)
    subagents.value = data.subagents || []
    diagnostics.value = data.diagnostics || []
  } catch (error) {
    message.error(errorText(error, t('subAgents.loadError')))
  } finally {
    loading.value = false
  }
}

function onConversationChange() {
  subagents.value = []
  diagnostics.value = []
  void reload()
}

function openSend(row: DshSubAgent) {
  sendTarget.value = row
  sendText.value = ''
  sendDelivery.value = 'queue'
  sendVisible.value = true
}

async function submitMessage() {
  if (!conversationId.value || !sendTarget.value) return
  if (!sendText.value.trim()) {
    message.warning(t('subAgents.emptyMessage'))
    return
  }
  sending.value = true
  try {
    await promptSubAgent(conversationId.value, sendTarget.value.id, {
      text: sendText.value.trim(),
      delivery: sendDelivery.value,
    })
    message.success(t('subAgents.sent'))
    sendVisible.value = false
    void reload()
  } catch (error) {
    message.error(errorText(error, t('workflows.error')))
  } finally {
    sending.value = false
  }
}

function confirmInterrupt(row: DshSubAgent) {
  dialog.warning({
    title: t('subAgents.interrupt'),
    content: t('subAgents.interruptConfirm', { name: row.label || row.name || row.id }),
    positiveText: t('subAgents.interrupt'),
    negativeText: t('subAgents.cancel'),
    onPositiveClick: async () => {
      if (!conversationId.value) return
      try {
        await interruptSubAgent(conversationId.value, row.id)
        message.success(t('subAgents.interruptDone'))
        void reload()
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

function startTimer() {
  stopTimer()
  timer = setInterval(() => {
    if (autoRefresh.value && conversationId.value && !loading.value) void reload()
  }, 3000)
}

function stopTimer() {
  if (timer) {
    clearInterval(timer)
    timer = null
  }
}

watch(autoRefresh, (value) => {
  if (value) void reload()
})

onMounted(async () => {
  await loadConversations()
  startTimer()
})

onBeforeUnmount(stopTimer)
</script>

<style scoped>
.subagent-page { display: flex; flex-direction: column; gap: 16px; padding: 18px; box-sizing: border-box; }
.page-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; flex-wrap: wrap; }
.page-head h1 { margin: 0 0 4px; font-size: 22px; }
.page-head p { margin: 0; opacity: 0.66; max-width: 760px; line-height: 1.5; }
.auto-label { font-size: 12px; opacity: 0.7; }
.toolbar { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.conversation-select { min-width: 320px; max-width: 520px; }
.conversation-meta { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.card-head { display: flex; align-items: center; gap: 8px; }
.empty-block { padding: 26px 0; }
.send-form { display: flex; flex-direction: column; gap: 14px; }
.name-cell { display: flex; flex-direction: column; gap: 3px; }
.name-line { display: flex; align-items: center; gap: 8px; }
.path-line { font-size: 11px; opacity: 0.62; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; word-break: break-all; }
.mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 11px; }
.send-modal { width: min(560px, 92vw); }
</style>
