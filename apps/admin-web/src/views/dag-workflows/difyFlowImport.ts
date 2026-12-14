import { parse as parseYaml } from 'yaml'
import type { DagEdge, DagNode, DagNodeType } from '@/api/dag-workflows'
import { finalizeImportedGraph, safeIdentifier, uniqueIdentifier } from './dagImportGraph'
import type { DagFlowPoint, ParsedDagFlow } from './dagFlowFile'

// Dify Studio exports workflows as a YAML DSL (`kind: app`, workflow.graph).
// This module converts that DSL into the local DAG vocabulary. Iteration/loop
// bodies are nested in the same node list but marked with `parentId` (and
// `isInIteration`); they are flattened into the outer graph so the imported
// flow keeps the body nodes: the container node remains as the control node,
// its body entries follow from it, and its outer successors attach to the body
// exits.

const INPUT_TYPES = new Set(['string', 'number', 'integer', 'boolean', 'object', 'array'])

function clip(value: string, limit: number): string {
  return String(value ?? '').slice(0, limit)
}

export function isDifyDsl(value: any): boolean {
  return !!value && typeof value === 'object' && !Array.isArray(value)
    && !!value.app && typeof value.app === 'object'
    && Array.isArray(value.workflow?.graph?.nodes)
}

function mapInputType(value: unknown): string {
  const type = String(value ?? '').trim().toLowerCase()
  if (INPUT_TYPES.has(type)) return type
  if (type === 'number') return 'number'
  if (type === 'checkbox' || type === 'boolean') return 'boolean'
  if (type === 'file-list' || type.startsWith('array')) return 'array'
  if (type === 'json' || type === 'object') return 'object'
  return 'string'
}

function convertDifyTemplate(text: unknown, idMap: Map<string, string>): string {
  return String(text ?? '').replace(/\{\{#([^#{}]+)#\}\}/g, (_match, expression) => {
    const raw = String(expression).trim()
    const dot = raw.indexOf('.')
    const rawNode = dot === -1 ? raw : raw.slice(0, dot)
    const outputName = dot === -1 ? 'output' : raw.slice(dot + 1)
    const safeName = outputName.replace(/[^A-Za-z0-9_.-]/g, '_') || 'output'
    if (rawNode === 'sys') return `{{inputs.${safeName}}}`
    if (rawNode === 'env' || rawNode === 'conversation') return `{{${rawNode}.${safeName}}}`
    const mapped = idMap.get(rawNode) || safeIdentifier(rawNode, 'n')
    return `{{${mapped}.${safeName}}}`
  })
}

function selectorToTemplate(selector: unknown, idMap: Map<string, string>): string {
  if (!Array.isArray(selector) || !selector.length) return ''
  const rawNode = String(selector[0] ?? '')
  const outputName = selector.slice(1).map((part) => String(part)).join('.') || 'output'
  const safeName = outputName.replace(/[^A-Za-z0-9_.-]/g, '_') || 'output'
  if (rawNode === 'sys') return `{{inputs.${safeName}}}`
  if (rawNode === 'env' || rawNode === 'conversation') return `{{${rawNode}.${safeName}}}`
  const mapped = idMap.get(rawNode) || safeIdentifier(rawNode, 'n')
  return `{{${mapped}.${safeName}}}`
}

function convertParam(value: unknown, idMap: Map<string, string>): any {
  if (typeof value === 'string') return clip(convertDifyTemplate(value, idMap), 20000)
  if (value == null) return ''
  try {
    return JSON.parse(JSON.stringify(value))
  } catch {
    return String(value)
  }
}

function startConfig(data: any, usesSysQuery: boolean): Record<string, any> {
  const used = new Set<string>()
  const inputs: any[] = []
  const variables = Array.isArray(data?.variables) ? data.variables : []
  for (const item of variables.slice(0, 40)) {
    if (!item || typeof item !== 'object') continue
    const rawName = item.variable || item.label || 'input'
    const name = uniqueIdentifier(safeIdentifier(rawName, 'input'), used)
    inputs.push({
      name,
      type: mapInputType(item.type),
      required: Boolean(item.required),
      description: clip(String(item.label || ''), 500),
    })
  }
  if (usesSysQuery && !inputs.some((item) => item.name === 'query')) {
    inputs.push({
      name: uniqueIdentifier('query', used),
      type: 'string',
      required: false,
      description: '',
    })
  }
  return { inputs }
}

function endConfig(data: any, idMap: Map<string, string>): Record<string, any> {
  const used = new Set<string>()
  const outputs: any[] = []
  const list = Array.isArray(data?.outputs) ? data.outputs : []
  for (const item of list.slice(0, 40)) {
    if (!item || typeof item !== 'object') continue
    const name = uniqueIdentifier(safeIdentifier(item.variable, 'output'), used)
    outputs.push({ name, value: clip(selectorToTemplate(item.value_selector, idMap), 20000) })
  }
  return { outputs }
}

function llmConfig(data: any, idMap: Map<string, string>): Record<string, any> {
  const prompts = Array.isArray(data?.prompt_template) ? data.prompt_template : []
  const systems = prompts
    .filter((item: any) => item?.role === 'system')
    .map((item: any) => convertDifyTemplate(item.text, idMap))
  const userParts = prompts
    .filter((item: any) => item?.role === 'user' || item?.role === 'assistant')
    .map((item: any) => convertDifyTemplate(item.text, idMap))
  const params = data?.model?.completion_params || {}
  const temperature = Number(params.temperature)
  const maxTokens = Number(params.max_tokens)
  return {
    modelInstanceId: '',
    systemPrompt: clip(systems.join('\n\n'), 20000),
    prompt: clip(userParts.join('\n\n'), 20000),
    outputKey: 'text',
    temperature: Number.isFinite(temperature) ? Math.max(0, Math.min(2, temperature)) : 0.7,
    maxTokens: Number.isFinite(maxTokens) ? Math.max(16, Math.min(32000, Math.round(maxTokens))) : 2000,
    parseJson: false,
  }
}

function codeConfig(data: any): Record<string, any> {
  const language = /python/i.test(String(data?.code_language || '')) ? 'python' : 'javascript'
  return {
    language,
    code: clip(String(data?.code ?? ''), 15000),
  }
}

function parseHeaderLines(raw: string, idMap: Map<string, string>): Record<string, string> {
  const headers: Record<string, string> = {}
  for (const line of String(raw || '').split(/\r?\n/)) {
    const separator = line.indexOf(':')
    if (separator <= 0) continue
    const name = line.slice(0, separator).trim()
    const value = line.slice(separator + 1).trim()
    if (name) headers[name] = clip(convertDifyTemplate(value, idMap), 2000)
  }
  return headers
}

function httpConfig(data: any, idMap: Map<string, string>): Record<string, any> {
  let body = ''
  const bodyData = data?.body?.data
  if (typeof bodyData === 'string') {
    body = bodyData
  } else if (Array.isArray(bodyData)) {
    const fields: Record<string, any> = {}
    for (const item of bodyData) {
      if (!item || typeof item !== 'object' || !item.key) continue
      const value = item.value && typeof item.value === 'object' ? item.value.value : item.value
      fields[item.key] = typeof value === 'string' ? convertDifyTemplate(value, idMap) : value
    }
    body = JSON.stringify(fields)
  } else if (bodyData && typeof bodyData === 'object') {
    body = JSON.stringify(bodyData)
  }
  const method = String(data?.method || 'GET').toUpperCase()
  return {
    method: ['GET', 'POST', 'PUT', 'PATCH', 'DELETE'].includes(method) ? method : 'GET',
    url: clip(convertDifyTemplate(data?.url || '', idMap), 4000),
    headers: parseHeaderLines(data?.headers || '', idMap),
    body: clip(convertDifyTemplate(body, idMap), 15000),
    outputKey: 'response',
  }
}

function knowledgeConfig(data: any, idMap: Map<string, string>): Record<string, any> {
  const retrieval = data?.multiple_retrieval_config || data?.single_retrieval_config || {}
  const topK = Number(retrieval.top_k)
  const scoreThreshold = Number(retrieval.score_threshold)
  return {
    capabilityRef: 'knowledge.search@v1',
    query: clip(selectorToTemplate(data?.query_variable_selector, idMap), 20000),
    topK: Number.isFinite(topK) ? Math.max(1, Math.min(50, Math.round(topK))) : 5,
    scoreThreshold: Number.isFinite(scoreThreshold) ? Math.max(0, Math.min(1, scoreThreshold)) : 0.5,
    datasetIds: Array.isArray(data?.dataset_ids) ? data.dataset_ids : [],
  }
}

function intentConfig(data: any, idMap: Map<string, string>): Record<string, any> {
  const classes = Array.isArray(data?.classes)
    ? data.classes
    : Array.isArray(data?.topics)
      ? data.topics
      : []
  const intents = classes.slice(0, 40).map((item: any) => ({
    name: clip(String(item?.name || item?.label || 'intent'), 120),
    description: '',
  }))
  const instruction = String(data?.instruction || '')
  const query = selectorToTemplate(data?.query_variable_selector, idMap)
  return {
    prompt: clip([instruction, query].filter(Boolean).join('\n'), 20000),
    intents,
  }
}

function mapOperator(value: unknown): string {
  const operator = String(value ?? '').trim().toLowerCase()
  switch (operator) {
    case 'is': case '=': case '==': case 'equal': case 'equals': return 'equals'
    case 'is not': case '≠': case '!=': case 'not equal': return 'not_equals'
    case 'contains': case 'start with': case 'end with': case 'in': case 'all of': return 'contains'
    case 'not contains': case 'not in': return 'not_contains'
    case 'is empty': case 'empty': case 'is_empty': return 'is_empty'
    case 'is not empty': case 'not empty': case 'is_not_empty': return 'is_not_empty'
    case '>': case 'greater than': return 'gt'
    case '≥': case '>=': case 'greater than or equal': return 'gte'
    case '<': case 'less than': return 'lt'
    case '≤': case '<=': case 'less than or equal': return 'lte'
    default: return 'equals'
  }
}

function conditionConfig(data: any, idMap: Map<string, string>): Record<string, any> {
  const condition = data?.cases?.[0]?.conditions?.[0]
  const operator = mapOperator(condition?.comparison_operator)
  const rawValue = condition?.value
  const right = Array.isArray(rawValue)
    ? rawValue.map((item) => String(item)).join(', ')
    : convertDifyTemplate(rawValue ?? '', idMap)
  return {
    left: clip(selectorToTemplate(condition?.variable_selector, idMap), 20000),
    operator,
    right: operator === 'is_empty' || operator === 'is_not_empty' ? '' : clip(right, 20000),
  }
}

function aggregationConfig(data: any, idMap: Map<string, string>): Record<string, any> {
  const list = Array.isArray(data?.variables) ? data.variables : []
  const assignments: any[] = []
  let index = 0
  for (const selector of list) {
    if (!Array.isArray(selector)) continue
    index += 1
    assignments.push({
      name: safeIdentifier(`var_${index}`, 'var', 60),
      value: clip(selectorToTemplate(selector, idMap), 20000),
    })
    if (assignments.length >= 40) break
  }
  return { assignments }
}

function assignerConfig(data: any, idMap: Map<string, string>): Record<string, any> {
  const target = Array.isArray(data?.assigned_variable_selector) ? data.assigned_variable_selector : []
  const name = safeIdentifier(target[target.length - 1], 'value', 60)
  return {
    assignments: [{
      name,
      value: clip(selectorToTemplate(data?.input_variable_selector, idMap), 20000),
    }],
  }
}

function loopConfig(data: any, idMap: Map<string, string>): Record<string, any> {
  if (Array.isArray(data?.iterator_selector)) {
    const limit = Number(data?.parallel_nums)
    return {
      loopType: 'array',
      items: clip(selectorToTemplate(data.iterator_selector, idMap), 20000),
      maxIterations: Number.isFinite(limit) ? Math.max(1, Math.min(1000, Math.round(limit))) : 10,
    }
  }
  const count = Number(data?.loop_count)
  return {
    loopType: 'count',
    items: '',
    maxIterations: Number.isFinite(count) ? Math.max(1, Math.min(1000, Math.round(count))) : 10,
  }
}

function toolConfig(data: any, idMap: Map<string, string>, kind = 'tool'): Record<string, any> {
  const provider = data?.provider_id || data?.provider_name || kind
  const tool = data?.tool_name || kind
  const args: Record<string, any> = {}
  const parameters = data?.tool_parameters
  if (parameters && typeof parameters === 'object') {
    for (const [key, parameter] of Object.entries(parameters)) {
      if (parameter && typeof parameter === 'object' && 'value' in (parameter as any)) {
        args[key] = convertParam((parameter as any).value, idMap)
      } else {
        args[key] = convertParam(parameter, idMap)
      }
    }
  }
  return {
    capabilityRef: clip(`dify.${safeIdentifier(provider, 'provider', 60)}.${safeIdentifier(tool, 'tool', 60)}`, 256),
    arguments: args,
  }
}

function agentConfig(data: any, idMap: Map<string, string>): Record<string, any> {
  const parameters = data?.agent_parameters || {}
  const args: Record<string, any> = {}
  for (const key of ['instruction', 'query']) {
    const parameter = parameters[key]
    if (parameter && typeof parameter === 'object' && 'value' in parameter) {
      args[key] = convertParam(parameter.value, idMap)
    }
  }
  return {
    capabilityRef: clip(`dify.agent.${safeIdentifier(data?.agent_strategy_name || 'agent', 'agent', 60)}`, 256),
    arguments: args,
  }
}

function answerConfig(data: any, idMap: Map<string, string>): Record<string, any> {
  return {
    outputs: [{ name: 'output', value: clip(convertDifyTemplate(data?.answer || '', idMap), 20000) }],
  }
}

function textConfig(data: any, idMap: Map<string, string>): Record<string, any> {
  const template = data?.template ?? selectorToTemplate(data?.variable_selector, idMap)
  return {
    operation: 'template',
    text: clip(convertDifyTemplate(template, idMap), 20000),
    find: '',
    replace: '',
  }
}

function jsonConfig(data: any, idMap: Map<string, string>): Record<string, any> {
  const input = Array.isArray(data?.query)
    ? selectorToTemplate(data.query, idMap)
    : data?.variable
      ? selectorToTemplate(data.variable, idMap)
      : selectorToTemplate(data?.query_variable_selector, idMap)
  return {
    mode: 'parse',
    input: clip(input, 20000),
    outputKey: 'data',
  }
}

function resolveDifyType(difyType: string, nodeType: string): DagNodeType | null {
  if (nodeType === 'custom-note' || !difyType) return null
  switch (difyType) {
    case 'start': return 'start'
    case 'trigger': return 'start'
    case 'end': return 'end'
    case 'llm': return 'llm'
    case 'answer': return 'output'
    case 'code': return 'code'
    case 'template-transform':
    case 'document-extractor': return 'text'
    case 'http-request': return 'http'
    case 'knowledge-retrieval':
    case 'knowledge-index':
    case 'datasource': return 'knowledge'
    case 'question-classifier': return 'intent'
    case 'if-else': return 'condition'
    case 'variable-aggregator':
    case 'variable-assigner':
    case 'assigner': return 'setvariable'
    case 'iteration':
    case 'loop': return 'loop'
    case 'tool': return 'tool'
    case 'agent': return 'tool'
    case 'parameter-extractor':
    case 'list-operator': return 'json'
    default: return 'text'
  }
}

function buildDifyConfig(difyType: string, data: any, idMap: Map<string, string>): Record<string, any> {
  switch (difyType) {
    case 'start': return startConfig(data, false)
    case 'end': return endConfig(data, idMap)
    case 'llm': return llmConfig(data, idMap)
    case 'answer': return answerConfig(data, idMap)
    case 'code': return codeConfig(data)
    case 'template-transform':
    case 'document-extractor': return textConfig(data, idMap)
    case 'http-request': return httpConfig(data, idMap)
    case 'knowledge-retrieval':
    case 'knowledge-index':
    case 'datasource': return knowledgeConfig(data, idMap)
    case 'question-classifier': return intentConfig(data, idMap)
    case 'if-else': return conditionConfig(data, idMap)
    case 'variable-aggregator':
    case 'variable-assigner': return aggregationConfig(data, idMap)
    case 'assigner': return assignerConfig(data, idMap)
    case 'iteration':
    case 'loop': return loopConfig(data, idMap)
    case 'tool': return toolConfig(data, idMap)
    case 'agent': return agentConfig(data, idMap)
    case 'parameter-extractor':
    case 'list-operator': return jsonConfig(data, idMap)
    default: return { operation: 'template', text: clip(String(data?.title || ''), 500), difyType }
  }
}

interface DifyFlattenContext {
  rawNodes: any[]
  rawEdges: any[]
  children: Map<string, any[]>
  idMap: Map<string, string>
  included: Set<string>
  typeById: Map<string, DagNodeType>
  dataById: Map<string, any>
  nodes: DagNode[]
  positions: Record<string, DagFlowPoint>
  edges: DagEdge[]
  seenEdges: Set<string>
  containerExits: Map<string, string[]>
  startOldId: string
  usesSysQuery: boolean
}

function difyData(node: any): any {
  return node?.data && typeof node.data === 'object' ? node.data : {}
}

function difyParentId(node: any): string | null {
  const parent = node?.parentId ?? difyData(node).parentId
  return parent == null || parent === '' ? null : String(parent)
}

function difyNodeType(node: any): string {
  return String(difyData(node).type || '')
}

function isDifyPseudoStart(node: any): boolean {
  const type = difyNodeType(node)
  const rawType = String(node?.type || '')
  return type === 'iteration-start' || type === 'loop-start'
    || rawType === 'custom-iteration-start' || rawType === 'custom-loop-start'
}

function isDifyNote(node: any): boolean {
  return String(node?.type || '') === 'custom-note' || !difyNodeType(node)
}

function addDifyEdge(
  ctx: DifyFlattenContext,
  source: string,
  target: string,
  sourcePort: DagEdge['sourcePort'] = 'default',
): void {
  if (!source || !target || source === target) return
  const key = `${source}|${target}|${sourcePort}`
  if (ctx.seenEdges.has(key)) return
  ctx.seenEdges.add(key)
  ctx.edges.push({ source, target, sourcePort })
}

function expandDifySources(id: string, ctx: DifyFlattenContext, seen = new Set<string>()): string[] {
  const exits = ctx.containerExits.get(id)
  if (!exits || !exits.length || seen.has(id)) return [id]
  seen.add(id)
  const result: string[] = []
  for (const exit of exits) result.push(...expandDifySources(exit, ctx, seen))
  return result
}

function difyContainerLinks(
  container: any,
  kids: any[],
  ctx: DifyFlattenContext,
): { entries: string[]; exits: string[] } {
  const kidRawIds = new Set(kids.map((kid) => String(kid.id)))
  const realKids = kids.filter((kid) => !isDifyPseudoStart(kid) && !isDifyNote(kid))
  const realRawIds = new Set(realKids.map((kid) => String(kid.id)))
  const pseudoRawIds = new Set(kids.filter(isDifyPseudoStart).map((kid) => String(kid.id)))
  const internal = ctx.rawEdges.filter((edge) => (
    kidRawIds.has(String(edge?.source ?? '')) && kidRawIds.has(String(edge?.target ?? ''))
  ))
  const entries: string[] = []
  const exits: string[] = []

  for (const edge of internal) {
    const source = String(edge.source)
    const target = String(edge.target)
    if (!pseudoRawIds.has(source) || !realRawIds.has(target)) continue
    const mapped = ctx.idMap.get(target)
    if (mapped) entries.push(mapped)
  }
  if (!entries.length) {
    const startRaw = String(difyData(container).start_node_id || '')
    if (startRaw && realRawIds.has(startRaw)) {
      const mapped = ctx.idMap.get(startRaw)
      if (mapped) entries.push(mapped)
    }
  }
  {
    // Keep disconnected body nodes as parallel entries as well.
    const incoming = new Set<string>()
    for (const edge of internal) {
      const source = String(edge.source)
      const target = String(edge.target)
      if (realRawIds.has(source) && realRawIds.has(target)) incoming.add(target)
    }
    for (const kid of realKids) {
      const raw = String(kid.id)
      if (incoming.has(raw)) continue
      const mapped = ctx.idMap.get(raw)
      if (mapped && !entries.includes(mapped)) entries.push(mapped)
    }
  }

  const outgoing = new Set<string>()
  for (const edge of internal) {
    const source = String(edge.source)
    const target = String(edge.target)
    if (realRawIds.has(source) && realRawIds.has(target)) outgoing.add(source)
  }
  for (const kid of realKids) {
    const raw = String(kid.id)
    if (outgoing.has(raw)) continue
    const mapped = ctx.idMap.get(raw)
    if (mapped) exits.push(mapped)
  }
  if (!exits.length && entries.length) exits.push(entries[entries.length - 1])

  return { entries: [...new Set(entries)], exits: [...new Set(exits)] }
}

function flattenDifyScope(parentId: string | null, ctx: DifyFlattenContext, depth = 0): void {
  if (depth > 24) return
  for (const rawNode of ctx.rawNodes) {
    if (!rawNode || typeof rawNode !== 'object' || rawNode.id == null) continue
    if (difyParentId(rawNode) !== parentId) continue
    if (isDifyNote(rawNode) || isDifyPseudoStart(rawNode)) continue
    const oldId = String(rawNode.id)
    const id = ctx.idMap.get(oldId)
    if (!id) continue
    const data = difyData(rawNode)
    const difyType = String(data.type || '')
    let nodeType = resolveDifyType(difyType, String(rawNode.type || ''))
    if (!nodeType) continue
    if (difyType === 'start' && oldId !== ctx.startOldId) nodeType = 'text'
    let config: Record<string, any>
    if (difyType === 'start' && nodeType === 'start') {
      config = startConfig(data, ctx.usesSysQuery)
    } else if (difyType === 'start') {
      config = { operation: 'template', text: clip(String(data.title || 'start'), 500) }
    } else {
      config = buildDifyConfig(difyType, data, ctx.idMap)
    }
    ctx.nodes.push({
      id,
      type: nodeType,
      title: clip(String(data.title || ''), 120) || nodeType,
      config,
    })
    ctx.included.add(id)
    ctx.typeById.set(id, nodeType)
    ctx.dataById.set(id, data)
    const point = rawNode.positionAbsolute || rawNode.position
    if (point && Number.isFinite(Number(point.x)) && Number.isFinite(Number(point.y))) {
      ctx.positions[id] = { x: Number(point.x), y: Number(point.y) }
    }

    const kids = ctx.children.get(oldId)
    if (kids && kids.length) {
      flattenDifyScope(oldId, ctx, depth + 1)
      const links = difyContainerLinks(rawNode, kids, ctx)
      for (const entry of links.entries) addDifyEdge(ctx, id, entry)
      if (links.exits.length) ctx.containerExits.set(id, links.exits)
      else if (links.entries.length) ctx.containerExits.set(id, links.entries.slice(-1))
    }
  }
}

export function convertDifyDsl(dsl: any, fallbackName: string): ParsedDagFlow | null {
  const graph = dsl?.workflow?.graph
  const rawNodes: any[] = Array.isArray(graph?.nodes) ? graph.nodes : []
  if (!rawNodes.length) return null
  const rawEdges: any[] = Array.isArray(graph?.edges) ? graph.edges : []

  const allNodes = rawNodes.filter((node) => node && typeof node === 'object' && node.id != null)
  if (!allNodes.length) return null

  const usedIds = new Set<string>()
  const idMap = new Map<string, string>()
  for (const rawNode of allNodes) {
    const oldId = String(rawNode.id)
    if (idMap.has(oldId)) continue
    idMap.set(oldId, uniqueIdentifier(safeIdentifier(oldId, 'n'), usedIds))
  }

  const children = new Map<string, any[]>()
  for (const rawNode of allNodes) {
    const parent = difyParentId(rawNode)
    if (parent == null) continue
    const list = children.get(parent) || []
    list.push(rawNode)
    children.set(parent, list)
  }

  const usesSysQuery = allNodes.some((node) => {
    try {
      return JSON.stringify(node).includes('sys.query')
    } catch {
      return false
    }
  })
  const topStart = allNodes.find((node) => difyParentId(node) == null && difyNodeType(node) === 'start')
  const ctx: DifyFlattenContext = {
    rawNodes: allNodes,
    rawEdges,
    children,
    idMap,
    included: new Set(),
    typeById: new Map(),
    dataById: new Map(),
    nodes: [],
    positions: {},
    edges: [],
    seenEdges: new Set(),
    containerExits: new Map(),
    startOldId: topStart ? String(topStart.id) : '',
    usesSysQuery,
  }

  flattenDifyScope(null, ctx)
  if (!ctx.nodes.length) return null

  for (const rawEdge of rawEdges) {
    const rawSource = String(rawEdge?.source ?? '')
    const rawTarget = String(rawEdge?.target ?? '')
    const mappedSource = idMap.get(rawSource)
    const mappedTarget = idMap.get(rawTarget)
    if (!mappedSource || !mappedTarget) continue
    if (!ctx.included.has(mappedSource) || !ctx.included.has(mappedTarget)) continue
    const sources = expandDifySources(mappedSource, ctx)
    for (const source of sources) {
      if (source === mappedTarget) continue
      let sourcePort: DagEdge['sourcePort'] = 'default'
      if (ctx.typeById.get(source) === 'condition') {
        const handle = String(rawEdge?.sourceHandle ?? '')
        const cases = ctx.dataById.get(source)?.cases
        const firstCase = Array.isArray(cases) && cases.length ? String(cases[0]?.case_id ?? cases[0]?.id ?? 'true') : 'true'
        sourcePort = handle === 'true' || handle === firstCase ? 'true' : 'false'
      }
      addDifyEdge(ctx, source, mappedTarget, sourcePort)
    }
  }

  const finalized = finalizeImportedGraph(ctx.nodes, ctx.edges, ctx.positions)
  if (!finalized.nodes.some((node) => node.type === 'start')) return null
  if (!finalized.nodes.some((node) => node.type === 'end')) return null

  const name = clip(String(dsl?.app?.name || fallbackName || 'Dify workflow'), 120)
  const description = String(dsl?.app?.description || '')
  return {
    name,
    description,
    whenToUse: description,
    timeoutMs: 300000,
    graph: finalized,
    positions: ctx.positions,
  }
}

export function parseDifyYaml(text: string, fallbackName: string): ParsedDagFlow | null {
  let payload: any
  try {
    payload = parseYaml(text)
  } catch {
    return null
  }
  if (!isDifyDsl(payload)) return null
  return convertDifyDsl(payload, fallbackName)
}
