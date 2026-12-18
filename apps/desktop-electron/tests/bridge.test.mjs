import assert from 'node:assert/strict'
import { createServer } from 'node:http'
import { existsSync } from 'node:fs'
import { mkdtemp, mkdir, realpath, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { randomBytes } from 'node:crypto'
import { fileURLToPath } from 'node:url'
import test from 'node:test'
import { DesktopBridge } from '../src/bridge.mjs'
import { RuntimeClient } from '../src/runtime-client.mjs'
import { RuntimeHostManager } from '../src/runtime-host.mjs'
import { SettingsStore } from '../src/settings.mjs'

const hostDir = fileURLToPath(new URL('../../../services/chat-api/dsh/runtime-host', import.meta.url))

test('creates a local Code session, streams a turn, and projects V3 events to the server', async (t) => {
  if (!existsSync(join(hostDir, 'node_modules', '@deepseek-ai', 'dsh'))) {
    t.skip('DSH Runtime Host dependencies are not installed')
    return
  }
  const root = await mkdtemp(join(tmpdir(), 'utech-desktop-bridge-'))
  const projectDir = join(root, 'project')
  await mkdir(projectDir)
  const modelServer = createServer(async (request, response) => {
    for await (const _ of request) { /* drain */ }
    response.writeHead(200, { 'content-type': 'application/x-ndjson' })
    response.end([
      JSON.stringify({ type: 'text-delta', text: 'BRIDGE_OK' }),
      JSON.stringify({ type: 'finish', reason: { kind: 'stop' } }),
    ].join('\n') + '\n')
  })
  await new Promise(resolve => modelServer.listen(0, '127.0.0.1', resolve))
  const modelUrl = `http://127.0.0.1:${modelServer.address().port}/model`
  const token = randomBytes(32).toString('hex')
  const settingsStore = new SettingsStore(join(root, 'settings.json'))
  settingsStore.load()
  settingsStore.configureServer('https://utech.example.com')
  settingsStore.update({ user_id: 'u-1', auth_token: 'auth-token' })
  const hostManager = new RuntimeHostManager({
    hostDir,
    storageRoot: join(root, 'storage'),
    logPath: join(root, 'host.log'),
    token,
  })
  const runtimeClient = new RuntimeClient()
  const postedTurns = []
  const fakeServerApi = {
    async authMe() {
      return { mainId: 'tenant-a', userId: 'u-1' }
    },
    async runtimeProfile({ profileVersion }) {
      return {
        profile_version: profileVersion || 'rp-bridge',
        model_instance_id: 'model-a',
        model_profile: {
          profileVersion: profileVersion || 'rp-bridge',
          subjectUserId: 'u-1',
          modelInstanceId: 'model-a',
          modelName: 'test-model',
          gatewayUrl: modelUrl,
          accessToken: 'model-token',
        },
      }
    },
    async commitSession(identity, title) {
      return { conversation_id: 'conv-1', binding_id: 'bind-1', identity, title }
    },
    async startTurn(_sessionId, payload) {
      return { conversation_id: 'conv-1', message_id: payload.messageId }
    },
    async postTurnEvents(_sessionId, payload) {
      postedTurns.push(...payload.events)
      return { cursor: 0, terminal: payload.events.some(event => event.type.startsWith('run.')) }
    },
    async cancelTurn() { return { cancelled: true, already_terminal: false } },
    async updateGitState() { return { updated: true } },
    async recordQuestionAnswer() { return { recorded: true } },
    clearCache() {},
    releaseInfo: async () => null,
  }
  const events = []
  const bridge = new DesktopBridge({
    settingsStore,
    hostManager,
    runtimeClient,
    serverApi: fakeServerApi,
    paths: { permissionConfigPath: join(root, 'code-permissions.toml'), worktreesRoot: join(root, 'worktrees') },
    dialogs: { showOpenDialog: async () => ({ canceled: false, filePaths: [projectDir] }) },
    emit: (name, payload) => events.push({ name, payload }),
    appVersion: () => '0.1.0',
  })
  try {
    const workspace = await bridge.invoke('dshWorkspace', 'select', [])
    assert.equal(await realpath(workspace.path), await realpath(projectDir))
    assert.ok(workspace.workspace_id)

    const session = await bridge.invoke('dshWorkspace', 'createCodeSession',
      [workspace.workspace_id, 'draft-1', 'My project', undefined, false, 'HEAD', 'ask'])
    assert.equal(session.preset_id, 'code')
    assert.equal(session.conversation_id, 'conv-1')
    assert.equal(session.worktree, false)

    await bridge.invoke('dshCodeSession', 'subscribe', [session.kernel_session_id, -1])
    const terminalPromise = new Promise(resolve => {
      const check = () => {
        if (events.some(item => item.name === 'dsh-code-event'
          && item.payload.sessionId === session.kernel_session_id
          && item.payload.event.type === 'run.completed')) resolve()
        else setTimeout(check, 25)
      }
      check()
    })
    const started = await bridge.invoke('dshCodeSession', 'send', [session.kernel_session_id, 'Reply OK', 'ask'])
    assert.equal(started.accepted, true)
    await terminalPromise
    await new Promise(resolve => setTimeout(resolve, 100))

    const rendererEvents = events.filter(item => item.name === 'dsh-code-event'
      && item.payload.sessionId === session.kernel_session_id).map(item => item.payload.event)
    assert.ok(rendererEvents.some(event => event.item_kind === 'final_answer' && event.payload.text === 'BRIDGE_OK'))
    assert.ok(rendererEvents.some(event => event.type === 'run.completed'))
    assert.ok(postedTurns.some(event => event.item_kind === 'final_answer'))
    assert.ok(postedTurns.some(event => event.type === 'run.completed'))
    assert.equal(new Set(rendererEvents.map(event => event.stream_seq)).size, rendererEvents.length)

    const summary = await bridge.invoke('dshCodeSession', 'summary', [session.kernel_session_id])
    assert.equal(summary.git_available, false)
  } finally {
    await hostManager.stop()
    bridge.dispose()
    modelServer.closeAllConnections()
    await new Promise(resolve => modelServer.close(resolve))
    await rm(root, { recursive: true, force: true, maxRetries: 10, retryDelay: 100 })
  }
})
