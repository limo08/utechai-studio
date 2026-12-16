import { apiClient } from './client'

// Node catalogue aligned with Coze Studio's standard workflow nodes.
// Runtime execution for the placeholder types is intentionally minimal until
// business-specific behaviour is added.
export type DagNodeType =
  | 'start'
  | 'input'
  | 'end'
  | 'llm'
  | 'tool'
  | 'knowledge'
  | 'subworkflow'
  | 'code'
  | 'condition'
  | 'intent'
  | 'loop'
  | 'batch'
  | 'break'
  | 'continue'
  | 'variable'
  | 'setvariable'
  | 'parallel'
  | 'text'
  | 'json'
  | 'http'
  | 'database'
  | 'output'
  | 'question'
export type DagWorkflowStatus = 'draft' | 'published' | 'disabled'
export type DagRunStatus = 'running' | 'completed' | 'failed' | 'cancelled'

export interface DagNodeInput {
  name: string
  type: string
  required?: boolean
  description?: string
  default?: unknown
}

export interface DagNodeOutput {
  name: string
  value: string
}

export interface DagNode {
  id: string
  type: DagNodeType
  title: string
  config: Record<string, any>
}

export interface DagEdge {
  source: string
  target: string
  sourcePort: 'default' | 'true' | 'false'
}

export interface DagGraph {
  version: 1
  nodes: DagNode[]
  edges: DagEdge[]
}

export interface DagWorkflow {
  id: string
  slug: string
  toolName: string
  name: string
  description: string
  whenToUse: string
  status: DagWorkflowStatus
  version: number
  graph: DagGraph | null
  draftGraph: DagGraph | null
  hasDraft: boolean
  editorGraph: DagGraph | null
  inputSchema: Record<string, any>
  outputSchema: Record<string, any>
  timeoutMs: number
  createdBy: string
  createdAt: string | null
  updatedAt: string | null
  publishedAt: string | null
}

export interface DagWorkflowVersion {
  definitionId: string
  version: number
  name: string
  description: string
  graph: DagGraph | null
  toolVersion: string
  publishedBy: string
  publishedAt: string | null
}

export interface DagNodeResult {
  nodeId: string
  type: string
  title: string
  status: string
  durationMs: number
  output: any
  error: string
}

export interface DagRun {
  runId: string
  definitionId: string
  definitionName: string
  definitionVersion: number
  status: DagRunStatus
  source: 'model' | 'test'
  conversationId: string
  userId: string
  inputs: Record<string, any>
  outputs: any
  error: string | null
  nodeResults: DagNodeResult[]
  nodeRuns?: Array<Record<string, any>>
  startedAt: string | null
  updatedAt: string | null
  endedAt: string | null
  durationMs: number | null
}

export interface DagWorkflowInput {
  name?: string
  description?: string
  whenToUse?: string
  graph?: DagGraph | null
  timeoutMs?: number
  discardDraft?: boolean
}

export async function listDagWorkflows(keyword = '', limit = 200): Promise<DagWorkflow[]> {
  const { data } = await apiClient.get('/api/dag-workflows/definitions', { params: { keyword, limit } })
  return data
}

export async function createDagWorkflow(payload: DagWorkflowInput): Promise<DagWorkflow> {
  const { data } = await apiClient.post('/api/dag-workflows/definitions', payload)
  return data
}

export async function getDagWorkflow(id: string): Promise<DagWorkflow> {
  const { data } = await apiClient.get(`/api/dag-workflows/definitions/${id}`)
  return data
}

export async function updateDagWorkflow(id: string, payload: DagWorkflowInput): Promise<DagWorkflow> {
  const { data } = await apiClient.put(`/api/dag-workflows/definitions/${id}`, payload)
  return data
}

export async function deleteDagWorkflow(id: string): Promise<void> {
  await apiClient.delete(`/api/dag-workflows/definitions/${id}`)
}

export async function publishDagWorkflow(id: string): Promise<DagWorkflow> {
  const { data } = await apiClient.post(`/api/dag-workflows/definitions/${id}/publish`)
  return data
}

export async function disableDagWorkflow(id: string): Promise<DagWorkflow> {
  const { data } = await apiClient.post(`/api/dag-workflows/definitions/${id}/disable`)
  return data
}

export async function enableDagWorkflow(id: string): Promise<DagWorkflow> {
  const { data } = await apiClient.post(`/api/dag-workflows/definitions/${id}/enable`)
  return data
}

export async function listDagWorkflowVersions(id: string): Promise<DagWorkflowVersion[]> {
  const { data } = await apiClient.get(`/api/dag-workflows/definitions/${id}/versions`)
  return data
}

export async function testRunDagWorkflow(
  id: string,
  inputs: Record<string, any>,
  modelInstanceId = '',
): Promise<any> {
  // LLM-backed nodes can legitimately run for minutes; the shared client's
  // 10s default is only appropriate for control-plane requests.
  const { data } = await apiClient.post(
    `/api/dag-workflows/definitions/${id}/test-run`,
    { inputs, modelInstanceId },
    { timeout: 1_900_000 },
  )
  return data
}

export async function optimizeDagPrompt(prompt: string, modelInstanceId = ''): Promise<{ prompt: string }> {
  const { data } = await apiClient.post(
    '/api/dag-workflows/prompt/optimize',
    { prompt, modelInstanceId },
    { timeout: 180_000 },
  )
  return data
}

export async function listDagRuns(definitionId?: string, limit = 50): Promise<DagRun[]> {
  const { data } = await apiClient.get('/api/dag-workflows/runs', { params: { definitionId, limit } })
  return data
}

export async function getDagRun(runId: string): Promise<DagRun> {
  const { data } = await apiClient.get(`/api/dag-workflows/runs/${runId}`)
  return data
}

export interface DagWorkflowShare {
  shareId: string
  token: string
  definitionId: string
  name: string
  status: string
  createdBy: string
  createdAt: string | null
  expiresAt: string | null
  revokedAt?: string | null
  lastViewedAt?: string | null
}

export interface SharedDagWorkflow {
  shareId: string
  definitionId: string
  name: string
  description: string
  whenToUse: string
  status: DagWorkflowStatus
  version: number
  graph: DagGraph
  inputSchema: Record<string, any>
  outputSchema: Record<string, any>
  timeoutMs: number
  publishedAt: string | null
  updatedAt: string | null
  createdBy: string
  createdAt: string | null
  expiresAt: string | null
}

export async function createDagWorkflowShare(id: string, expiresInDays = 30): Promise<DagWorkflowShare> {
  const { data } = await apiClient.post(`/api/dag-workflows/definitions/${id}/shares`, { expiresInDays })
  return data
}

export async function listDagWorkflowShares(id: string): Promise<DagWorkflowShare[]> {
  const { data } = await apiClient.get(`/api/dag-workflows/definitions/${id}/shares`)
  return data
}

export async function revokeDagWorkflowShare(id: string, shareId: string): Promise<{ shareId: string; revoked: boolean }> {
  const { data } = await apiClient.delete(`/api/dag-workflows/definitions/${id}/shares/${shareId}`)
  return data
}

export async function getSharedDagWorkflow(token: string): Promise<SharedDagWorkflow> {
  const { data } = await apiClient.get(`/api/dag-workflows/shares/${encodeURIComponent(token)}`)
  return data
}
