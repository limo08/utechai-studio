import assert from 'node:assert/strict'
import { mkdtemp, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import test from 'node:test'

import { RuntimeHttpServer } from '../src/runtime-http-server.mjs'
import { waitFor } from './support/runtime-admission.mjs'

const TOKEN = 'runtime-delegation-test-token-0123456789abcdef'

test('Runtime Host exposes workflow runs and subagent discovery over authenticated HTTP', async () => {
  const root = await mkdtemp(join(tmpdir(), 'askai-runtime-delegation-http-'))
  const runtime = new RuntimeHttpServer({ storageRoot: join(root, 'storage'), authToken: TOKEN })
  const headers = { authorization: `Bearer ${TOKEN}`, 'content-type': 'application/json' }
  const request = async (base, path, init = {}) => {
    const response = await fetch(`${base}${path}`, { ...init, headers: { ...headers, ...init.headers } })
    const body = await response.json()
    if (response.status >= 400) throw new Error(`${response.status}: ${body.error?.message}`)
    return body
  }
  try {
    const address = await runtime.start()
    const base = `http://${address.host}:${address.port}`
    assert.equal((await fetch(`${base}/v1/runtimes`)).status, 401)

    const createdRuntime = await request(base, '/v1/runtimes', {
      method: 'POST',
      body: JSON.stringify({ isolationKey: 'delegation-http', profileVersion: 'rp-delegation-http' }),
    })
    const runtimePath = `/v1/runtimes/${createdRuntime.runtimeId}`
    const session = await request(base, `${runtimePath}/sessions`, {
      method: 'POST',
      body: JSON.stringify({ sessionId: 'http-workflow-session', presetId: 'askai-enterprise' }),
    })
    assert.equal(session.presetId, 'askai-enterprise')
    assert.ok(session.modelTools.includes('workflow'))

    const started = await request(base, `${runtimePath}/sessions/http-workflow-session/workflow-runs`, {
      method: 'POST',
      body: JSON.stringify({
        script: "phase('verify')\nlog('http workflow running')\nreturn { ok: true }",
        meta: { name: 'http-admission', description: 'http delegation admission test' },
      }),
    })
    assert.equal(started.run.status, 'running')
    assert.ok(started.run.runId)

    let snapshot = started.run
    await waitFor(() => {
      // Polling uses the same GET route the Python gateway uses.
      void request(base, `${runtimePath}/sessions/http-workflow-session/workflow-runs/${encodeURIComponent(started.run.runId)}`)
        .then(body => { snapshot = body.run })
        .catch(() => {})
      return ['completed', 'failed', 'cancelled'].includes(snapshot.status)
    }, 'HTTP workflow did not settle', 10_000)
    assert.equal(snapshot.status, 'completed')
    assert.deepEqual(snapshot.result, { ok: true })
    const types = snapshot.events.map(event => event.type)
    assert.ok(types.includes('start'))
    assert.ok(types.includes('phase'))
    assert.ok(types.includes('log'))
    assert.ok(types.includes('end'))

    const listed = await request(base, `${runtimePath}/sessions/http-workflow-session/workflow-runs`)
    assert.equal(listed.runs.length, 1)

    const subagents = await request(base, `${runtimePath}/sessions/http-workflow-session/subagents`)
    assert.deepEqual(subagents.subagents, [])
    assert.deepEqual(subagents.diagnostics, [])

    const unknownSession = await fetch(`${base}${runtimePath}/sessions/missing-session/subagents`, { headers })
    assert.equal(unknownSession.status, 400)
    const unknownRun = await fetch(
      `${base}${runtimePath}/sessions/http-workflow-session/workflow-runs/missing-run`, { headers },
    )
    assert.equal(unknownRun.status, 400)
  } finally {
    await runtime.stop()
    await rm(root, { recursive: true, force: true })
  }
})
