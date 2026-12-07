<template>
  <div class="stage-editor">
    <div v-if="stages.length === 0" class="stage-empty">
      <n-empty :description="t('workflows.emptyDefinitions')" />
    </div>
    <div v-for="(stage, index) in stages" :key="stage.id" class="stage-card">
      <div class="stage-head">
        <div class="stage-index">{{ index + 1 }}</div>
        <n-input v-model:value="stage.title" :placeholder="t('workflows.phaseTitle')" class="stage-title" />
        <n-select v-model:value="stage.kind" :options="kindOptions" class="stage-kind" />
        <n-button size="small" quaternary :disabled="index === 0" @click="move(index, -1)">
          {{ t('workflows.moveUp') }}
        </n-button>
        <n-button size="small" quaternary :disabled="index === stages.length - 1" @click="move(index, 1)">
          {{ t('workflows.moveDown') }}
        </n-button>
        <n-button size="small" type="error" quaternary @click="remove(index)">
          {{ t('workflows.remove') }}
        </n-button>
      </div>

      <n-input
        v-model:value="stage.detail"
        :placeholder="t('workflows.phaseDetail')"
        size="small"
        class="stage-detail"
      />

      <n-input
        v-model:value="stage.runIf"
        :placeholder="t('workflows.runIf')"
        size="small"
        class="stage-detail"
      />
      <div class="stage-help">{{ t('workflows.runIfHelp') }}</div>

      <template v-if="stage.kind === 'agent'">
        <n-input
          v-model:value="stage.prompt"
          type="textarea"
          :autosize="{ minRows: 2, maxRows: 8 }"
          :placeholder="t('workflows.prompt')"
        />
        <n-input
          v-model:value="stage.fallbackPrompt"
          type="textarea"
          :autosize="{ minRows: 2, maxRows: 6 }"
          :placeholder="t('workflows.fallbackPrompt')"
        />
      </template>

      <template v-else>
        <div v-for="(agent, agentIndex) in stage.agents || []" :key="agentIndex" class="parallel-agent">
          <div class="parallel-head">
            <n-input v-model:value="agent.label" size="small" :placeholder="t('workflows.label')" class="parallel-label" />
            <n-button size="tiny" type="error" quaternary @click="removeAgent(index, agentIndex)">
              {{ t('workflows.remove') }}
            </n-button>
          </div>
          <n-input
            v-model:value="agent.prompt"
            type="textarea"
            :autosize="{ minRows: 2, maxRows: 6 }"
            :placeholder="t('workflows.prompt')"
          />
          <n-input
            v-model:value="agent.fallbackPrompt"
            type="textarea"
            :autosize="{ minRows: 2, maxRows: 5 }"
            :placeholder="t('workflows.fallbackPrompt')"
          />
        </div>
        <n-button size="small" dashed block @click="addAgent(index)">
          {{ t('workflows.addParallelAgent') }}
        </n-button>
      </template>
    </div>

    <n-button type="primary" dashed block @click="addStage">
      {{ t('workflows.addStage') }}
    </n-button>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { t } from '@/composables/i18n'
import type { WorkflowAgentStep, WorkflowStage } from '@/api/dsh-workflows'

const props = defineProps<{ stages: WorkflowStage[] }>()
const emit = defineEmits<{ (event: 'update:stages', value: WorkflowStage[]): void }>()

const kindOptions = computed(() => [
  { label: t('workflows.agent'), value: 'agent' },
  { label: t('workflows.parallel'), value: 'parallel' },
])

function emitStages(next: WorkflowStage[]) {
  emit('update:stages', next)
}

function addStage() {
  emitStages([
    ...props.stages,
    {
      id: `stage_${Date.now()}_${props.stages.length + 1}`,
      kind: 'agent',
      title: '',
      detail: '',
      runIf: '',
      prompt: '',
      fallbackPrompt: '',
      agents: [],
    },
  ])
}

function remove(index: number) {
  emitStages(props.stages.filter((_, itemIndex) => itemIndex !== index))
}

function move(index: number, delta: number) {
  const target = index + delta
  if (target < 0 || target >= props.stages.length) return
  const next = [...props.stages]
  const [item] = next.splice(index, 1)
  next.splice(target, 0, item)
  emitStages(next)
}

function addAgent(stageIndex: number) {
  const next = props.stages.map((stage, index) => index === stageIndex
    ? { ...stage, agents: [...(stage.agents || []), { label: '', prompt: '', fallbackPrompt: '' } as WorkflowAgentStep] }
    : stage)
  emitStages(next)
}

function removeAgent(stageIndex: number, agentIndex: number) {
  const next = props.stages.map((stage, index) => index === stageIndex
    ? { ...stage, agents: (stage.agents || []).filter((_, itemIndex) => itemIndex !== agentIndex) }
    : stage)
  emitStages(next)
}
</script>

<style scoped>
.stage-editor { display: flex; flex-direction: column; gap: 12px; }
.stage-empty { padding: 18px 0; }
.stage-card {
  display: flex; flex-direction: column; gap: 8px;
  padding: 12px; border: 1px solid var(--border-color, #2b3a55);
  border-radius: 10px; background: rgba(15, 23, 42, 0.35);
}
.stage-head { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.stage-index {
  width: 26px; height: 26px; border-radius: 50%; display: grid; place-items: center;
  background: #1d4ed8; color: #fff; font-size: 12px; font-weight: 600;
}
.stage-title { min-width: 180px; flex: 1 1 220px; }
.stage-kind { width: 130px; flex: 0 0 auto; }
.stage-detail { width: 100%; }
.stage-help { font-size: 12px; opacity: 0.62; margin-top: -4px; }
.parallel-agent {
  display: flex; flex-direction: column; gap: 6px; padding: 10px;
  border-left: 3px solid #3b82f6; background: rgba(30, 64, 175, 0.08); border-radius: 6px;
}
.parallel-head { display: flex; gap: 8px; align-items: center; }
.parallel-label { max-width: 260px; }
</style>
