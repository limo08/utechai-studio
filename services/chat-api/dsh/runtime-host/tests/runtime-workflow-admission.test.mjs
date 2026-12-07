import assert from 'node:assert/strict'
import { mkdtemp, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import test from 'node:test'

import { KernelRuntime } from '../src/kernel-runtime.mjs'
import {
  modelProfile,
  ndjson,
  requestBody,
  waitFor,
  withModelServer,
} from './support/runtime-admission.mjs'

test('enterprise runtime starts a workflow and records phases, agents, and result', async () => {
  const root = await mkdtemp(join(tmpdir(), 'askai-runtime-workflow-admission-'))
  const calls = []
  try {
    await withModelServer(async (request, response) => {
      const body = await requestBody(request)
      calls.push(body)
      const transcript = JSON.stringify(body.messages)
      if (transcript.includes('WF_CHILD_MARKER')) {
        return ndjson(response, [
          { type: 'text-delta', text: 'WF_CHILD_RESULT' },
          { type: 'finish', reason: { kind: 'stop' } },
        ])
      }
      return ndjson(response, [
        { type: 'text-delta', text: 'UNEXPECTED_PARENT_CALL' },
        { type: 'finish', reason: { kind: 'stop' } },
      ])
    }, async baseUrl => {
      const profile = modelProfile(`${baseUrl}/model`)
      const runtime = new KernelRuntime({
        runtimeId: 'runtime-workflow-admission',
        isolationKey: 'tenant:runtime-workflow-admission',
        profileVersion: profile.profileVersion,
        storageRoot: root,
        modelProfile: profile,
      })
      try {
        await runtime.start()
        const session = await runtime.createSession({ sessionId: 'workflow-parent', cwd: root })
        assert.ok(session.modelTools.includes('workflow'))
        assert.ok(session.modelTools.includes('subagent'))

        const started = await runtime.startWorkflow({
          sessionId: 'workflow-parent',
          meta: { name: 'admission', description: 'workflow admission test' },
          script: [
            "phase('verify')",
            "const r = await agent('WF_CHILD_MARKER: reply with WF_CHILD_RESULT', { label: 'child' })",
            "log('workflow done')",
            'return { reply: r }',
          ].join('\n'),
        })
        assert.equal(started.status, 'running')

        let snapshot = started
        await waitFor(() => {
          snapshot = runtime.workflowRun('workflow-parent', started.runId).run
          return ['completed', 'failed', 'cancelled'].includes(snapshot.status)
        }, 'workflow did not settle', 20_000)

        assert.equal(snapshot.status, 'completed', snapshot.error || '')
        assert.ok(JSON.stringify(snapshot.result).includes('WF_CHILD_RESULT'))
        assert.ok(snapshot.agentsStarted >= 1)
        const types = snapshot.events.map(event => event.type)
        for (const type of ['start', 'phase', 'agent-start', 'agent-end', 'end']) {
          assert.ok(types.includes(type), `missing workflow event ${type}: ${types.join(',')}`)
        }
        assert.equal(types.filter(type => type === 'start').length, 1)
        assert.ok(calls.some(call => JSON.stringify(call.messages).includes('WF_CHILD_MARKER')))
        assert.ok(runtime.workflowRun('workflow-parent', started.runId).run.events.every(event => (
          event.data === undefined || JSON.stringify(event.data).length > 0
        )))
      } finally {
        await runtime.dispose()
      }
    })
  } finally {
    await rm(root, { recursive: true, force: true })
  }
})

test('enterprise runtime rejects a second workflow while one is active', async () => {
  const root = await mkdtemp(join(tmpdir(), 'askai-runtime-workflow-busy-'))
  try {
    const runtime = new KernelRuntime({
      runtimeId: 'runtime-workflow-busy',
      isolationKey: 'tenant:runtime-workflow-busy',
      profileVersion: 'runtime-busy-v1',
      storageRoot: root,
    })
    try {
      await runtime.start()
      await runtime.createSession({ sessionId: 'busy-parent', cwd: root })
      const started = await runtime.startWorkflow({
        sessionId: 'busy-parent',
        meta: { name: 'busy', description: 'busy workflow' },
        script: "await new Promise(resolve => setTimeout(resolve, 250)); return 'done'",
      })
      await assert.rejects(
        () => runtime.startWorkflow({
          sessionId: 'busy-parent',
          meta: { name: 'second', description: 'second workflow' },
          script: "return 'nope'",
        }),
        /active workflow run/,
      )
      const cancelled = await runtime.cancelWorkflowRun('busy-parent', started.runId, 'test cancel')
      assert.equal(cancelled.run.cancelRequested, true)
      let snapshot = cancelled.run
      await waitFor(() => {
        snapshot = runtime.workflowRun('busy-parent', started.runId).run
        return snapshot.status !== 'running'
      }, 'cancelled workflow did not settle', 10_000)
      assert.equal(snapshot.status, 'cancelled')
    } finally {
      await runtime.dispose()
    }
  } finally {
    await rm(root, { recursive: true, force: true })
  }
})
