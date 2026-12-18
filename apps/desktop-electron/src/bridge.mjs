import { randomUUID } from 'node:crypto'
import { promises as fs } from 'node:fs'
import { join } from 'node:path'
import { DshEventProjector } from './event-projector.mjs'
import { TerminalManager } from './terminal.mjs'
import {
  listWorkspaceDirectory as listDirectoryFiles,
  previewWorkspaceFile,
} from './file-workspace.mjs'
import {
  commitChanges,
  createBranch,
  createWorktree,
  currentGitBranch,
  fileDiff as readWorkspaceFileDiff,
  gitBranchSnapshot,
  gitHeadCommit,
  gitIsRepository,
  inspectWorkspace,
  pushChanges,
  removeWorktree,
  resolveGitRef,
  switchBranch,
  workspaceSummary,
  workspaceNameFromPath,
} from './git-workspace.mjs'
import {
  ensurePermissionConfig,
  policyForPermissionMode,
  readPermissionConfig,
} from './permission-config.mjs'
import { ServerApi, ServerApiError } from './server-api.mjs'

const EMPTY_BROWSER_STATE = Object.freeze({
  session_id: 'default',
  active: false,
  visible: false,
  purpose: 'automation',
  owner: 'agent',
  url: '',
  title: '',
  loading: false,
  canGoBack: false,
  canGoForward: false,
  controllable: false,
  active_tab_id: '',
  tabs: [],
})

const CAPABILITIES = Object.freeze({
  isDesktop: true,
  localAgentControl: true,
  localSettings: true,
  embeddedBrowser: false,
  managedDownloads: true,
  localDshRuntime: true,
  localWorkspacePicker: true,
  codeExecution: true,
  codeInspector: true,
  workspaceFiles: true,
  workspaceChanges: true,
  projectTerminal: true,
  desktopUpdates: false,
})

function delay(ms, signal) {
  return new Promise(resolvePromise => {
    if (signal?.aborted) { resolvePromise(); return }
    const timer = setTimeout(() => {
      signal?.removeEventListener('abort', onAbort)
      resolvePromise()
    }, ms)
    const onAbort = () => { clearTimeout(timer); resolvePromise() }
    signal?.addEventListener('abort', onAbort, { once: true })
  })
}

function normalizeAddress(value) {
  const address = String(value || '').trim().replace(/\/+$/, '')
  if (!address) throw new Error('Enterprise service address is required')
  if (!/^https?:\/\//i.test(address)) throw new Error('Enterprise service address must start with http:// or https://')
  return address
}

function compareVersions(left, right) {
  const parse = value => String(value || '').trim().replace(/^v/i, '').split(/[.\-+]/).slice(0, 3)
    .map(part => Number.parseInt(part, 10))
  const a = parse(left)
  const b = parse(right)
  if (a.some(Number.isNaN) || b.some(Number.isNaN)) return null
  for (let index = 0; index < 3; index += 1) {
    const diff = (a[index] || 0) - (b[index] || 0)
    if (diff !== 0) return Math.sign(diff)
  }
  return 0
}

function mapWorkspace(raw) {
  return {
    workspace_id: String(raw.workspaceId),
    title: String(raw.title || ''),
    path: String(raw.path || ''),
    status: raw.status === 'missing-dir' ? 'missing-dir' : 'ok',
    session_ids: Array.isArray(raw.sessionIds) ? raw.sessionIds.map(String) : [],
    created_at: raw.createdAt || new Date().toISOString(),
    updated_at: raw.updatedAt || new Date().toISOString(),
  }
}

function sessionDto(state) {
  return {
    runtime_id: state.runtimeId,
    kernel_session_id: state.kernelSessionId,
    dsh_workspace_id: state.dshWorkspaceId,
    preset_id: 'code',
    profile_version: state.profileVersion,
    model_instance_id: state.modelInstanceId,
    conversation_id: state.conversationId || '',
    binding_id: state.bindingId || '',
    source_workspace_id: state.sourceWorkspaceId,
    ...(state.gitBranch ? { git_branch: state.gitBranch } : {}),
    source_ref: state.sourceRef || 'HEAD',
    ...(state.baseCommit ? { base_commit: state.baseCommit } : {}),
    detached_head: Boolean(state.detachedHead),
    execution_mode: state.executionMode || (state.worktree ? 'worktree' : 'local'),
    worktree: Boolean(state.worktree),
  }
}

export class DesktopBridge {
  constructor({
    settingsStore,
    hostManager,
    runtimeClient,
    serverApi,
    paths,
    dialogs,
    openPath,
    loadServiceUrl,
    emit,
    appVersion,
    isE2E = false,
  }) {
    this.settingsStore = settingsStore
    this.hostManager = hostManager
    this.runtimeClient = runtimeClient ?? null
    this.serverApi = serverApi
    this.paths = paths
    this.dialogs = dialogs || {}
    this.openPath = openPath || (async () => '')
    this.loadServiceUrl = loadServiceUrl || (async () => {})
    this.emitEvent = emit || (() => {})
    this.appVersion = appVersion || (() => '0.0.0')
    this.isE2E = isE2E
    this.runtimes = new Map()
    this.sessions = new Map()
    this.projectors = new Map()
    this.compatibilityState = { current: { level: 'unconfigured', desktop_version: this.appVersion(), checked_at: 0 } }
    this.terminals = new TerminalManager({ onEvent: event => this.emitEvent('dsh-terminal-event', event) })
    this.handlers = this.#buildHandlers()
  }

  async invoke(namespace, method, args = []) {
    const key = `${namespace}.${method}`
    const handler = this.handlers[key]
    if (!handler) throw new Error(`Unknown desktop bridge method: ${key}`)
    return await handler(...(Array.isArray(args) ? args : [args]))
  }

  #emit(name, payload) {
    try { this.emitEvent(name, payload) } catch { /* renderer may be closing */ }
  }

  settings() {
    return this.settingsStore.get()
  }

  requireAuth() {
    const settings = this.settings()
    if (!settings.auth_token) throw new Error('[UTECH_AUTH_EXPIRED] 请先登录 UTECH 账号')
    return settings
  }

  async ensureHost() {
    if (!this.hostManager) throw new Error('DSH Runtime Host is unavailable')
    const baseUrl = await this.hostManager.start()
    if (this.runtimeClient) this.runtimeClient.setHost(baseUrl, this.hostManager.token)
    return baseUrl
  }

  async tenantId() {
    const profile = await this.serverApi.authMe().catch(error => {
      if (error instanceof ServerApiError && error.status === 401) throw error
      return null
    })
    return String(profile?.mainId || '').trim() || 'desktop-local'
  }

  async ensureRuntime({ modelId, profileVersion } = {}) {
    const settings = this.requireAuth()
    await this.ensureHost()
    const profile = await this.serverApi.runtimeProfile({
      localWorkspace: true,
      ...(modelId ? { modelId } : {}),
      ...(profileVersion ? { profileVersion } : {}),
    })
    const resolvedProfileVersion = String(profile?.profile_version || profileVersion || '')
    const modelInstanceId = String(profile?.model_instance_id || '')
    const modelProfile = profile?.model_profile
    if (!resolvedProfileVersion || !modelProfile) throw new Error('Enterprise service returned an incomplete Runtime Profile')
    const tenant = await this.tenantId()
    const userId = String(settings.user_id || (await this.serverApi.authMe().catch(() => null))?.userId || '')
    const isolationKey = `desktop:${tenant}:${userId}:${this.settingsStore.deviceId()}:${resolvedProfileVersion}`.slice(0, 512)
    const cached = this.runtimes.get(isolationKey)
    if (cached) return cached
    let runtime = null
    try {
      runtime = await this.runtimeClient.discoverRuntime(isolationKey)
    } catch {
      runtime = null
    }
    if (!runtime) {
      const created = await this.runtimeClient.createRuntime({
        tenantId: tenant,
        profileVersion: resolvedProfileVersion,
        isolationKey,
        modelProfile,
      })
      runtime = {
        runtimeId: String(created.runtimeId || ''),
        profileVersion: String(created.profileVersion || resolvedProfileVersion),
        modelInstanceId: modelInstanceId || String(created.modelInstanceId || ''),
      }
    }
    const entry = {
      runtimeId: runtime.runtimeId,
      profileVersion: runtime.profileVersion || resolvedProfileVersion,
      modelInstanceId: modelInstanceId || runtime.modelInstanceId || '',
      modelId: modelId || '',
      tenantId: tenant,
      isolationKey,
    }
    if (!entry.runtimeId) throw new Error('Enterprise service could not start a local Runtime')
    this.runtimes.set(isolationKey, entry)
    return entry
  }

  async refreshCredentials(runtime, { modelId } = {}) {
    const profile = await this.serverApi.runtimeProfile({
      localWorkspace: true,
      ...(modelId ? { modelId } : {}),
      profileVersion: runtime.profileVersion,
    })
    const modelProfile = profile?.model_profile
    if (!modelProfile) throw new Error('Enterprise service returned an incomplete Runtime Profile')
    await this.runtimeClient.updateModelCredential(runtime.runtimeId, {
      gatewayUrl: modelProfile.gatewayUrl,
      accessToken: modelProfile.accessToken,
    })
    const toolProfile = modelProfile.toolProfile
    if (toolProfile && typeof toolProfile === 'object' && toolProfile.accessToken) {
      await this.runtimeClient.updateToolCredential(runtime.runtimeId, { accessToken: toolProfile.accessToken })
    }
  }

  buildTemporalContext() {
    const settings = this.settings()
    const timezone = settings.timezone || 'Asia/Shanghai'
    const now = new Date()
    const formatter = new Intl.DateTimeFormat('sv-SE', {
      timeZone: timezone,
      year: 'numeric', month: '2-digit', day: '2-digit',
      hour: '2-digit', minute: '2-digit', second: '2-digit',
      hour12: false,
    })
    const local = formatter.format(now).replace(' ', 'T')
    const offsetParts = new Intl.DateTimeFormat('en-US', { timeZone: timezone, timeZoneName: 'longOffset' })
      .formatToParts(now).find(part => part.type === 'timeZoneName')?.value || 'GMT'
    const offset = offsetParts === 'GMT' ? 'Z' : offsetParts.replace('GMT', '')
    return {
      captured_at_utc: now.toISOString(),
      user_local_time: `${local}${offset}`,
      user_timezone: timezone,
    }
  }

  policyForMode(mode) {
    return policyForPermissionMode(mode, this.paths.permissionConfigPath)
  }

  async workspaceList(runtimeId) {
    const data = await this.runtimeClient.listWorkspaces(runtimeId)
    return Array.isArray(data?.workspaces) ? data.workspaces : []
  }

  async workspacePathFor(runtimeId, workspaceId) {
    const workspaces = await this.workspaceList(runtimeId)
    const workspace = workspaces.find(item => String(item.workspaceId) === String(workspaceId))
    if (!workspace || workspace.status === 'missing-dir') {
      throw new Error('Code Session Workspace is unavailable or missing')
    }
    return String(workspace.path)
  }

  async resolveSessionState(sessionId, { create = false } = {}) {
    const id = String(sessionId || '')
    if (!id) throw new Error('Code Session is unavailable')
    let state = this.sessions.get(id)
    if (state) return state
    const runtime = await this.ensureRuntime()
    let description
    try {
      description = await this.runtimeClient.describeSession(runtime.runtimeId, id)
    } catch {
      description = null
    }
    if (!description) {
      try {
        description = await this.runtimeClient.resumeSession(runtime.runtimeId, id, 0)
      } catch {
        description = null
      }
    }
    if (!description) {
      if (!create) throw new Error('Code Session is unavailable')
      state = {
        kernelSessionId: id,
        runtimeId: runtime.runtimeId,
        profileVersion: runtime.profileVersion,
        modelInstanceId: runtime.modelInstanceId,
        dshWorkspaceId: '',
        sourceWorkspaceId: '',
        workspacePath: '',
        sourceRef: 'HEAD',
        gitBranch: undefined,
        baseCommit: undefined,
        detachedHead: false,
        executionMode: 'local',
        worktree: false,
        conversationId: '',
        bindingId: '',
        activeTurn: null,
        subscription: null,
        postChain: Promise.resolve(),
      }
      this.sessions.set(id, state)
      return state
    }
    const dshWorkspaceId = String(description.workspaceId || '')
    const workspacePath = dshWorkspaceId ? await this.workspacePathFor(runtime.runtimeId, dshWorkspaceId) : ''
    state = {
      kernelSessionId: id,
      runtimeId: runtime.runtimeId,
      profileVersion: description.profileVersion || runtime.profileVersion,
      modelInstanceId: runtime.modelInstanceId,
      dshWorkspaceId,
      sourceWorkspaceId: dshWorkspaceId,
      workspacePath,
      sourceRef: 'HEAD',
      gitBranch: undefined,
      baseCommit: undefined,
      detachedHead: false,
      executionMode: 'local',
      worktree: false,
      conversationId: '',
      bindingId: '',
      activeTurn: null,
      subscription: null,
      postChain: Promise.resolve(),
    }
    this.sessions.set(id, state)
    return state
  }

  async sessionWorkspacePath(sessionId) {
    const state = await this.resolveSessionState(sessionId)
    if (state.workspacePath) return state.workspacePath
    if (!state.dshWorkspaceId) throw new Error('Code Session Workspace is unavailable or missing')
    state.workspacePath = await this.workspacePathFor(state.runtimeId, state.dshWorkspaceId)
    return state.workspacePath
  }

  #dispatchRow(state, row) {
    this.#emit('dsh-code-event', { sessionId: state.kernelSessionId, event: row })
    const active = state.activeTurn
    if (!active) return
    const terminal = row.type === 'run.completed' || row.type === 'run.failed' || row.type === 'run.cancelled'
    if (terminal) state.activeTurn = null
    const deviceId = this.settingsStore.deviceId()
    const sessionId = state.kernelSessionId
    const messageId = active.messageId
    const post = async () => {
      try {
        await this.serverApi.postTurnEvents(sessionId, { deviceId, messageId, events: [row] })
      } catch (error) {
        console.warn('[desktop] failed to project DSH event to enterprise server', error instanceof Error ? error.message : error)
      }
    }
    state.postChain = state.postChain.then(post, post)
  }

  async startSubscription(sessionId, after = -1) {
    const state = await this.resolveSessionState(sessionId)
    if (state.subscription) await this.stopSubscription(sessionId)
    const controller = new AbortController()
    const subscription = { controller, running: true, promise: null }
    state.subscription = subscription
    let entry = this.projectors.get(sessionId)
    if (!entry) {
      entry = { projector: new DshEventProjector({ sessionId }), lastCursor: 0 }
      this.projectors.set(sessionId, entry)
    }
    try {
      const existing = await this.runtimeClient.events(state.runtimeId, sessionId, { after: 0 })
      const nativeEvents = Array.isArray(existing?.events) ? existing.events : []
      for (const native of nativeEvents) {
        const cursor = Number(native.cursor || 0)
        if (cursor <= entry.lastCursor) continue
        const rows = entry.projector.push(native)
        entry.lastCursor = Math.max(entry.lastCursor, cursor)
        for (const row of rows) {
          if (row.stream_seq <= after) continue
          if (state.activeTurn) this.#dispatchRow(state, row)
          else this.#emit('dsh-code-event', { sessionId, event: row })
        }
      }
    } catch (error) {
      console.warn('[desktop] failed to replay DSH journal', error instanceof Error ? error.message : error)
    }
    subscription.promise = this.#pumpEvents(sessionId, state, entry, subscription)
    return { subscribed: true }
  }

  async #pumpEvents(sessionId, state, entry, subscription) {
    const { controller } = subscription
    while (subscription.running && !controller.signal.aborted) {
      try {
        const stream = this.runtimeClient.streamEvents(state.runtimeId, sessionId, {
          after: entry.lastCursor,
          signal: controller.signal,
        })
        for await (const native of stream) {
          if (!subscription.running) break
          const cursor = Number(native.cursor || 0)
          if (cursor <= entry.lastCursor) continue
          const rows = entry.projector.push(native)
          entry.lastCursor = Math.max(entry.lastCursor, cursor)
          for (const row of rows) this.#dispatchRow(state, row)
        }
      } catch (error) {
        if (controller.signal.aborted || !subscription.running) break
        console.warn('[desktop] DSH event stream disconnected; retrying', error instanceof Error ? error.message : error)
      }
      if (!subscription.running || controller.signal.aborted) break
      await delay(500, controller.signal)
    }
  }

  async stopSubscription(sessionId) {
    const state = this.sessions.get(String(sessionId || ''))
    const subscription = state?.subscription
    if (!subscription) return { unsubscribed: true }
    subscription.running = false
    try { subscription.controller.abort() } catch { /* ignore */ }
    state.subscription = null
    return { unsubscribed: true }
  }

  async #disposeSessionRuntime(sessionId, state) {
    try { await this.stopSubscription(sessionId) } catch { /* ignore */ }
    this.terminals.closeSession(sessionId)
    if (state?.runtimeId && this.runtimeClient) {
      try { await this.runtimeClient.disposeSession(state.runtimeId, sessionId) } catch { /* ignore */ }
    }
  }

  #buildHandlers() {
    return {
      'pluginUi.relay': async (url) => String(url || ''),

      'capabilities.get': async () => ({ ...CAPABILITIES }),

      'settings.get': async () => this.settings(),
      'settings.update': async (next) => {
        const updated = this.settingsStore.update(next)
        this.serverApi.clearCache()
        return updated
      },

      'enterprise.connect': async (address) => {
        const url = normalizeAddress(address)
        await ServerApi.probeService(url)
        await this.#resetRuntimeState()
        await this.hostManager?.stop()
        this.runtimeClient?.clearHost()
        const settings = this.settingsStore.configureServer(url)
        this.serverApi.clearCache()
        await this.loadServiceUrl(url)
        return { settings, org_name: '', main_id: '', services_ready: true }
      },

      'compatibility.state': async () => this.compatibilityState,
      'compatibility.check': async () => {
        const assessment = await this.#checkCompatibility()
        this.compatibilityState = { current: assessment }
        this.#emit('compatibility-state', this.compatibilityState)
        return this.compatibilityState
      },

      'agent.status': async () => this.#agentStatus(),
      'agent.start': async () => {
        await this.ensureHost()
        return this.#agentStatus()
      },
      'agent.stop': async () => {
        await this.#resetRuntimeState()
        await this.hostManager?.stop()
        this.runtimeClient?.clearHost()
        return this.#agentStatus()
      },
      'agent.restart': async () => {
        await this.#resetRuntimeState()
        await this.hostManager?.stop()
        this.runtimeClient?.clearHost()
        await this.ensureHost()
        return this.#agentStatus()
      },

      'updates.state': async () => ({ phase: 'disabled', current_version: this.appVersion() }),
      'updates.check': async () => ({ phase: 'not-available', current_version: this.appVersion() }),
      'updates.download': async () => ({ phase: 'not-available', current_version: this.appVersion() }),
      'updates.install': async () => ({ installing: false }),

      'dshWorkspace.list': async () => {
        const runtime = await this.ensureRuntime()
        const workspaces = await this.workspaceList(runtime.runtimeId)
        return await Promise.all(workspaces.map(async raw => {
          const mapped = mapWorkspace(raw)
          const branch = await currentGitBranch(mapped.path).catch(() => '')
          if (branch) mapped.git_branch = branch
          return mapped
        }))
      },
      'dshWorkspace.select': async () => {
        const result = await this.dialogs.showOpenDialog({
          title: '选择本地文件夹',
          properties: ['openDirectory', 'createDirectory'],
        })
        if (!result || result.canceled || !result.filePaths?.length) return null
        const folder = result.filePaths[0]
        const runtime = await this.ensureRuntime()
        const existing = await this.workspaceList(runtime.runtimeId)
        let raw = existing.find(item => String(item.path) === String(folder))
        if (!raw) {
          raw = await this.runtimeClient.createWorkspace(runtime.runtimeId, {
            path: folder,
            title: workspaceNameFromPath(folder).slice(0, 200),
          })
        }
        const mapped = mapWorkspace(raw)
        const branch = await currentGitBranch(mapped.path).catch(() => '')
        if (branch) mapped.git_branch = branch
        return mapped
      },
      'dshWorkspace.rename': async (workspaceId, title) => {
        const runtime = await this.ensureRuntime()
        const raw = await this.runtimeClient.renameWorkspace(runtime.runtimeId, String(workspaceId), String(title))
        return mapWorkspace(raw)
      },
      'dshWorkspace.delete': async (workspaceId) => {
        const runtime = await this.ensureRuntime()
        const result = await this.runtimeClient.deleteWorkspace(runtime.runtimeId, String(workspaceId))
        return Boolean(result?.deleted)
      },
      'dshWorkspace.branches': async (workspaceId) => {
        const runtime = await this.ensureRuntime()
        const path = await this.workspacePathFor(runtime.runtimeId, String(workspaceId))
        return await gitBranchSnapshot(path)
      },
      'dshWorkspace.switchBranch': async (workspaceId, fullRef) => {
        const runtime = await this.ensureRuntime()
        const path = await this.workspacePathFor(runtime.runtimeId, String(workspaceId))
        return await switchBranch(path, String(fullRef))
      },
      'dshWorkspace.createBranch': async (workspaceId, name, sourceRef = 'HEAD') => {
        const runtime = await this.ensureRuntime()
        const path = await this.workspacePathFor(runtime.runtimeId, String(workspaceId))
        return await createBranch(path, String(name), sourceRef)
      },
      'dshWorkspace.createCodeSession': async (workspaceId, draftId, title, modelId, useWorktree = false, sourceRef = 'HEAD', permissionMode = 'ask') =>
        await this.#createCodeSession({ workspaceId, title, modelId, useWorktree, sourceRef, permissionMode }),

      'dshCodeSession.attach': async (conversationId) => await this.#attach(conversationId),
      'dshCodeSession.send': async (sessionId, text, permissionMode = 'ask', selectedSkillId = '') =>
        await this.#send(sessionId, text, permissionMode, selectedSkillId),
      'dshCodeSession.cancel': async (sessionId) => await this.#cancel(sessionId),
      'dshCodeSession.subscribe': async (sessionId, after = -1) => await this.startSubscription(sessionId, after),
      'dshCodeSession.unsubscribe': async (sessionId) => await this.stopSubscription(sessionId),
      'dshCodeSession.approvals': async (sessionId) => {
        const state = await this.resolveSessionState(sessionId)
        const data = await this.runtimeClient.approvals(state.runtimeId, state.kernelSessionId)
        const items = Array.isArray(data?.approvals) ? data.approvals : []
        return items.map(item => ({
          approval_id: String(item.approvalId),
          session_id: state.kernelSessionId,
          tool_name: String(item.toolName || ''),
          call_id: String(item.callId || ''),
          reason: String(item.reason || ''),
          created_at: Number(item.createdAt || Date.now()),
        }))
      },
      'dshCodeSession.questions': async (sessionId) => {
        const state = await this.resolveSessionState(sessionId)
        const data = await this.runtimeClient.questions(state.runtimeId, state.kernelSessionId)
        const items = Array.isArray(data?.questions) ? data.questions : []
        return items.map(item => ({
          id: String(item.id),
          sessionId: String(item.sessionId || state.kernelSessionId),
          questions: Array.isArray(item.questions) ? item.questions : [],
          createdAt: Number(item.createdAt || Date.now()),
        }))
      },
      'dshCodeSession.answerQuestion': async (sessionId, questionId, answers) => {
        const state = await this.resolveSessionState(sessionId)
        const receipt = await this.runtimeClient.answerQuestion(state.runtimeId, state.kernelSessionId, String(questionId), answers)
        const messageId = state.activeTurn?.messageId
        if (messageId) {
          try {
            await this.serverApi.recordQuestionAnswer(state.kernelSessionId, {
              device_id: this.settingsStore.deviceId(),
              message_id: messageId,
              question_id: String(questionId),
              questions: Array.isArray(receipt?.questions) ? receipt.questions : [],
              answers: Array.isArray(answers) ? answers : [],
            })
          } catch (error) {
            console.warn('[desktop] failed to persist question answer', error instanceof Error ? error.message : error)
          }
        }
        return { answered: true }
      },
      'dshCodeSession.decideApproval': async (sessionId, approvalId, decision, grantScope = 'once') => {
        const state = await this.resolveSessionState(sessionId)
        const outcome = decision === 'approved' ? 'allowed-once' : 'rejected'
        await this.runtimeClient.decideApproval(state.runtimeId, state.kernelSessionId, String(approvalId), {
          outcome,
          grantScope: grantScope === 'session' ? 'session' : 'once',
        })
        return { decided: true }
      },

      'dshCodeSession.openPermissionConfig': async () => {
        const path = ensurePermissionConfig(this.paths.permissionConfigPath)
        const error = await this.openPath(path)
        if (error) throw new Error(String(error))
        return path
      },
      'dshCodeSession.validatePermissionConfig': async () => {
        readPermissionConfig(this.paths.permissionConfigPath)
        return this.paths.permissionConfigPath
      },

      'dshCodeSession.inspect': async (sessionId) => await inspectWorkspace(await this.sessionWorkspacePath(sessionId)),
      'dshCodeSession.summary': async (sessionId) => await workspaceSummary(await this.sessionWorkspacePath(sessionId)),
      'dshCodeSession.listDirectory': async (sessionId, relativePath = '') =>
        await listDirectoryFiles(await this.sessionWorkspacePath(sessionId), relativePath),
      'dshCodeSession.previewFile': async (sessionId, relativePath) =>
        await previewWorkspaceFile(await this.sessionWorkspacePath(sessionId), relativePath),
      'dshCodeSession.fileDiff': async (sessionId, relativePath) =>
        await readWorkspaceFileDiff(await this.sessionWorkspacePath(sessionId), relativePath),
      'dshCodeSession.commit': async (sessionId, message, push = false, branchName) => {
        const state = await this.resolveSessionState(sessionId)
        const path = await this.sessionWorkspacePath(sessionId)
        const result = await commitChanges(path, message, { push: Boolean(push), branchName })
        await this.#reportGitState(state, result.branch, result.commit_hash)
        return result
      },
      'dshCodeSession.push': async (sessionId, expectedCommitHash) => {
        const state = await this.resolveSessionState(sessionId)
        const path = await this.sessionWorkspacePath(sessionId)
        const result = await pushChanges(path, expectedCommitHash)
        await this.#reportGitState(state, result.branch, result.commit_hash)
        return result
      },
      'dshCodeSession.latestTaskChanges': async () => null,
      'dshCodeSession.undoTaskChanges': async () => { throw new Error('Task change undo is not available for local Workspaces') },
      'dshCodeSession.taskFileDiff': async (_sessionId, _taskId, pathValue) => ({ path: String(pathValue || ''), diff: '', binary: false }),

      'dshCodeSession.createTerminal': async (sessionId, cols = 80, rows = 24) => {
        const cwd = await this.sessionWorkspacePath(sessionId)
        return this.terminals.create({ sessionId, cwd, cols, rows })
      },
      'dshCodeSession.writeTerminal': async (terminalId, data) => this.terminals.write(terminalId, data),
      'dshCodeSession.resizeTerminal': async (terminalId, cols, rows) => this.terminals.resize(terminalId, cols, rows),
      'dshCodeSession.closeTerminal': async (terminalId) => this.terminals.close(terminalId),

      'dshCodeSession.openPresentedFile': async () => ({ opened: false }),
      'dshCodeSession.savePresentedFile': async () => ({ saved: false }),
      'dshCodeSession.readPresentedText': async () => { throw new Error('Presented file is unavailable') },

      'browser.state': async () => ({ ...EMPTY_BROWSER_STATE }),
      'browser.capturePreview': async () => null,
      'browser.selectSession': async () => {},
      'browser.activateSession': async () => {},
      'browser.attachSurface': async () => {},
      'browser.showSurface': async () => {},
      'browser.hideSurface': async () => {},
      'browser.setSurfaceBounds': async () => {},
      'browser.show': async () => {},
      'browser.hide': async () => {},
      'browser.setBounds': async () => {},
      'browser.open': async () => {},
      'browser.history': async () => {},
      'browser.reload': async () => {},
      'browser.newTab': async () => {},
      'browser.selectTab': async () => {},
      'browser.closeTab': async () => {},
      'browser.setOwner': async () => {},

      'resources.open': async (url, purpose) => {
        let value = String(url || '').trim()
        if (!value) return
        if (value.startsWith('/')) {
          const settings = this.settings()
          if (!settings.service_url) throw new Error('Enterprise service address is not configured')
          value = new URL(value, `${settings.service_url.replace(/\/+$/, '')}/`).href
        }
        if (/^https?:\/\//i.test(value) || /^mailto:/i.test(value)) {
          await this.dialogs.openExternal?.(value)
          return
        }
        if (purpose === 'external' && /^[a-z][a-z0-9+.-]*:/i.test(value) && !/^(file|javascript|data):/i.test(value)) {
          await this.dialogs.openExternal?.(value)
          return
        }
        throw new Error('Unsupported resource URL')
      },
      'resources.saveBytes': async (filename, bytes) => {
        if (!this.dialogs.showSaveDialog) return { saved: false }
        const selected = await this.dialogs.showSaveDialog({ defaultPath: String(filename || 'download.bin') })
        if (!selected || selected.canceled || !selected.filePath) return { saved: false }
        await fs.writeFile(selected.filePath, Buffer.from(bytes))
        return { saved: true, path: selected.filePath }
      },
    }
  }

  #agentStatus() {
    return {
      running: Boolean(this.hostManager?.running),
      ws_url: this.runtimeClient?.baseUrl || '',
      user_id: this.settings().user_id,
      local_control_url: this.hostManager?.baseUrl || '',
      local_control_token: '',
    }
  }

  async #checkCompatibility() {
    const settings = this.settings()
    const desktopVersion = this.appVersion()
    const checkedAt = Date.now()
    if (!settings.service_url) {
      return { level: 'unconfigured', desktop_version: desktopVersion, checked_at: checkedAt }
    }
    try {
      const info = await this.serverApi.releaseInfo()
      const serverVersion = String(info?.source_version || '').trim()
      let level = 'unverified'
      if (serverVersion) {
        const comparison = compareVersions(desktopVersion, serverVersion)
        if (comparison === null) level = 'unverified'
        else if (comparison === 0) level = 'aligned'
        else level = comparison > 0 ? 'server-older' : 'client-older'
      }
      return {
        level,
        desktop_version: desktopVersion,
        server_version: serverVersion || undefined,
        checked_at: checkedAt,
      }
    } catch {
      return { level: 'unavailable', desktop_version: desktopVersion, checked_at: checkedAt }
    }
  }

  async #createCodeSession({ workspaceId, title, modelId, useWorktree, sourceRef, permissionMode }) {
    this.requireAuth()
    const runtime = await this.ensureRuntime({ modelId })
    const workspaces = await this.workspaceList(runtime.runtimeId)
    const source = workspaces.find(item => String(item.workspaceId) === String(workspaceId))
    if (!source || source.status === 'missing-dir') throw new Error('Code Session Workspace is unavailable or missing')
    const sourcePath = String(source.path)
    const kernelSessionId = `dsh-${randomUUID()}`
    let dshWorkspaceId = String(workspaceId)
    let workspacePath = sourcePath
    let createdWorktreePath = ''
    let createdWorkspaceId = ''
    let executionMode = 'local'
    let worktree = false
    let detachedHead = false
    let gitBranch
    let baseCommit
    const gitAvailable = await gitIsRepository(sourcePath).catch(() => false)
    if (gitAvailable) {
      const snapshot = await gitBranchSnapshot(sourcePath)
      gitBranch = snapshot.current_branch === 'HEAD' ? undefined : snapshot.current_branch
      detachedHead = snapshot.detached
      baseCommit = await resolveGitRef(sourcePath, sourceRef || 'HEAD')
      if (!baseCommit) throw new Error(`Git reference is unavailable: ${sourceRef || 'HEAD'}`)
      if (useWorktree) {
        createdWorktreePath = join(this.paths.worktreesRoot, kernelSessionId)
        await createWorktree(sourcePath, createdWorktreePath, baseCommit)
        workspacePath = createdWorktreePath
        const createdWorkspace = await this.runtimeClient.createWorkspace(runtime.runtimeId, {
          path: createdWorktreePath,
          title: `${String(title || '').trim() || workspaceNameFromPath(sourcePath)} (worktree)`.slice(0, 200),
        })
        createdWorkspaceId = String(createdWorkspace.workspaceId)
        dshWorkspaceId = createdWorkspaceId
        worktree = true
        executionMode = 'worktree'
        detachedHead = true
      }
    } else if (useWorktree) {
      throw new Error('Workspace is not a Git repository')
    }
    const policy = this.policyForMode(permissionMode)
    let sessionCreated = false
    try {
      await this.runtimeClient.createSession(runtime.runtimeId, {
        sessionId: kernelSessionId,
        presetId: 'code',
        workspaceId: dshWorkspaceId,
        ...policy,
      })
      sessionCreated = true
      const binding = await this.serverApi.commitSession({
        runtime_id: runtime.runtimeId,
        kernel_session_id: kernelSessionId,
        dsh_workspace_id: dshWorkspaceId,
        profile_version: runtime.profileVersion,
        model_instance_id: runtime.modelInstanceId,
        device_id: this.settingsStore.deviceId(),
        source_workspace_id: String(workspaceId),
        ...(gitBranch ? { git_branch: gitBranch } : {}),
        source_ref: String(sourceRef || 'HEAD'),
        ...(baseCommit ? { base_commit: baseCommit } : {}),
        detached_head: detachedHead,
        execution_mode: executionMode,
        worktree,
      }, String(title || '').trim() || 'Code task')
      const state = {
        kernelSessionId,
        runtimeId: runtime.runtimeId,
        profileVersion: runtime.profileVersion,
        modelInstanceId: runtime.modelInstanceId,
        modelId: modelId || runtime.modelId || '',
        dshWorkspaceId,
        sourceWorkspaceId: String(workspaceId),
        workspacePath,
        sourceRef: String(sourceRef || 'HEAD'),
        gitBranch,
        baseCommit,
        detachedHead,
        executionMode,
        worktree,
        conversationId: String(binding?.conversation_id || ''),
        bindingId: String(binding?.binding_id || ''),
        activeTurn: null,
        subscription: null,
        postChain: Promise.resolve(),
      }
      this.sessions.set(kernelSessionId, state)
      return sessionDto(state)
    } catch (error) {
      if (sessionCreated) {
        try { await this.runtimeClient.disposeSession(runtime.runtimeId, kernelSessionId) } catch { /* ignore */ }
      }
      if (createdWorkspaceId) {
        try { await this.runtimeClient.deleteWorkspace(runtime.runtimeId, createdWorkspaceId) } catch { /* ignore */ }
      }
      if (createdWorktreePath) await removeWorktree(sourcePath, createdWorktreePath)
      throw error
    }
  }

  async #attach(conversationId) {
    this.requireAuth()
    const deviceId = this.settingsStore.deviceId()
    const binding = await this.serverApi.binding(String(conversationId), deviceId)
    if (!binding) return null
    const runtime = await this.ensureRuntime({ profileVersion: String(binding.profile_version || '') })
    if (String(binding.runtime_id || '') !== runtime.runtimeId) {
      await this.serverApi.rebindRuntime(String(conversationId), {
        deviceId,
        runtimeId: runtime.runtimeId,
        profileVersion: String(binding.profile_version || runtime.profileVersion),
      })
    }
    let description
    try {
      description = await this.runtimeClient.resumeSession(runtime.runtimeId, String(binding.kernel_session_id), 0)
    } catch (error) {
      throw new Error(`Code Session could not be restored: ${error instanceof Error ? error.message : String(error)}`)
    }
    const dshWorkspaceId = String(description?.workspaceId || binding.dsh_workspace_id)
    const workspacePath = await this.workspacePathFor(runtime.runtimeId, dshWorkspaceId)
    const worktree = Boolean(binding.worktree)
    const state = {
      kernelSessionId: String(binding.kernel_session_id),
      runtimeId: runtime.runtimeId,
      profileVersion: String(binding.profile_version || runtime.profileVersion),
      modelInstanceId: String(binding.model_instance_id || runtime.modelInstanceId),
      modelId: runtime.modelId || '',
      dshWorkspaceId,
      sourceWorkspaceId: String(binding.source_workspace_id || binding.dsh_workspace_id || dshWorkspaceId),
      workspacePath,
      sourceRef: binding.git_branch ? `refs/heads/${binding.git_branch}` : 'HEAD',
      gitBranch: binding.git_branch || undefined,
      baseCommit: binding.base_commit || undefined,
      detachedHead: worktree,
      executionMode: worktree ? 'worktree' : 'local',
      worktree,
      conversationId: String(binding.conversation_id || conversationId),
      bindingId: String(binding.binding_id || ''),
      activeTurn: null,
      subscription: null,
      postChain: Promise.resolve(),
    }
    this.sessions.set(state.kernelSessionId, state)
    return sessionDto(state)
  }

  async #send(sessionId, text, permissionMode, selectedSkillId) {
    const state = await this.resolveSessionState(sessionId)
    const content = String(text ?? '')
    if (!content.trim()) throw new Error('Message text is required')
    const deviceId = this.settingsStore.deviceId()
    const messageId = randomUUID()
    const started = await this.serverApi.startTurn(state.kernelSessionId, { deviceId, messageId, text: content })
    const turnMessageId = String(started?.message_id || messageId)
    if (started?.conversation_id) state.conversationId = String(started.conversation_id)
    state.activeTurn = { messageId: turnMessageId }
    try {
      await this.refreshCredentials({
        runtimeId: state.runtimeId,
        profileVersion: state.profileVersion,
      }, { modelId: state.modelId || undefined })
      if (!state.subscription) {
        const entry = this.projectors.get(state.kernelSessionId)
        await this.startSubscription(state.kernelSessionId, entry?.projector?.seq ?? -1)
      }
      const policy = this.policyForMode(permissionMode)
      const turnContext = selectedSkillId ? { selected_skill_id: String(selectedSkillId) } : {}
      await this.runtimeClient.send(state.runtimeId, state.kernelSessionId, {
        requestId: randomUUID(),
        mode: 'followup',
        content: [{ type: 'text', data: { text: content } }],
        temporalContext: this.buildTemporalContext(),
        turnContext,
        ...policy,
      })
    } catch (error) {
      try { await this.serverApi.cancelTurn(state.kernelSessionId, { deviceId, reason: 'desktop_send_failed' }) } catch { /* ignore */ }
      state.activeTurn = null
      throw error
    }
    return { accepted: true, messageId: turnMessageId }
  }

  async #cancel(sessionId) {
    const state = await this.resolveSessionState(sessionId)
    const previousTurn = state.activeTurn
    state.activeTurn = null
    let result
    try {
      result = await this.runtimeClient.cancel(state.runtimeId, state.kernelSessionId, 'user_cancelled')
    } catch (error) {
      state.activeTurn = previousTurn
      throw error
    }
    try {
      await this.serverApi.cancelTurn(state.kernelSessionId, {
        deviceId: this.settingsStore.deviceId(),
        reason: 'user_cancelled',
      })
    } catch (error) {
      console.warn('[desktop] failed to close server turn projection', error instanceof Error ? error.message : error)
    }
    return {
      accepted: result?.accepted === true,
      jobs_pending: Boolean(result?.jobsPending),
      turn_pending: Boolean(result?.turnPending),
      runtime_recovered: false,
    }
  }

  async #reportGitState(state, branch, headCommit) {
    if (!branch || !headCommit) return
    try {
      await this.serverApi.updateGitState(state.kernelSessionId, {
        deviceId: this.settingsStore.deviceId(),
        gitBranch: branch,
        headCommit,
      })
    } catch (error) {
      console.warn('[desktop] failed to report Git state', error instanceof Error ? error.message : error)
    }
  }

  async #resetRuntimeState() {
    for (const sessionId of [...this.sessions.keys()]) {
      await this.stopSubscription(sessionId)
      this.terminals.closeSession(sessionId)
    }
    this.sessions.clear()
    this.projectors.clear()
    this.runtimes.clear()
  }

  dispose() {
    for (const sessionId of [...this.sessions.keys()]) {
      try { this.sessions.get(sessionId)?.subscription?.controller?.abort() } catch { /* ignore */ }
    }
    this.terminals.dispose()
    this.hostManager?.killSync?.()
  }
}
