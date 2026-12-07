import { apiClient } from './client'

export interface DshSubAgent {
  id: string
  kind: 'child'
  createdAt: number | null
  mode: 'one-shot' | 'continuable' | 'external' | 'unknown'
  label: string | null
  name: string | null
  parentId: string
  depth: number
  path: string | null
  activity: 'running' | 'inactive' | null
  hasChildren: boolean
}

export interface DshSubAgentDiagnostic {
  id: string
  kind: 'diagnostic'
  reason: 'corrupt' | 'unsupported' | 'unavailable'
  parentId: string
  depth: number
}

export interface DshSubAgentList {
  subagents: DshSubAgent[]
  diagnostics: DshSubAgentDiagnostic[]
}

type Response<T> = { code: number; message: string; data: T }
const path = '/api/dsh-automation/subagents'

export async function listSubAgents(conversationId: string): Promise<DshSubAgentList> {
  const { data } = await apiClient.get<Response<DshSubAgentList>>(
    `${path}/${encodeURIComponent(conversationId)}`, { timeout: 30000 },
  )
  return data.data
}

export async function promptSubAgent(
  conversationId: string,
  childId: string,
  payload: { text: string; delivery: 'queue' | 'steer' },
): Promise<{ messageId: string }> {
  const { data } = await apiClient.post<Response<{ messageId: string }>>(
    `${path}/${encodeURIComponent(conversationId)}/${encodeURIComponent(childId)}/messages`,
    payload,
    { timeout: 30000 },
  )
  return data.data
}

export async function interruptSubAgent(
  conversationId: string,
  childId: string,
): Promise<{ accepted: boolean }> {
  const { data } = await apiClient.post<Response<{ accepted: boolean }>>(
    `${path}/${encodeURIComponent(conversationId)}/${encodeURIComponent(childId)}/interrupt`, {},
    { timeout: 30000 },
  )
  return data.data
}
