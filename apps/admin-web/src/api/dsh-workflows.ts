import { apiClient } from './client'

export interface WorkflowPhase {
  title: string
  detail?: string
}

export interface WorkflowAgentStep {
  label?: string
  prompt: string
  fallbackPrompt?: string
}

export type WorkflowStageKind = 'agent' | 'parallel'

export interface WorkflowStage {
  id: string
  kind: WorkflowStageKind
  title: string
  detail?: string
  runIf?: string
  prompt?: string
  fallbackPrompt?: string
  agents?: WorkflowAgentStep[]
}

export interface WorkflowGraph {
  version: 1
  stages: WorkflowStage[]
  result?: { mode: 'object' | 'array' | 'last' }
}

export interface WorkflowDefinition {
  id: string
  name: string
  description: string
  whenToUse: string
  mode: 'visual' | 'script'
  graph: WorkflowGraph | null
  script: string
  graphStale: boolean
  createdBy: string
  createdAt: string | null
  updatedAt: string | null
}

export interface WorkflowDefinitionInput {
  name: string
  description?: string
  whenToUse?: string
  mode?: 'visual' | 'script'
  graph?: WorkflowGraph | null
  script?: string
  graphStale?: boolean
}

export interface WorkflowRunEvent {
  seq: number
  type: string
  time: number
  data: any
}

export type WorkflowRunStatus =
  | 'starting'
  | 'running'
  | 'completed'
  | 'failed'
  | 'cancelled'
  | 'interrupted'

export interface WorkflowRun {
  runId: string
  definitionId: string | null
  definitionName: string
  conversationId: string
  kernelSessionId: string
  status: WorkflowRunStatus
  events: WorkflowRunEvent[]
  result: any
  error: string | null
  agentsStarted: number
  createdBy: string
  startedAt: string | null
  updatedAt: string | null
  endedAt: string | null
}

export interface AutomationConversation {
  conversationId: string
  title: string
  userId: string
  updatedAt: string | null
  kernelSessionId: string
  presetId: string
  executionLocation: string
  bindingStatus: string
  activeTurn: string
  hasActiveWorkflow: boolean
}

type Response<T> = { code: number; message: string; data: T }
const path = '/api/dsh-automation'

export async function listAutomationConversations(keyword = '', limit = 100): Promise<AutomationConversation[]> {
  const { data } = await apiClient.get<Response<AutomationConversation[]>>(`${path}/conversations`, {
    params: { keyword, limit },
  })
  return data.data
}

export async function listWorkflowDefinitions(keyword = '', limit = 100): Promise<WorkflowDefinition[]> {
  const { data } = await apiClient.get<Response<WorkflowDefinition[]>>(`${path}/workflows/definitions`, {
    params: { keyword, limit },
  })
  return data.data
}

export async function createWorkflowDefinition(payload: WorkflowDefinitionInput): Promise<WorkflowDefinition> {
  const { data } = await apiClient.post<Response<WorkflowDefinition>>(`${path}/workflows/definitions`, payload)
  return data.data
}

export async function updateWorkflowDefinition(
  id: string,
  payload: Partial<WorkflowDefinitionInput>,
): Promise<WorkflowDefinition> {
  const { data } = await apiClient.put<Response<WorkflowDefinition>>(
    `${path}/workflows/definitions/${encodeURIComponent(id)}`, payload,
  )
  return data.data
}

export async function deleteWorkflowDefinition(id: string): Promise<void> {
  await apiClient.delete(`${path}/workflows/definitions/${encodeURIComponent(id)}`)
}

export async function listWorkflowRuns(params: {
  conversationId?: string
  definitionId?: string
  limit?: number
} = {}): Promise<WorkflowRun[]> {
  const { data } = await apiClient.get<Response<WorkflowRun[]>>(`${path}/workflows/runs`, { params })
  return data.data
}

export async function startWorkflowRun(payload: {
  conversationId: string
  definitionId?: string
  script?: string
  meta?: Record<string, any>
  args?: any
}): Promise<WorkflowRun> {
  const { data } = await apiClient.post<Response<WorkflowRun>>(`${path}/workflows/runs`, payload, { timeout: 60000 })
  return data.data
}

export async function getWorkflowRun(runId: string): Promise<WorkflowRun> {
  const { data } = await apiClient.get<Response<WorkflowRun>>(`${path}/workflows/runs/${encodeURIComponent(runId)}`)
  return data.data
}

export async function cancelWorkflowRun(runId: string, reason?: string): Promise<WorkflowRun> {
  const { data } = await apiClient.post<Response<WorkflowRun>>(
    `${path}/workflows/runs/${encodeURIComponent(runId)}/cancel`, { reason },
  )
  return data.data
}
