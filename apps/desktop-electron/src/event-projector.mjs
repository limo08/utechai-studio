// Projects native DSH Runtime Host journal events into UTECH ExecutionEventV3.
// Mirrors services/chat-api/app/dsh_runtime/event_mapper.py and
// services/chat-api/app/dsh_runtime/events/projection.py.

const NATIVE_EVENT_TYPES = new Map(Object.entries({
  'compaction/start': 'context.compaction.started',
  'compaction/end': 'context.compaction.completed',
  'assistant/chunk': 'agent.message.delta',
  'assistant/message': 'agent.message.completed',
  'tool/call': 'tool.call.started',
  'tool/result': 'tool.call.completed',
  'tool/code-dispatch-start': 'tool.call.started',
  'tool/code-dispatch': 'tool.call.completed',
  'skill/selected': 'skill.selected',
  'approval/asked': 'tool.approval.requested',
  'approval/decided': 'tool.approval.decided',
  'turn/start': 'turn.started',
  'turn/end': 'turn.completed',
  'step/start': 'agent.step.started',
  'step/end': 'agent.step.completed',
  'agent/status': 'session.status.changed',
  'tool-workflow/run-start': 'workflow.run.started',
  'tool-workflow/agent-start': 'workflow.agent.started',
  'tool-workflow/agent-end': 'workflow.agent.completed',
  'tool-workflow/run-end': 'workflow.run.completed',
}))

const WORKFLOW_RUN_END_TYPES = new Map(Object.entries({
  completed: 'workflow.run.completed',
  cancelled: 'workflow.run.cancelled',
  error: 'workflow.run.failed',
}))

const REPLY_DECIDERS = new Set([
  'turn.completed', 'turn.started', 'runtime.failed', 'model.request.failed',
  'tool.call.started', 'tool.call.completed', 'agent.step.started',
  'agent.message.completed', 'agent.message.delta',
])

function asObject(value) {
  return value !== null && typeof value === 'object' && !Array.isArray(value) ? value : {}
}

function parseArguments(value) {
  if (value !== null && typeof value === 'object' && !Array.isArray(value)) return value
  try {
    const parsed = JSON.parse(String(value ?? '{}'))
    return parsed !== null && typeof parsed === 'object' && !Array.isArray(parsed) ? parsed : { value: parsed }
  } catch {
    return { _raw: String(value ?? '').slice(0, 1000) }
  }
}

function messageBlocks(payload) {
  const message = asObject(payload.message)
  return Array.isArray(message.content) ? message.content.filter(block => block !== null && typeof block === 'object') : []
}

function messageText(payload) {
  const message = asObject(payload.message)
  if (typeof message.content === 'string') return message.content
  return messageBlocks(payload)
    .filter(block => block.type === 'text')
    .map(block => String(block.text ?? ''))
    .join('')
}

function messageHasToolCall(payload) {
  return messageBlocks(payload).some(block => block.type === 'tool-call')
}

function deltaText(payload) {
  const chunk = asObject(payload.chunk)
  return chunk.type === 'text-delta' ? String(chunk.text ?? '') : ''
}

function toolResultCallId(payload) {
  const message = asObject(payload.message)
  const source = asObject(message.source)
  if (source.callId) return String(source.callId)
  for (const block of Array.isArray(message.content) ? message.content : []) {
    if (block !== null && typeof block === 'object' && block.toolCallId) return String(block.toolCallId)
  }
  return String(payload.callId ?? '')
}

function toolResult(payload) {
  if (payload.codeDispatch) {
    const texts = (Array.isArray(payload.content) ? payload.content : [])
      .filter(part => part !== null && typeof part === 'object' && part.type === 'text')
      .map(part => String(part.text ?? ''))
    const summary = texts.filter(Boolean).join('\n').trim().slice(0, 1000)
    let decoded = null
    if (texts.length === 1) {
      try { decoded = JSON.parse(texts[0]) } catch { decoded = null }
    }
    const isError = Boolean(payload.isError)
    return { ok: !isError, summary: isError ? '' : summary, error: isError ? summary : '', value: decoded }
  }
  const message = asObject(payload.message)
  const texts = []
  let isError = Boolean(message.error || message.isError)
  for (const block of Array.isArray(message.content) ? message.content : []) {
    if (block === null || typeof block !== 'object') continue
    if (block.type === 'text') texts.push(String(block.text ?? ''))
    else if (block.type === 'tool-result') {
      isError = isError || Boolean(block.isError)
      for (const part of Array.isArray(block.content) ? block.content : []) {
        if (part !== null && typeof part === 'object' && part.type === 'text') texts.push(String(part.text ?? ''))
      }
    }
  }
  const summary = texts.filter(Boolean).join('\n').trim().slice(0, 1000)
  let decoded = null
  if (texts.length === 1) {
    try { decoded = JSON.parse(texts[0]) } catch { decoded = null }
  }
  return { ok: !isError, summary: isError ? '' : summary, error: isError ? summary : '', value: decoded }
}

function resultArtifacts(value) {
  if (value === null || typeof value !== 'object' || Array.isArray(value)) return []
  const candidates = []
  if (value.artifact !== null && typeof value.artifact === 'object' && !Array.isArray(value.artifact)) {
    candidates.push(value.artifact)
  }
  for (const item of Array.isArray(value.documents) ? value.documents : []) {
    if (item !== null && typeof item === 'object' && !Array.isArray(item)) candidates.push(item)
  }
  const result = []
  const seen = new Set()
  for (const item of candidates) {
    const lifecycle = String(item.lifecycle || '').trim().toLowerCase()
    const visibility = String(item.visibility || '').trim().toLowerCase()
    if (lifecycle === 'intermediate' || visibility === 'internal') continue
    const marker = String(item.object_path || '') || String(item.url || item.filename || '')
    if (!marker || seen.has(marker)) continue
    seen.add(marker)
    result.push({ ...item })
  }
  return result
}

function modelFailure(data) {
  const chunk = asObject(data.chunk)
  if (chunk.type !== 'finish') return null
  const reason = asObject(chunk.reason)
  if (reason.kind !== 'error') return null
  const failure = asObject(reason.failure)
  const nativeCode = String(failure.code || 'model_provider_failed')
  const code = nativeCode.toLowerCase().replace(/_/g, '.')
  const nonRetryable = ['auth', 'scope', 'configuration', 'invalid.request']
  const details = {}
  for (const [key, value] of Object.entries(failure)) {
    if (key !== 'message' && key !== 'code') details[key] = value
  }
  return {
    code,
    message: String(failure.message || 'model request failed'),
    retryable: !nonRetryable.some(value => code.includes(value)),
    details,
  }
}

function toKernelEvent(native) {
  const cursor = Number(native?.cursor)
  const nativeType = String(native?.nativeType || '')
  const time = Number(native?.time)
  const data = asObject(native?.data)
  if (!Number.isInteger(cursor) || cursor < 1 || !nativeType) {
    throw new Error('malformed DSH event envelope')
  }
  let payload = { ...data }
  let type = NATIVE_EVENT_TYPES.get(nativeType) || 'kernel.native.event'
  if (nativeType === 'tool/code-dispatch-start') {
    payload = {
      callId: String(data.subCallId || ''),
      parentCallId: String(data.parentCallId || ''),
      rootCallId: String(data.rootCallId || ''),
      name: String(data.name || 'tool'),
      arguments: data.arguments || {},
      codeDispatch: true,
    }
  } else if (nativeType === 'tool/code-dispatch') {
    payload = {
      callId: String(data.subCallId || ''),
      parentCallId: String(data.parentCallId || ''),
      rootCallId: String(data.rootCallId || ''),
      name: String(data.name || 'tool'),
      arguments: data.arguments || {},
      isError: Boolean(data.isError),
      content: data.content || [],
      codeDispatch: true,
    }
  } else if (nativeType === 'tool-workflow/run-end') {
    type = WORKFLOW_RUN_END_TYPES.get(String(data.stopReason || '')) || 'workflow.run.failed'
  } else if (nativeType === 'assistant/chunk') {
    const failure = modelFailure(data)
    if (failure) {
      type = 'model.request.failed'
      payload = failure
    }
  }
  if (native.nativeSeq !== undefined && native.nativeSeq !== null) payload.native_seq = native.nativeSeq
  return { cursor, nativeType, time: Number.isFinite(time) ? time : Date.now(), type, payload }
}

export class DshEventProjector {
  constructor({ sessionId }) {
    this.sessionId = String(sessionId || '')
    this.toolCalls = new Map()
    this.pendingReply = []
    this.seq = 0
    this.lastNativeCursor = 0
  }

  /** Feed one native event and return zero or more V3 rows. */
  push(native) {
    const event = toKernelEvent(native)
    this.lastNativeCursor = Math.max(this.lastNativeCursor, event.cursor)
    const rows = []
    this.#consume(event, rows)
    return rows
  }

  drain() {
    const rows = []
    if (this.pendingReply.length === 0) return rows
    const [first, ...rest] = this.pendingReply
    this.pendingReply = []
    this.#emitProjected(first, 'commentary', rows)
    for (const held of rest) this.#emitProjected(held, null, rows)
    return rows
  }

  #consume(event, rows) {
    if (this.pendingReply.length === 0) {
      if (this.#isReplyCandidate(event)) {
        this.pendingReply.push(event)
        return
      }
      this.#emitProjected(event, null, rows)
      if (REPLY_DECIDERS.has(event.type) && event.type !== 'agent.message.completed') {
        // No-op: helper kept for symmetry with TurnReplyBuffer.
      }
      return
    }
    if (!this.#decidesReply(event)) {
      this.pendingReply.push(event)
      return
    }
    const final = event.type === 'turn.completed' && this.#turnSucceeded(event)
    const kind = final ? 'final_answer' : 'commentary'
    const [first, ...rest] = this.pendingReply
    this.pendingReply = []
    this.#emitProjected(first, kind, rows)
    for (const held of rest) this.#emitProjected(held, null, rows)
    this.#consume(event, rows)
  }

  #isReplyCandidate(event) {
    if (event.type !== 'agent.message.completed') return false
    return Boolean(messageText(event.payload).trim()) && !messageHasToolCall(event.payload)
  }

  #turnSucceeded(event) {
    const reason = event.payload.reason
    const kind = String(asObject(reason).kind ?? reason ?? 'stop')
    return !['aborted', 'cancelled', 'user', 'error'].includes(kind)
  }

  #decidesReply(event) {
    return REPLY_DECIDERS.has(event.type)
  }

  #emitProjected(event, assistantKind, rows) {
    const projected = this.#project(event, assistantKind)
    if (!projected) return
    const seq = ++this.seq
    const row = {
      v: 3,
      event_id: `desktop-v3:${this.sessionId}:${event.cursor}:${seq}`,
      id: `desktop-v3:${this.sessionId}:${event.cursor}:${seq}`,
      ts: event.time,
      type: projected.type,
      revision: Math.max(1, event.cursor),
      stream_seq: seq,
      stream_seq_end: seq,
      payload: projected.payload,
    }
    if (projected.item_kind) row.item_kind = projected.item_kind
    if (projected.item_id) row.item_id = projected.item_id
    rows.push(row)
  }

  #project(event, assistantKind) {
    const eventType = event.type
    const payload = event.payload

    if (eventType === 'turn.started') {
      return { type: 'run.started', payload: { kernel: 'dsh', source: 'desktop' } }
    }
    if (eventType === 'context.compaction.started' || eventType === 'context.compaction.completed') {
      const started = eventType.endsWith('.started')
      const failed = Boolean(payload.error)
      return {
        type: started ? 'item.started' : (failed ? 'item.failed' : 'item.completed'),
        item_kind: 'activity',
        item_id: `compaction:${payload.compactionId ?? 'manual'}`,
        payload: {
          category: 'compaction',
          label: started ? 'context.compacting' : (failed ? 'context.compactionFailed' : 'context.compacted'),
        },
      }
    }
    if (eventType === 'skill.selected') {
      const sourceId = String(payload.sourceId || payload.source_id || '').trim()
      const skillName = String(payload.displayName || payload.display_name || '').trim()
      const sourceScope = String(payload.sourceScope || payload.source_scope || '').trim()
      const selectionMode = String(payload.selectionMode || payload.selection_mode || 'manual').trim()
      if (!sourceId || !skillName || !['personal', 'organization'].includes(sourceScope)
          || !['manual', 'automatic'].includes(selectionMode)) return null
      return {
        type: 'item.completed',
        item_kind: 'activity',
        item_id: `selected-skill:${sourceId}`,
        payload: {
          category: 'skill', source_id: sourceId, skill_name: skillName,
          source_scope: sourceScope, selection_mode: selectionMode,
        },
      }
    }
    if (eventType === 'agent.message.delta') {
      const text = deltaText(payload)
      if (!text) return null
      return {
        type: 'item.delta',
        item_kind: 'final_answer',
        item_id: this.#assistantItemId(payload),
        payload: { text, provisional: true },
      }
    }
    if (eventType === 'agent.message.completed') {
      const text = messageText(payload)
      const hasToolCall = messageHasToolCall(payload)
      if (hasToolCall || assistantKind === 'commentary') {
        if (!text) return null
        return {
          type: 'item.completed',
          item_kind: 'commentary',
          item_id: this.#assistantItemId(payload),
          payload: {
            text, source: 'model',
            reason: hasToolCall ? 'tool_call' : 'turn_continues',
            retract_provisional: true,
          },
        }
      }
      return {
        type: 'item.completed',
        item_kind: 'final_answer',
        item_id: this.#assistantItemId(payload),
        payload: { text, provisional: false },
      }
    }
    if (eventType === 'tool.call.started') {
      const callId = String(payload.callId || `cursor-${event.cursor}`)
      const name = String(payload.name || 'tool')
      if (name === 'skill') {
        this.toolCalls.set(callId, { name, internal: true })
        return null
      }
      const toolPayload = {
        callId,
        name,
        display_name: name,
        plugin_name: '',
        plugin_version: '',
        plugin_spec: '',
        description: '',
        risk_level: String(payload.risk_level || ''),
        args: parseArguments(payload.arguments),
        status: 'running',
      }
      this.toolCalls.set(callId, toolPayload)
      return { type: 'item.started', item_kind: 'tool', item_id: callId, payload: { ...toolPayload } }
    }
    if (eventType === 'tool.call.completed') {
      const callId = toolResultCallId(payload) || `cursor-${event.cursor}`
      const started = this.toolCalls.get(callId)
      this.toolCalls.delete(callId)
      if (started?.internal) return null
      const name = String(started?.name || payload.name || 'tool')
      const { ok, summary, error, value } = toolResult(payload)
      const resultPayload = {
        callId,
        name,
        display_name: String(started?.display_name || name),
        plugin_name: '',
        plugin_version: '',
        plugin_spec: '',
        description: '',
        risk_level: String(started?.risk_level || ''),
        args: started?.args && typeof started.args === 'object' && !Array.isArray(started.args) ? started.args : {},
        status: ok ? 'succeeded' : 'failed',
        ok,
      }
      if (summary) resultPayload.result_summary = summary
      if (error) resultPayload.error = error
      const artifacts = resultArtifacts(value)
      if (artifacts.length) resultPayload.artifacts = artifacts
      return {
        type: ok ? 'item.completed' : 'item.failed',
        item_kind: 'tool',
        item_id: callId,
        payload: resultPayload,
      }
    }
    if (eventType === 'tool.approval.requested') {
      return {
        type: 'item.started',
        item_kind: 'approval',
        item_id: String(payload.id || ''),
        payload: {
          source: 'dsh-local',
          approval_id: String(payload.id || ''),
          tool_name: String(payload.toolName || 'tool'),
          display_name: String(payload.toolName || 'tool'),
          call_id: String(payload.callId || ''),
          reason: String(payload.reason || ''),
          status: 'pending',
          created_at: event.time,
        },
      }
    }
    if (eventType === 'tool.approval.decided') {
      return {
        type: 'item.completed',
        item_kind: 'approval',
        item_id: String(payload.id || ''),
        payload: {
          approval_id: String(payload.id || ''),
          outcome: String(payload.outcome || ''),
          status: 'decided',
        },
      }
    }
    if (eventType === 'model.request.failed' || eventType === 'runtime.failed') {
      if (eventType === 'runtime.failed') {
        return {
          type: 'run.failed',
          payload: {
            code: String(payload.code || 'dsh_runtime_failed'),
            message: String(payload.message || 'DSH execution failed'),
            retryable: Boolean(payload.retryable),
          },
        }
      }
      return {
        type: 'item.failed',
        item_kind: 'error',
        item_id: 'error',
        payload: {
          code: String(payload.code || 'dsh_runtime_failed'),
          message: String(payload.message || 'DSH execution failed'),
          retryable: Boolean(payload.retryable),
        },
      }
    }
    if (eventType === 'turn.completed') {
      const reason = payload.reason
      const reasonKind = String(asObject(reason).kind ?? reason ?? 'stop')
      let type = 'run.completed'
      if (['aborted', 'cancelled', 'user'].includes(reasonKind)) type = 'run.cancelled'
      else if (reasonKind === 'error') type = 'run.failed'
      return { type, payload: { reason: reasonKind } }
    }
    return null
  }

  #assistantItemId(payload) {
    const turn = Number(payload.turn || 0)
    const step = Number(payload.step || 0)
    return `assistant:${turn}:${step}`
  }
}
