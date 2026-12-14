import type { DagEdge, DagGraph, DagNode } from '@/api/dag-workflows'
import type { DagFlowPoint } from './dagFlowFile'

// Shared graph normalisation for external workflow importers (Coze, Dify).
// The local editor can only submit graphs that satisfy the server contract:
// one start, at least one end, valid identifiers, acyclic, all reachable.

export const MAX_GRAPH_NODES = 100
export const MAX_GRAPH_EDGES = 200

function clip(value: string, limit: number): string {
  return String(value ?? '').slice(0, limit)
}

export function safeIdentifier(value: unknown, prefix = 'n', limit = 70): string {
  let text = String(value ?? '').trim().replace(/[^A-Za-z0-9_-]/g, '_')
  if (!text) text = prefix
  if (!/^[A-Za-z_]/.test(text)) text = `${prefix}_${text}`
  return text.slice(0, limit)
}

export function uniqueIdentifier(base: string, used: Set<string>): string {
  let candidate = base
  let index = 2
  while (used.has(candidate)) {
    candidate = `${base}_${index}`
    index += 1
  }
  used.add(candidate)
  return candidate
}

function collectReachable(startId: string, nodes: DagNode[], edges: DagEdge[]): Set<string> {
  const outgoing = new Map<string, string[]>()
  for (const edge of edges) {
    const list = outgoing.get(edge.source) || []
    list.push(edge.target)
    outgoing.set(edge.source, list)
  }
  const seen = new Set<string>([startId])
  const queue = [startId]
  while (queue.length) {
    const current = queue.shift() as string
    for (const target of outgoing.get(current) || []) {
      if (!seen.has(target)) {
        seen.add(target)
        queue.push(target)
      }
    }
  }
  return seen
}

function breakCycles(nodes: DagNode[], edges: DagEdge[]): DagEdge[] {
  const index = new Map(nodes.map((node, position) => [node.id, position]))
  const outgoing: number[][] = nodes.map(() => [])
  edges.forEach((edge, edgeIndex) => {
    const source = index.get(edge.source)
    if (source != null) outgoing[source].push(edgeIndex)
  })
  const state = new Array(nodes.length).fill(0)
  const keep = edges.map(() => true)
  const visit = (position: number) => {
    state[position] = 1
    for (const edgeIndex of outgoing[position]) {
      const target = index.get(edges[edgeIndex].target)
      if (target == null) continue
      if (state[target] === 1) {
        keep[edgeIndex] = false
        continue
      }
      if (state[target] === 0) visit(target)
    }
    state[position] = 2
  }
  for (let position = 0; position < nodes.length; position += 1) {
    if (state[position] === 0) visit(position)
  }
  return edges.filter((_, edgeIndex) => keep[edgeIndex])
}

function capEdges(startId: string, nodes: DagNode[], edges: DagEdge[]): DagEdge[] {
  if (edges.length <= MAX_GRAPH_EDGES) return edges
  const nodeIds = new Set(nodes.map((node) => node.id))
  const used = new Set<number>()
  const tree: DagEdge[] = []
  const branch: DagEdge[] = []
  const queue = [startId]
  const seen = new Set<string>([startId])
  while (queue.length) {
    const current = queue.shift() as string
    edges.forEach((edge, index) => {
      if (used.has(index) || edge.source !== current || !nodeIds.has(edge.target)) return
      used.add(index)
      if (seen.has(edge.target)) {
        branch.push(edge)
        return
      }
      seen.add(edge.target)
      queue.push(edge.target)
      tree.push(edge)
    })
  }
  const rest = edges.filter((_, index) => !used.has(index))
  return [...tree, ...branch, ...rest].slice(0, MAX_GRAPH_EDGES)
}

export function finalizeImportedGraph(
  inputNodes: DagNode[],
  inputEdges: DagEdge[],
  positions: Record<string, DagFlowPoint>,
): DagGraph {
  const nodes = inputNodes.slice()
  let edges = inputEdges.slice()
  const nodeIds = new Set(nodes.map((node) => node.id))
  edges = edges.filter((edge) => nodeIds.has(edge.source) && nodeIds.has(edge.target) && edge.source !== edge.target)

  let start = nodes.find((node) => node.type === 'start')
  if (!start) {
    start = {
      id: uniqueIdentifier('n_start', new Set(nodes.map((node) => node.id))),
      type: 'start',
      title: '开始',
      config: { inputs: [] },
    }
    nodes.unshift(start)
    const targets = new Set(edges.map((edge) => edge.target))
    for (const node of nodes) {
      if (node.id !== start.id && !targets.has(node.id)) {
        edges.push({ source: start.id, target: node.id, sourcePort: 'default' })
      }
    }
  }
  for (const node of nodes) {
    if (node.type === 'start' && node.id !== start.id) {
      node.type = 'text'
      node.config = { operation: 'template', text: node.title || 'start' }
    }
  }

  edges = breakCycles(nodes, edges)
  const reachable = collectReachable(start.id, nodes, edges)
  let keptNodes = nodes.filter((node) => reachable.has(node.id))
  edges = edges.filter((edge) => keptNodes.some((node) => node.id === edge.source)
    && keptNodes.some((node) => node.id === edge.target))

  if (!keptNodes.some((node) => node.type === 'end')) {
    const endId = uniqueIdentifier('n_end', new Set(keptNodes.map((node) => node.id)))
    const endNode: DagNode = { id: endId, type: 'end', title: '结束', config: { outputs: [] } }
    keptNodes.push(endNode)
    const sources = new Set(edges.map((edge) => edge.source))
    const tails = keptNodes.filter((node) => (
      node.id !== endId && node.type !== 'end' && (node.type === 'start' || !sources.has(node.id))
    ))
    const tail = tails[tails.length - 1] || keptNodes.find((node) => node.type === 'start') || keptNodes[0]
    if (tail) edges.push({ source: tail.id, target: endId, sourcePort: 'default' })
  }

  if (keptNodes.length > MAX_GRAPH_NODES) {
    const byId = new Map(keptNodes.map((node) => [node.id, node]))
    const order: DagNode[] = []
    const seen = new Set<string>([start.id])
    const queue = [start.id]
    while (queue.length) {
      const current = queue.shift() as string
      const node = byId.get(current)
      if (node) order.push(node)
      for (const edge of edges) {
        if (edge.source === current && !seen.has(edge.target)) {
          seen.add(edge.target)
          queue.push(edge.target)
        }
      }
    }
    let limited = order.slice(0, MAX_GRAPH_NODES)
    if (!limited.some((node) => node.type === 'end')) {
      limited = limited.slice(0, MAX_GRAPH_NODES - 1)
      const endId = uniqueIdentifier('n_end', new Set(limited.map((node) => node.id)))
      limited.push({ id: endId, type: 'end', title: '结束', config: { outputs: [] } })
    }
    const keptIds = new Set(limited.map((node) => node.id))
    edges = edges.filter((edge) => keptIds.has(edge.source) && keptIds.has(edge.target))
    const endNode = limited.find((node) => node.type === 'end')
    if (endNode && !edges.some((edge) => edge.target === endNode.id)) {
      const predecessor = limited[limited.length - 2] || limited.find((node) => node.type === 'start')
      if (predecessor && predecessor.id !== endNode.id) {
        edges.push({ source: predecessor.id, target: endNode.id, sourcePort: 'default' })
      }
    }
    keptNodes = limited
  }

  const finalIds = new Set(keptNodes.map((node) => node.id))
  edges = edges.filter((edge) => finalIds.has(edge.source) && finalIds.has(edge.target))
  for (const key of Object.keys(positions)) {
    if (!finalIds.has(key)) delete positions[key]
  }

  return {
    version: 1,
    nodes: keptNodes.map((node) => ({
      id: node.id,
      type: node.type,
      title: clip(node.title || node.type, 120) || node.type,
      config: node.config || {},
    })),
    edges: capEdges(start.id, keptNodes, edges),
  }
}
