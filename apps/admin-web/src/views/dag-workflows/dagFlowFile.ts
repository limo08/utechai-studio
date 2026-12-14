import type { DagGraph } from '@/api/dag-workflows'

// Portable DAG workflow file format shared by the list page's import/export.
// The envelope keeps workflow metadata plus optional canvas positions so a
// round-trip restores the same layout.
export const DAG_FLOW_FILE_KIND = 'utech.dag-workflow'
export const DAG_FLOW_FILE_VERSION = 1
const POSITION_KEY_PREFIX = 'utech:dagflow:positions:'

export interface DagFlowPoint { x: number; y: number }

export interface ParsedDagFlow {
  name: string
  description: string
  whenToUse: string
  timeoutMs?: number
  graph: DagGraph
  positions: Record<string, DagFlowPoint>
}

export interface DagFlowExportInput {
  name: string
  description: string
  whenToUse: string
  timeoutMs: number
  graph: DagGraph | null
  positions: Record<string, DagFlowPoint>
}

function isDagGraph(value: any): value is DagGraph {
  if (!value || typeof value !== 'object' || !Array.isArray(value.nodes) || !value.nodes.length) return false
  if (value.edges != null && !Array.isArray(value.edges)) return false
  const ids = new Set<string>()
  for (const node of value.nodes) {
    if (!node || typeof node.id !== 'string' || !node.id || typeof node.type !== 'string' || ids.has(node.id)) return false
    ids.add(node.id)
  }
  for (const edge of value.edges || []) {
    if (!edge || !ids.has(edge.source) || !ids.has(edge.target)) return false
  }
  return true
}

function readPositions(value: any): Record<string, DagFlowPoint> {
  const result: Record<string, DagFlowPoint> = {}
  if (!value || typeof value !== 'object') return result
  for (const [nodeId, point] of Object.entries(value as Record<string, any>)) {
    if (point && Number.isFinite(Number(point.x)) && Number.isFinite(Number(point.y))) {
      result[nodeId] = { x: Number(point.x), y: Number(point.y) }
    }
  }
  return result
}

function parseJsonText(text: string): unknown {
  try {
    return JSON.parse(text.replace(/^\uFEFF/, ''))
  } catch {
    return null
  }
}

export function parseDagFlowFile(raw: string | unknown): ParsedDagFlow | null {
  let payload: any = raw
  if (typeof raw === 'string') {
    payload = parseJsonText(raw)
  }
  if (!payload || typeof payload !== 'object' || Array.isArray(payload)) return null
  const source = payload.workflow && typeof payload.workflow === 'object' ? payload.workflow : payload
  const graph = source.graph && Array.isArray(source.graph.nodes)
    ? source.graph
    : (Array.isArray(source.nodes) ? source : null)
  if (!isDagGraph(graph)) return null
  return {
    name: typeof source.name === 'string' ? source.name : '',
    description: typeof source.description === 'string' ? source.description : '',
    whenToUse: typeof source.whenToUse === 'string' ? source.whenToUse : '',
    timeoutMs: Number.isFinite(Number(source.timeoutMs)) ? Number(source.timeoutMs) : undefined,
    graph: {
      version: 1,
      nodes: graph.nodes,
      edges: Array.isArray(graph.edges) ? graph.edges : [],
    },
    positions: readPositions(payload.positions),
  }
}

export function parseDagFlowCollection(raw: string | unknown): ParsedDagFlow[] {
  let payload: any = raw
  if (typeof raw === 'string') {
    payload = parseJsonText(raw)
  }
  const items = Array.isArray(payload) ? payload : [payload]
  const flows: ParsedDagFlow[] = []
  for (const item of items) {
    const flow = parseDagFlowFile(item)
    if (flow) flows.push(flow)
  }
  return flows
}

export function flowNameFromPath(path: string): string {
  const fileName = String(path || '').split(/[\\/]/).pop() || ''
  return fileName.replace(/\.(dagflow\.)?(json|ya?ml)$/i, '').trim()
}

export function buildDagFlowFile(input: DagFlowExportInput): string {
  return JSON.stringify({
    kind: DAG_FLOW_FILE_KIND,
    version: DAG_FLOW_FILE_VERSION,
    exportedAt: new Date().toISOString(),
    workflow: {
      name: input.name,
      description: input.description,
      whenToUse: input.whenToUse,
      timeoutMs: input.timeoutMs,
      graph: input.graph,
    },
    positions: input.positions,
  }, null, 2)
}

export function safeDagFlowFileName(name: string): string {
  const base = String(name || '').trim().toLowerCase()
    .replace(/[^a-z0-9一-龥_-]+/g, '-')
    .replace(/^-+|-+$/g, '')
  return `${base || 'workflow'}.dagflow.json`
}

export function downloadTextFile(fileName: string, content: string): void {
  const blob = new Blob([content], { type: 'application/json' })
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = fileName
  document.body.appendChild(anchor)
  anchor.click()
  anchor.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 0)
}

export function loadStoredPositions(definitionId: string): Record<string, DagFlowPoint> {
  try {
    const raw = window.localStorage.getItem(`${POSITION_KEY_PREFIX}${definitionId}`)
    return raw ? readPositions(JSON.parse(raw)) : {}
  } catch {
    return {}
  }
}

export function saveStoredPositions(definitionId: string, positions: Record<string, DagFlowPoint>): void {
  try {
    window.localStorage.setItem(`${POSITION_KEY_PREFIX}${definitionId}`, JSON.stringify(positions))
  } catch {
    // Local storage is best-effort; the editor falls back to auto layout.
  }
}
