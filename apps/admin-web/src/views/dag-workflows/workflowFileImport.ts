import { strFromU8, unzipSync } from 'fflate'
import type { DagEdge, DagGraph, DagNode, DagNodeType } from '@/api/dag-workflows'
import {
  flowNameFromPath,
  parseDagFlowCollection,
  type DagFlowPoint,
  type ParsedDagFlow,
} from './dagFlowFile'
import {
  finalizeImportedGraph as finalizeGraph,
  safeIdentifier as safeId,
  uniqueIdentifier as uniqueId,
  MAX_GRAPH_EDGES,
} from './dagImportGraph'
import { convertDifyDsl, isDifyDsl, parseDifyYaml } from './difyFlowImport'

// Unified external-workflow importer. Coze Studio exports workflows as a
// custom binary container (despite the `.zip` extension); Dify exports YAML
// DSL; our own format is JSON. This module detects each shape, unwraps nested
// ZIP/container payloads, and converts the graph into the closed node
// vocabulary used by the administrator DAG editor.

const MAX_ZIP_BYTES = 20 * 1024 * 1024
const MAX_ZIP_ENTRY_BYTES = 10 * 1024 * 1024
const MAX_ZIP_TOTAL_BYTES = 40 * 1024 * 1024
export const MAX_IMPORT_FLOWS = 100

const INPUT_TYPES = new Set(['string', 'number', 'integer', 'boolean', 'object', 'array'])

interface CozeEntry {
  kind: number
  name: string
  data: Uint8Array
}

interface CozeContainerData {
  graph: any
  manifest: string
}

const COZE_OPERATORS: Record<number, string> = {
  1: 'equals',
  2: 'not_equals',
  3: 'contains',
  4: 'not_contains',
  5: 'is_empty',
  6: 'is_not_empty',
  7: 'gt',
  8: 'gte',
  9: 'lt',
  10: 'lte',
}

function clip(value: string, limit: number): string {
  return String(value ?? '').slice(0, limit)
}

function decodeText(bytes: Uint8Array): string {
  try {
    return new TextDecoder('utf-8', { fatal: false }).decode(bytes)
  } catch {
    return ''
  }
}

function ascii(bytes: Uint8Array, start: number, end: number): string {
  return Array.from(bytes.subarray(start, end), (code) => String.fromCharCode(code)).join('')
}

function isZip(bytes: Uint8Array): boolean {
  return bytes.length >= 4 && bytes[0] === 0x50 && bytes[1] === 0x4b
    && bytes[2] >= 0x03 && bytes[2] <= 0x08
    && (bytes[3] === 0x04 || bytes[3] === 0x06 || bytes[3] === 0x08)
}

export function looksLikeCozeContainer(bytes: Uint8Array): boolean {
  return bytes.length > 34 && bytes[0] === 1 && ascii(bytes, 18, 26) === 'workflow'
}

export function isCozeGraph(value: any): boolean {
  if (!value || typeof value !== 'object' || !Array.isArray(value.nodes) || !value.nodes.length) return false
  return value.nodes.some((node: any) => (
    node && typeof node === 'object'
    && typeof node.type === 'string' && /^\d+$/.test(node.type)
    && node.data && typeof node.data === 'object'
  ))
}

function parseCozeContainer(bytes: Uint8Array): CozeContainerData | null {
  let offset = 26 // 18-byte header + "workflow" label
  const entries: CozeEntry[] = []
  while (offset + 9 <= bytes.length) {
    const kind = bytes[offset]
    const nameLength = bytes[offset + 1] | (bytes[offset + 2] << 8)
    const dataLength = (
      bytes[offset + 3]
      | (bytes[offset + 4] << 8)
      | (bytes[offset + 5] << 16)
      | (bytes[offset + 6] << 24)
    ) >>> 0
    offset += 9
    if (!nameLength || nameLength > 1024 || dataLength > bytes.length - offset) break
    if (offset + nameLength + dataLength > bytes.length) break
    const name = decodeText(bytes.subarray(offset, offset + nameLength))
    offset += nameLength
    const data = bytes.subarray(offset, offset + dataLength)
    offset += dataLength
    entries.push({ kind, name, data })
  }
  if (!entries.length) return null
  const manifest = entries
    .filter((entry) => /manifest\.ya?ml$/i.test(entry.name))
    .map((entry) => decodeText(entry.data))
    .join('\n')
  let graph: any = null
  for (const entry of entries) {
    if (!/\.json$/i.test(entry.name)) continue
    try {
      const parsed = JSON.parse(decodeText(entry.data).replace(/^\uFEFF/, ''))
      if (isCozeGraph(parsed)) {
        graph = parsed
        break
      }
    } catch {
      // Not a graph payload; keep looking.
    }
  }
  return graph ? { graph, manifest } : null
}

function manifestValue(manifest: string, key: string): string {
  if (!manifest) return ''
  const mainMatch = manifest.match(/^main:[ \t]*\r?\n((?:[ \t]+.*(?:\r?\n|$))*)/m)
  const block = mainMatch ? mainMatch[1] : manifest
  const match = block.match(new RegExp(`^[ \\t]+${key}:[ \\t]*(.*)$`, 'm'))
  if (!match) return ''
  return match[1].trim().replace(/^['"]|['"]$/g, '')
}

function mapInputType(value: unknown): string {
  const type = String(value ?? '').trim().toLowerCase()
  return INPUT_TYPES.has(type) ? type : 'string'
}

function paramsByName(list: unknown): Record<string, any> {
  const result: Record<string, any> = {}
  if (Array.isArray(list)) {
    for (const item of list) {
      if (item && typeof item.name === 'string') result[item.name] = item.input
    }
  }
  return result
}

function inputLiteral(input: any): string {
  const value = input?.value
  if (!value || typeof value !== 'object' || value.type === 'ref') return ''
  const content = value.content
  if (content == null) return ''
  if (typeof content === 'string') return content
  if (typeof content === 'number' || typeof content === 'boolean') return String(content)
  try {
    return JSON.stringify(content)
  } catch {
    return ''
  }
}

function inputToTemplate(input: any, idMap: Map<string, string>): string {
  if (!input || typeof input !== 'object') return ''
  const value = input.value
  if (!value || typeof value !== 'object') return ''
  if (value.type === 'ref') {
    const content = value.content || {}
    const sourceNodeId = idMap.get(String(content.blockID ?? ''))
    const outputName = String(content.name ?? 'output')
    return sourceNodeId ? `{{${sourceNodeId}.${outputName}}}` : ''
  }
  return inputLiteral(input)
}

function numberValue(value: any, fallback: number): number {
  const literal = typeof value === 'object' && value !== null ? inputLiteral(value) : value
  const parsed = Number(literal)
  return Number.isFinite(parsed) ? parsed : fallback
}

function startConfig(data: any): Record<string, any> {
  const list = Array.isArray(data?.outputs)
    ? data.outputs
    : Array.isArray(data?.trigger_parameters)
      ? data.trigger_parameters
      : []
  const used = new Set<string>()
  const inputs: any[] = []
  for (const item of list.slice(0, 40)) {
    if (!item || typeof item !== 'object') continue
    const name = uniqueId(safeId(item.name, 'input'), used)
    inputs.push({
      name,
      type: mapInputType(item.type),
      required: Boolean(item.required),
      description: '',
    })
  }
  return { inputs }
}

function endConfig(data: any, idMap: Map<string, string>): Record<string, any> {
  const list = data?.inputs?.inputParameters
  const used = new Set<string>()
  const outputs: any[] = []
  if (Array.isArray(list)) {
    for (const item of list.slice(0, 40)) {
      if (!item || typeof item !== 'object') continue
      const name = uniqueId(safeId(item.name, 'output'), used)
      outputs.push({ name, value: clip(inputToTemplate(item.input, idMap), 20000) })
    }
  }
  return { outputs }
}

function llmConfig(data: any, idMap: Map<string, string>): Record<string, any> {
  const params = paramsByName(data?.inputs?.llmParam)
  return {
    modelInstanceId: '',
    systemPrompt: clip(inputToTemplate(params.systemPrompt, idMap), 20000),
    prompt: clip(inputToTemplate(params.prompt, idMap), 20000),
    outputKey: 'text',
    temperature: Math.max(0, Math.min(2, numberValue(params.temperature, 0.7))),
    maxTokens: Math.max(16, Math.min(32000, Math.round(numberValue(params.maxTokens, 2000)))),
    parseJson: false,
  }
}

function toolConfig(data: any, idMap: Map<string, string>, kind = 'plugin'): Record<string, any> {
  const api = paramsByName(data?.inputs?.apiParam)
  const pluginName = inputLiteral(api.pluginName) || kind
  const apiName = inputLiteral(api.apiName) || 'tool'
  const args: Record<string, any> = {}
  if (Array.isArray(data?.inputs?.inputParameters)) {
    for (const item of data.inputs.inputParameters) {
      if (!item || typeof item.name !== 'string') continue
      args[item.name] = inputToTemplate(item.input, idMap)
    }
  }
  return {
    capabilityRef: clip(`coze.${safeId(pluginName, 'plugin', 60)}.${safeId(apiName, 'tool', 60)}`, 256),
    arguments: args,
  }
}

function conditionConfig(data: any, idMap: Map<string, string>): Record<string, any> {
  const condition = data?.inputs?.branches?.[0]?.condition?.conditions?.[0]
  const operatorNumber = Number(condition?.operator)
  let operator = COZE_OPERATORS[operatorNumber] || 'equals'
  let right = inputToTemplate(condition?.right?.input, idMap)
  if (operatorNumber === 11) {
    operator = 'equals'
    right = 'true'
  } else if (operatorNumber === 12) {
    operator = 'equals'
    right = 'false'
  }
  if (operator === 'is_empty' || operator === 'is_not_empty') right = ''
  return {
    left: clip(inputToTemplate(condition?.left?.input, idMap), 20000),
    operator,
    right: clip(right, 20000),
  }
}

function textConfig(data: any, idMap: Map<string, string>): Record<string, any> {
  const list = Array.isArray(data?.inputs?.inputParameters) ? data.inputs.inputParameters : []
  const first = list.find((item: any) => item?.name === 'input') || list[0]
  return {
    operation: 'template',
    text: clip(inputToTemplate(first?.input, idMap), 20000),
    find: '',
    replace: '',
  }
}

function outputConfig(data: any, idMap: Map<string, string>): Record<string, any> {
  const content = inputToTemplate(data?.inputs?.content, idMap)
  return { outputs: [{ name: 'output', value: clip(content, 20000) }] }
}

function codeConfig(data: any): Record<string, any> {
  return {
    language: 'javascript',
    code: clip(String(data?.inputs?.code ?? ''), 15000),
  }
}

function httpConfig(data: any, idMap: Map<string, string>): Record<string, any> {
  const apiInfo = data?.inputs?.apiInfo || {}
  const method = String(apiInfo.method || 'GET').toUpperCase()
  const headers: Record<string, string> = {}
  if (Array.isArray(data?.inputs?.headers)) {
    for (const item of data.inputs.headers) {
      if (!item || typeof item.name !== 'string') continue
      headers[item.name] = clip(inputToTemplate(item.input, idMap), 2000)
    }
  }
  return {
    method: ['GET', 'POST', 'PUT', 'PATCH', 'DELETE'].includes(method) ? method : 'GET',
    url: clip(String(apiInfo.url || ''), 4000),
    headers,
    body: clip(String(data?.inputs?.body?.bodyData?.rawText || ''), 15000),
    outputKey: 'response',
  }
}

function loopConfig(data: any, idMap: Map<string, string>): Record<string, any> {
  const list = Array.isArray(data?.inputs?.inputParameters) ? data.inputs.inputParameters : []
  const first = list[0]
  const rawType = String(data?.inputs?.loopType ?? '')
  const loopType = ['array', 'count', 'condition'].includes(rawType) ? rawType : 'array'
  return {
    loopType,
    items: clip(inputToTemplate(first?.input, idMap), 20000),
    maxIterations: Math.max(1, Math.min(1000, Math.round(numberValue(data?.inputs?.loopCount, 10)))),
  }
}

function batchConfig(data: any, idMap: Map<string, string>): Record<string, any> {
  const list = Array.isArray(data?.inputs?.inputParameters) ? data.inputs.inputParameters : []
  const first = list[0]
  return {
    items: clip(inputToTemplate(first?.input, idMap), 20000),
    batchSize: Math.max(1, Math.min(1000, Math.round(numberValue(data?.inputs?.batchSize, 10)))),
    concurrency: Math.max(1, Math.min(50, Math.round(numberValue(data?.inputs?.concurrentSize, 1)))),
  }
}

function mergeConfig(data: any, idMap: Map<string, string>): Record<string, any> {
  const groups = Array.isArray(data?.inputs?.mergeGroups) ? data.inputs.mergeGroups : []
  const assignments: any[] = []
  let index = 0
  for (const group of groups) {
    const variables = Array.isArray(group?.variables) ? group.variables : []
    for (const variable of variables) {
      index += 1
      assignments.push({
        name: safeId(`var_${index}`, 'var', 60),
        value: clip(inputToTemplate(variable, idMap), 20000),
      })
      if (assignments.length >= 40) break
    }
    if (assignments.length >= 40) break
  }
  return { assignments }
}

function resolveNodeType(cozeType: string): DagNodeType {
  switch (cozeType) {
    case '1': return 'start'
    case '2': return 'end'
    case '3': return 'llm'
    case '4': return 'tool'
    case '5': return 'code'
    case '8': return 'condition'
    case '13': return 'output'
    case '15': return 'text'
    case '16': return 'tool'
    case '21': return 'loop'
    case '23': return 'tool'
    case '28': return 'batch'
    case '32': return 'setvariable'
    case '45': return 'http'
    default: return 'text'
  }
}

function buildNodeConfig(cozeType: string, data: any, idMap: Map<string, string>): Record<string, any> {
  switch (cozeType) {
    case '1': return startConfig(data)
    case '2': return endConfig(data, idMap)
    case '3': return llmConfig(data, idMap)
    case '4': return toolConfig(data, idMap)
    case '5': return codeConfig(data)
    case '8': return conditionConfig(data, idMap)
    case '13': return outputConfig(data, idMap)
    case '15': return textConfig(data, idMap)
    case '16': return toolConfig(data, idMap, 'image_generation')
    case '21': return loopConfig(data, idMap)
    case '23': return toolConfig(data, idMap, 'canvas')
    case '28': return batchConfig(data, idMap)
    case '32': return mergeConfig(data, idMap)
    case '45': return httpConfig(data, idMap)
    default: {
      const title = data?.nodeMeta?.title || ''
      return { operation: 'template', text: clip(String(title), 500), cozeType }
    }
  }
}

interface CozeFlattenContext {
  idMap: Map<string, string>
  typeById: Map<string, DagNodeType>
  nodes: DagNode[]
  positions: Record<string, DagFlowPoint>
  edges: DagEdge[]
  seenEdges: Set<string>
  containerExits: Map<string, string[]>
  startOldId: string
}

// Coze loop/batch/canvas containers embed their body in `blocks`, with the
// internal wiring in `node.edges`. Walk that tree so the body nodes survive
// the import; the container stays as the control node and the body is spliced
// after it (boundary edges become container → entry links, and outer outgoing
// edges are rerouted to the body exits).
function collectCozeNodes(list: any[], out: any[], depth = 0): void {
  if (!Array.isArray(list) || depth > 24) return
  for (const node of list) {
    if (!node || typeof node !== 'object' || node.id == null) continue
    if (String(node.type) === '31') continue
    out.push(node)
    if (Array.isArray(node.blocks)) collectCozeNodes(node.blocks, out, depth + 1)
  }
}

function cozePort(edge: any, key: 'sourcePortID' | 'targetPortID'): string {
  return String(edge?.[key] ?? '').toLowerCase()
}

function addCozeEdge(ctx: CozeFlattenContext, source: string, target: string, sourcePort: DagEdge['sourcePort'] = 'default'): void {
  if (!source || !target || source === target) return
  const key = `${source}|${target}|${sourcePort}`
  if (ctx.seenEdges.has(key)) return
  ctx.seenEdges.add(key)
  ctx.edges.push({ source, target, sourcePort })
}

function flattenCozeScope(
  scopeNodes: any[],
  scopeEdges: any[],
  containerOldId: string | null,
  ctx: CozeFlattenContext,
  depth = 0,
): { entries: string[]; exits: string[] } {
  if (depth > 24) return { entries: [], exits: [] }
  const scopeIds = new Set<string>()

  for (const rawNode of scopeNodes) {
    if (!rawNode || typeof rawNode !== 'object' || rawNode.id == null) continue
    if (String(rawNode.type) === '31') continue
    const oldId = String(rawNode.id)
    const id = ctx.idMap.get(oldId)
    if (!id) continue
    scopeIds.add(id)
    const cozeType = String(rawNode.type ?? '')
    let nodeType = resolveNodeType(cozeType)
    if (cozeType === '1' && oldId !== ctx.startOldId) nodeType = 'text'
    const data = rawNode.data && typeof rawNode.data === 'object' ? rawNode.data : {}
    const title = clip(String(data.nodeMeta?.title || ''), 120)
    ctx.nodes.push({
      id,
      type: nodeType,
      title: title || nodeType,
      config: cozeType === '1' && nodeType === 'start'
        ? startConfig(data)
        : buildNodeConfig(nodeType === 'text' && cozeType === '1' ? 'text' : cozeType, data, ctx.idMap),
    })
    ctx.typeById.set(id, nodeType)
    const point = rawNode.meta?.position || rawNode.meta?.canvasPosition
    if (point && Number.isFinite(Number(point.x)) && Number.isFinite(Number(point.y))) {
      ctx.positions[id] = { x: Number(point.x), y: Number(point.y) }
    }

    const blocks = Array.isArray(rawNode.blocks) ? rawNode.blocks : []
    if (blocks.length) {
      const inner = flattenCozeScope(
        blocks,
        Array.isArray(rawNode.edges) ? rawNode.edges : [],
        oldId,
        ctx,
        depth + 1,
      )
      for (const entry of inner.entries) addCozeEdge(ctx, id, entry)
      if (inner.exits.length) ctx.containerExits.set(id, inner.exits)
      else if (inner.entries.length) ctx.containerExits.set(id, inner.entries.slice(-1))
    }
  }

  const entries: string[] = []
  const exits: string[] = []
  const containerMapped = containerOldId == null ? '' : (ctx.idMap.get(containerOldId) || '')
  if (containerMapped) {
    for (const rawEdge of scopeEdges) {
      if (!rawEdge || typeof rawEdge !== 'object') continue
      if (String(rawEdge.sourceNodeID ?? '') === containerOldId && cozePort(rawEdge, 'sourcePortID').includes('inline-output')) {
        const target = ctx.idMap.get(String(rawEdge.targetNodeID ?? ''))
        if (target && target !== containerMapped) entries.push(target)
      }
      if (String(rawEdge.targetNodeID ?? '') === containerOldId && cozePort(rawEdge, 'targetPortID').includes('inline-input')) {
        const source = ctx.idMap.get(String(rawEdge.sourceNodeID ?? ''))
        if (source && source !== containerMapped) exits.push(source)
      }
    }
  }

  if (scopeIds.size) {
    const incoming = new Set<string>()
    const outgoing = new Set<string>()
    for (const rawEdge of scopeEdges) {
      if (!rawEdge || typeof rawEdge !== 'object') continue
      const source = ctx.idMap.get(String(rawEdge.sourceNodeID ?? ''))
      const target = ctx.idMap.get(String(rawEdge.targetNodeID ?? ''))
      if (!source || !target || source === target) continue
      if (!scopeIds.has(source) || !scopeIds.has(target)) continue
      outgoing.add(source)
      incoming.add(target)
    }
    if (containerOldId != null) {
      // Keep disconnected body nodes (some Coze exports leave alternative tool
      // nodes without edges) by exposing every body source as an entry and
      // every body tail as an exit.
      const entrySet = new Set(entries)
      for (const id of scopeIds) {
        if (incoming.has(id) || entrySet.has(id)) continue
        entrySet.add(id)
        entries.push(id)
      }
      const exitSet = new Set(exits)
      for (const id of scopeIds) {
        if (outgoing.has(id) || exitSet.has(id)) continue
        exitSet.add(id)
        exits.push(id)
      }
    }
    if (!entries.length) {
      for (const id of scopeIds) if (!incoming.has(id)) entries.push(id)
    }
    if (!exits.length) {
      for (const id of scopeIds) if (!outgoing.has(id)) exits.push(id)
    }
  }

  for (const rawEdge of scopeEdges) {
    if (!rawEdge || typeof rawEdge !== 'object') continue
    const rawSource = String(rawEdge.sourceNodeID ?? '')
    const rawTarget = String(rawEdge.targetNodeID ?? '')
    if (containerOldId != null) {
      if (rawSource === containerOldId && cozePort(rawEdge, 'sourcePortID').includes('inline-output')) continue
      if (rawTarget === containerOldId && cozePort(rawEdge, 'targetPortID').includes('inline-input')) continue
    }
    const mappedSource = ctx.idMap.get(rawSource)
    const target = ctx.idMap.get(rawTarget)
    if (!mappedSource || !target) continue
    const replacements = ctx.containerExits.get(mappedSource)
    const sources = replacements && replacements.length ? replacements : [mappedSource]
    for (const source of sources) {
      let sourcePort: DagEdge['sourcePort'] = 'default'
      if (ctx.typeById.get(source) === 'condition') {
        sourcePort = cozePort(rawEdge, 'sourcePortID') === 'false' ? 'false' : 'true'
      }
      addCozeEdge(ctx, source, target, sourcePort)
    }
  }

  return { entries: [...new Set(entries)], exits: [...new Set(exits)] }
}

export function convertCozeGraph(cozeGraph: any, manifest: string, fallbackName: string): ParsedDagFlow | null {
  const rawNodes: any[] = Array.isArray(cozeGraph?.nodes) ? cozeGraph.nodes : []
  const allNodes: any[] = []
  collectCozeNodes(rawNodes, allNodes)
  if (!allNodes.length) return null

  const usedIds = new Set<string>()
  const idMap = new Map<string, string>()
  for (const rawNode of allNodes) {
    const oldId = String(rawNode.id)
    if (!idMap.has(oldId)) idMap.set(oldId, uniqueId(safeId(oldId, 'n'), usedIds))
  }

  const startOldId = rawNodes.find((node) => (
    node && typeof node === 'object' && node.id != null && String(node.type) === '1'
  ))
  const ctx: CozeFlattenContext = {
    idMap,
    typeById: new Map(),
    nodes: [],
    positions: {},
    edges: [],
    seenEdges: new Set(),
    containerExits: new Map(),
    startOldId: startOldId ? String(startOldId.id) : '',
  }
  flattenCozeScope(rawNodes, Array.isArray(cozeGraph?.edges) ? cozeGraph.edges : [], null, ctx)
  if (!ctx.nodes.length) return null

  const graph = finalizeGraph(ctx.nodes, ctx.edges, ctx.positions)
  if (!graph.nodes.some((node) => node.type === 'start')) return null
  if (!graph.nodes.some((node) => node.type === 'end')) return null

  const name = clip(manifestValue(manifest, 'name') || fallbackName || 'Coze workflow', 120)
  const description = manifestValue(manifest, 'desc')
  return {
    name,
    description,
    whenToUse: description,
    timeoutMs: 300000,
    graph,
    positions: ctx.positions,
  }
}

function collectFromZip(bytes: Uint8Array, fallbackName: string, depth: number, flows: ParsedDagFlow[]): void {
  if (bytes.length > MAX_ZIP_BYTES) return
  let budget = MAX_ZIP_TOTAL_BYTES
  let entries: Record<string, Uint8Array>
  try {
    entries = unzipSync(bytes, {
      filter: (entry) => {
        if (entry.name.endsWith('/') || entry.name.startsWith('__MACOSX/')) return false
        const baseName = entry.name.split('/').pop() || ''
        if (!baseName || baseName.startsWith('.')) return false
        if (!entry.originalSize || entry.originalSize > MAX_ZIP_ENTRY_BYTES) return false
        if (entry.originalSize > budget) return false
        budget -= entry.originalSize
        return true
      },
    })
  } catch {
    return
  }
  for (const [path, data] of Object.entries(entries)) {
    if (flows.length >= MAX_IMPORT_FLOWS) return
    collectFromBytes(new Uint8Array(data), flowNameFromPath(path), depth + 1, flows)
  }
}

function collectFromBytes(bytes: Uint8Array, fallbackName: string, depth: number, flows: ParsedDagFlow[]): void {
  if (!bytes.length || flows.length >= MAX_IMPORT_FLOWS) return
  if (depth <= 3 && isZip(bytes)) {
    collectFromZip(bytes, fallbackName, depth, flows)
    return
  }
  if (looksLikeCozeContainer(bytes)) {
    const container = parseCozeContainer(bytes)
    if (container) {
      const flow = convertCozeGraph(container.graph, container.manifest, fallbackName)
      if (flow) flows.push(flow)
    }
    return
  }
  const text = decodeText(bytes)
  if (!text.trim()) return
  let payload: unknown = null
  try {
    payload = JSON.parse(text.replace(/^\uFEFF/, ''))
  } catch {
    payload = null
  }
  if (payload === null) {
    // Dify Studio exports are YAML DSL files.
    const dify = parseDifyYaml(text, fallbackName)
    if (dify) flows.push(dify)
    return
  }
  if (isCozeGraph(payload)) {
    const flow = convertCozeGraph(payload, '', fallbackName)
    if (flow) flows.push(flow)
    return
  }
  if (isDifyDsl(payload)) {
    const flow = convertDifyDsl(payload, fallbackName)
    if (flow) flows.push(flow)
    return
  }
  for (const flow of parseDagFlowCollection(payload)) {
    if (flows.length >= MAX_IMPORT_FLOWS) return
    if (!flow.name.trim()) flow.name = fallbackName
    flows.push(flow)
  }
}

// Unified importer entry point. Accepts our portable JSON format, real ZIP
// archives, Coze Studio's custom container, and Dify's YAML DSL.
export function parseWorkflowFileBytes(bytes: Uint8Array, fallbackName: string): ParsedDagFlow[] {
  const flows: ParsedDagFlow[] = []
  collectFromBytes(bytes, fallbackName, 0, flows)
  return flows
}
