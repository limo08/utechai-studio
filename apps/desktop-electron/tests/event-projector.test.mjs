import assert from 'node:assert/strict'
import test from 'node:test'
import { DshEventProjector } from '../src/event-projector.mjs'

const envelope = (cursor, nativeType, data = {}) => ({
  cursor, nativeType, nativeSeq: cursor, time: 1_786_764_522_000 + cursor * 1000, data,
})

test('projects a text turn into one final answer', () => {
  const projector = new DshEventProjector({ sessionId: 'dsh-a' })
  const rows = []
  rows.push(...projector.push(envelope(1, 'turn/start', { turn: 1 })))
  rows.push(...projector.push(envelope(2, 'assistant/chunk', { turn: 1, step: 0, chunk: { type: 'text-delta', text: 'Hel' } })))
  rows.push(...projector.push(envelope(3, 'assistant/chunk', { turn: 1, step: 0, chunk: { type: 'text-delta', text: 'lo' } })))
  rows.push(...projector.push(envelope(4, 'assistant/message', {
    turn: 1, step: 0, message: { content: [{ type: 'text', text: 'Hello' }] },
  })))
  rows.push(...projector.push(envelope(5, 'turn/end', { turn: 1, reason: { kind: 'stop' } })))
  assert.deepEqual(rows.map(row => row.type), [
    'run.started', 'item.delta', 'item.delta', 'item.completed', 'run.completed',
  ])
  const completed = rows.find(row => row.type === 'item.completed')
  assert.equal(completed.item_kind, 'final_answer')
  assert.equal(completed.payload.text, 'Hello')
  assert.equal(rows.at(-1).payload.reason, 'stop')
  assert.deepEqual(rows.map(row => row.stream_seq), [1, 2, 3, 4, 5])
})

test('holds a text-only assistant message as commentary when the turn continues', () => {
  const projector = new DshEventProjector({ sessionId: 'dsh-b' })
  const rows = []
  rows.push(...projector.push(envelope(1, 'turn/start', { turn: 1 })))
  rows.push(...projector.push(envelope(2, 'assistant/message', {
    turn: 1, step: 0, message: { content: [{ type: 'text', text: 'Let me check.' }] },
  })))
  rows.push(...projector.push(envelope(3, 'tool/call', { turn: 1, step: 1, callId: 'call-1', name: 'read', arguments: '{"file_path":"README.md"}' })))
  rows.push(...projector.push(envelope(4, 'tool/result', {
    turn: 1, step: 1, message: {
      source: { callId: 'call-1' },
      content: [{ type: 'tool-result', content: [{ type: 'text', text: 'file body' }] }],
    },
  })))
  rows.push(...projector.push(envelope(5, 'assistant/message', {
    turn: 1, step: 2, message: { content: [{ type: 'text', text: 'Done.' }] },
  })))
  rows.push(...projector.push(envelope(6, 'turn/end', { turn: 1, reason: { kind: 'stop' } })))
  const kinds = rows.filter(row => row.type === 'item.completed' && row.item_id?.includes('assistant'))
    .map(row => row.item_kind)
  assert.deepEqual(kinds, ['commentary', 'final_answer'])
  const toolStarted = rows.find(row => row.item_kind === 'tool' && row.type === 'item.started')
  assert.equal(toolStarted.item_id, 'call-1')
  assert.equal(toolStarted.payload.args.file_path, 'README.md')
  const toolDone = rows.find(row => row.item_kind === 'tool' && row.type === 'item.completed')
  assert.equal(toolDone.payload.result_summary, 'file body')
})

test('projects approval requests as approval items with unique stream sequence', () => {
  const projector = new DshEventProjector({ sessionId: 'dsh-c' })
  const rows = []
  rows.push(...projector.push(envelope(1, 'turn/start', {})))
  rows.push(...projector.push(envelope(2, 'approval/asked', { id: 'approval-1', toolName: 'bash', callId: 'call-9', reason: 'need access' })))
  rows.push(...projector.push(envelope(3, 'approval/decided', { id: 'approval-1', outcome: 'allowed-once' })))
  rows.push(...projector.push(envelope(4, 'turn/end', { reason: { kind: 'stop' } })))
  const approvalRows = rows.filter(row => row.item_kind === 'approval')
  assert.equal(approvalRows.length, 2)
  assert.equal(approvalRows[0].type, 'item.started')
  assert.equal(approvalRows[0].item_id, 'approval-1')
  assert.equal(approvalRows[0].payload.tool_name, 'bash')
  assert.equal(approvalRows[1].type, 'item.completed')
  assert.equal(approvalRows[1].payload.outcome, 'allowed-once')
  assert.equal(new Set(rows.map(row => row.stream_seq)).size, rows.length)
})

test('replays deterministically with identical event ids and sequence', () => {
  const events = [
    envelope(1, 'turn/start', {}),
    envelope(2, 'assistant/chunk', { turn: 1, step: 0, chunk: { type: 'text-delta', text: 'ok' } }),
    envelope(3, 'assistant/message', { turn: 1, step: 0, message: { content: [{ type: 'text', text: 'ok' }] } }),
    envelope(4, 'turn/end', { reason: { kind: 'stop' } }),
  ]
  const first = new DshEventProjector({ sessionId: 'dsh-d' })
  const second = new DshEventProjector({ sessionId: 'dsh-d' })
  const left = events.flatMap(event => first.push(event))
  const right = events.flatMap(event => second.push(event))
  assert.deepEqual(left, right)
})

test('maps cancelled turn endings to run.cancelled', () => {
  const projector = new DshEventProjector({ sessionId: 'dsh-e' })
  const rows = projector.push(envelope(1, 'turn/end', { reason: { kind: 'user' } }))
  assert.equal(rows[0].type, 'run.cancelled')
})
