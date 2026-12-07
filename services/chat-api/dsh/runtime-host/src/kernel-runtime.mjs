import { executePluginInvocation } from './deferred-plugin-execution.mjs'
import { registerDeferredSkillResources } from './deferred-skill-resources.mjs'
import { registerDeferredTools } from './deferred-plugin-tools.mjs'
import { registerDeferredSkills } from './deferred-plugin-skills.mjs'
import { buildForkSeed } from '@deepseek-ai/dsh-session/fork'
import { requireEnterprisePreset, usesEnterpriseHost } from './runtime-placement.mjs'
import { join, resolve } from 'node:path'
import { chmod, mkdir } from 'node:fs/promises'
import { createHash } from 'node:crypto'
import { createUserMessage } from '@deepseek-ai/dsh-llm'
import { SessionId } from '@deepseek-ai/dsh-session'
import { scopeOf } from '@deepseek-ai/dsh-scope'
import { assembleContextFor } from '@deepseek-ai/dsh-agent'
import { setApprovalPolicy } from '@deepseek-ai/dsh-user-approval'

import * as DeterministicModelPlugin from './deterministic-model-plugin.mjs'
import { AskaiModelGatewayAdapter } from './askai-model-gateway-plugin.mjs'
import { EventJournal } from './event-journal.mjs'
import { NativePluginRegistry } from './native-plugin-registry.mjs'
import { ManagedPluginBridge } from './managed-plugin-bridge.mjs'
import { AskaiToolBridge } from './askai-tool-bridge-plugin.mjs'
import { AskaiWebSearchProvider } from './askai-web-search-provider.mjs'
import { hasConfiguredWebSearch } from './web-search-availability.mjs'
import { RuntimeTemporalContext } from './runtime-temporal-context.mjs'
import { RuntimeTurnContext } from './runtime-turn-context.mjs'
import { OfficialDshHostComposition } from './official-host/composition.mjs'
import { globalPluginCapabilities, sessionPluginCapabilities } from './official-host/plugin-capability-snapshot.mjs'
import { compatibleSessionEvents } from './official-host/event-compat.mjs'
import { LiveAssistantStream } from './official-host/live-assistant-stream.mjs'
import { ASKAI_ENTERPRISE_PRESET_ID } from './official-host/overlay.mjs'
import { currentPermissionPreset, normalizePersistedPreset } from './official-host/api-compat.mjs'
import { OfficialSessionComposer, enterpriseToolNames } from './official-host/session-composer.mjs'
import {
  inheritedEventCount,
  liveSessionEvents,
  sessionCreationLineage,
} from './official-host/session-state.mjs'
import { capabilityToolContracts, modelToolContracts } from './official-host/tool-contract-inventory.mjs'
import { DshWorkspaceService } from './workspace-service.mjs'
import { cancelSessionWork } from './session-cancellation.mjs'
import { DesktopApprovalBroker } from './desktop-approval-broker.mjs'
import { CodeApprovalReviewer } from './code-approval-reviewer.mjs'
import { UserQuestionBroker } from './user-question-broker.mjs'
import { codePermissionPolicy } from './code-permission-policy.mjs'
import { registerAskaiSkillProvider } from './askai-skill-provider.mjs'
import { invokeSelectedSkill, resolveSkillTurnContext } from './skill-turn-selection.mjs'
import { SkillInvocationTracker } from './skill-invocation-tracker.mjs'
import { registerSkillResourceTool } from './skill-resource-tool.mjs'
import { validConversationSpaceKey } from './personal-space.mjs'
import { resolvePluginCommand, requireCurrentCommand } from './plugin-command-selection.mjs'
import { installIsolatedExecutionAdmission } from './isolated-execution-admission.mjs'
import { NativePluginWeb } from './native-plugin-web.mjs'
import { migrateLegacyHostStorage } from './plugin-user-home.mjs'
import { NativeCompactionCommand } from './native-compaction-command.mjs'
import { readContextUsage } from './official-host/context-usage.mjs'
import { SharedOperation } from './shared-operation.mjs'

const WORKFLOW_MAX_RUNTIME_MS = 30 * 60 * 1000
const WORKFLOW_MAX_EVENTS = 500
const WORKFLOW_MAX_TERMINAL_RUNS_PER_SESSION = 20

function jsonSafeValue(value) {
  try {
    const encoded = JSON.stringify(value)
    return encoded === undefined ? null : JSON.parse(encoded)
  } catch (error) {
    return {
      unserializable: true,
      message: error instanceof Error ? error.message : String(error),
    }
  }
}

function workflowErrorText(error) {
  return error instanceof Error ? error.message : String(error)
}

export class KernelRuntime {
  #ctx
  #handles = new Map()
  #resuming = new SharedOperation()
  #compactionCommand = new NativeCompactionCommand()
  #journal = new EventJournal()
  #liveAssistantStream = new LiveAssistantStream(this.#journal)
  #plugins
  #deferredResourceDispose
  #deferredSkillDispose
  #deferredToolDispose
  #invokeDeferredTool
  #managedPlugins
  #modelAdapter
  #modelAdapterDispose
  #toolBridge
  #webSearchProvider
  #webSearchDispose
  #temporalContext = new RuntimeTemporalContext()
  #turnContext = new RuntimeTurnContext()
  #agentIdentityDispose
  #composition
  #sessionComposer
  #workspaces
  #desktopApprovals
  #userQuestions
  #skillProviderDispose
  #skillProvider
  #skillResourceToolDispose
  #skillInvocations
  #nativePluginWeb
  #isolationAdmissionDispose
  #workflowRuns = new Map()
  #workflowRunBySession = new Map()

  constructor({ runtimeId, isolationKey, profileVersion, storageRoot, modelProfile, invokeDeferredTool }) {
    this.#invokeDeferredTool = invokeDeferredTool
    this.runtimeId = runtimeId
    this.isolationKey = isolationKey
    this.profileVersion = profileVersion
    this.modelProfile = modelProfile === undefined ? undefined : Object.freeze(structuredClone(modelProfile))
    this.#skillInvocations = new SkillInvocationTracker(this.modelProfile?.skillProfile)
    const storageKey = createHash('sha256').update(isolationKey).digest('hex')
    this.storageRoot = resolve(storageRoot, storageKey)
  }

  async start() {
    await mkdir(this.storageRoot, { recursive: true })
    const durableStorageRoot = process.env.UTECH_DSH_PLUGIN_CHILD === '1' &&
      this.modelProfile?.subjectUserId ? process.env.HOME : undefined
    if (durableStorageRoot) await migrateLegacyHostStorage(durableStorageRoot, this.storageRoot)
    this.#composition = new OfficialDshHostComposition({
      storageRoot: this.storageRoot,
      durableStorageRoot,
      webSearchProvider: hasConfiguredWebSearch(this.modelProfile) ? 'askai-enterprise' : undefined,
      plugins: this.modelProfile?.plugins,
      pluginModelName: this.modelProfile?.modelName,
    })
    const ctx = await this.#composition.start()
    if (this.#composition.unavailablePlugins.length > 0) {
      console.warn('UTECH Runtime omitted incompatible DSH plugins:', this.#composition.unavailablePlugins)
      this.modelProfile = Object.freeze({
        ...this.modelProfile,
        plugins: this.#composition.availablePlugins,
      })
    }
    this.#isolationAdmissionDispose = installIsolatedExecutionAdmission(ctx, {
      bridgeTools: this.modelProfile?.toolProfile?.tools?.filter(tool =>
        !this.modelProfile?.toolProfile?.nativeReplacements?.includes(tool.name)).map(tool => tool.name) ?? [],
    })
    this.#ctx = ctx
    this.#nativePluginWeb = new NativePluginWeb(ctx, this.modelProfile?.plugins)
    this.#managedPlugins = new ManagedPluginBridge(ctx)
    this.#temporalContext.install(ctx)
    this.#turnContext.install(ctx, { visionEnabled: this.modelProfile?.visionEnabled === true })
    this.#agentIdentityDispose = ctx.systemPrompt.section({
      name: 'deployment:agent-identity',
      order: 1,
      text: `Your public assistant name is ${JSON.stringify(this.modelProfile?.agentName || 'UTECH')}. Use this name when asked who you are.`,
    })
    const skillProviderRegistration = registerAskaiSkillProvider(
      ctx, this.modelProfile?.skillProfile, {
        storageRoot: this.storageRoot,
        bundleGatewayUrl: this.modelProfile?.bundleGatewayUrl,
        accessToken: this.modelProfile?.accessToken,
      },
    )
    this.#skillProvider = skillProviderRegistration?.provider
    this.#skillProviderDispose = skillProviderRegistration?.dispose
    this.#skillResourceToolDispose = skillProviderRegistration === undefined
      ? undefined
      : registerSkillResourceTool(ctx, {
          provider: skillProviderRegistration.provider,
          invocations: this.#skillInvocations,
        })
    if (hasConfiguredWebSearch(this.modelProfile)) {
      this.#webSearchProvider = new AskaiWebSearchProvider(ctx, {
        ...this.modelProfile.toolProfile,
        profileVersion: this.profileVersion,
      })
      this.#webSearchDispose = ctx.web.registerSearchProvider(this.#webSearchProvider)
    }
    if (this.modelProfile === undefined) await ctx.plugin(DeterministicModelPlugin)
    else {
      this.#modelAdapter = new AskaiModelGatewayAdapter(this.modelProfile, ctx.get('attachments'))
      this.#modelAdapterDispose = ctx.llm.registerAdapter(['askai-model-gateway'], this.#modelAdapter)
    }
    this.#desktopApprovals = new DesktopApprovalBroker(ctx, {
      excludedTools: enterpriseToolNames(this.modelProfile),
      automaticReviewer: new CodeApprovalReviewer(this.#modelAdapter, this.modelProfile),
    })
    this.#userQuestions = new UserQuestionBroker(ctx)
    if (this.modelProfile?.toolProfile !== undefined) {
      this.#toolBridge = new AskaiToolBridge(ctx, {
        ...this.modelProfile.toolProfile,
        profileVersion: this.profileVersion,
      }, { skillInvocations: this.#skillInvocations })
    }
    const invokeDeferred = this.#invokeDeferredTool && ((plugin, name, args, exec) =>
      this.#invokeDeferredTool(plugin, name, args, {
        signal: exec.signal, operation: exec.operation,
        context: this.deferredInvocationContext(exec.agent),
        modelProfile: this.modelProfile,
      }))
    this.#deferredSkillDispose = registerDeferredSkills(ctx, this.modelProfile?.deferredPlugins, invokeDeferred)
    this.#deferredResourceDispose = registerDeferredSkillResources(ctx, this.modelProfile?.deferredPlugins, invokeDeferred)
    this.#deferredToolDispose = registerDeferredTools(ctx, this.modelProfile?.deferredPlugins, invokeDeferred)
    this.#sessionComposer = new OfficialSessionComposer(ctx, {
      agentOptions: this.#agentOptions(),
      enterpriseTools: enterpriseToolNames(this.modelProfile),
      plugins: this.modelProfile?.plugins,
    })
    this.#workspaces = new DshWorkspaceService(ctx.workspaceRegistry)

    ctx.on('agent/assistant-stream', ({ agent, frame }) => {
      this.#liveAssistantStream.observeFrame(agent.id, frame)
    }, { global: true })
    ctx.on('session/event', (session, event) => {
      this.#liveAssistantStream.observeSessionEvent(session, event)
      const selection = this.#skillInvocations.observe(session.id, event)
      if (selection !== undefined) this.#journal.append(session.id, 'skill/selected', selection)
    }, { global: true })
    ctx.on('agent/status', ({ agent, status }) => {
      this.#journal.append(agent.id, 'agent/status', { status })
    }, { global: true })
    // Workflow lifecycle events carry no parent session, so the registry is
    // keyed by the run id captured after startWorkflow(). The start event is
    // seeded there explicitly; every later event is routed by run id.
    ctx.on('workflow/start', info => {
      this.#recordWorkflowEvent(info?.id, 'start', { meta: jsonSafeValue(info?.meta) })
    }, { global: true })
    ctx.on('workflow/phase', (info, title) => {
      this.#recordWorkflowEvent(info?.id, 'phase', { title: String(title ?? '') })
    }, { global: true })
    ctx.on('workflow/log', (info, message) => {
      this.#recordWorkflowEvent(info?.id, 'log', { message: String(message ?? '') })
    }, { global: true })
    ctx.on('workflow/agent-start', (info, agent) => {
      this.#recordWorkflowEvent(info?.id, 'agent-start', this.#workflowAgentData(agent))
    }, { global: true })
    ctx.on('workflow/agent-end', (info, agent) => {
      this.#recordWorkflowEvent(info?.id, 'agent-end', this.#workflowAgentData(agent))
    }, { global: true })
    ctx.on('workflow/end', (info, result) => {
      this.#recordWorkflowEvent(info?.id, 'end', jsonSafeValue(result))
    }, { global: true })
    this.#plugins = new NativePluginRegistry(ctx, {
      composed: specifier => this.#composition.inventory().entries
        .some(entry => entry.enabled && entry.moduleName === specifier),
    })
  }

  async proxyPluginUi(pluginId, path, request, response) {
    this.#assertStarted()
    await this.#nativePluginWeb.proxy(pluginId, path, request, response)
  }

  async proxyPluginUiUpgrade(pluginId, request, socket, head) {
    this.#assertStarted()
    await this.#nativePluginWeb.proxyUpgrade(pluginId, request, socket, head)
  }

  async createSession({
    sessionId, cwd, workspaceId, personalConversationKey, presetId = ASKAI_ENTERPRISE_PRESET_ID,
    permissionPreset, approvalReviewer, approvalPolicy, seed, parentSessionId,
  }) {
    this.#assertStarted()
    if (this.#handles.has(sessionId)) throw new Error(`session already live: ${sessionId}`)
    if (cwd !== undefined && workspaceId !== undefined) throw new Error('session cannot specify both cwd and workspaceId')
    if (usesEnterpriseHost(this.modelProfile)) {
      requireEnterprisePreset(presetId, workspaceId, cwd)
    } else if (personalConversationKey && process.env.UTECH_PERSONAL_SPACE_ROOT && workspaceId === undefined) {
      if (!validConversationSpaceKey(personalConversationKey)) throw new Error('invalid personal conversation key')
      cwd = join(process.env.UTECH_PERSONAL_SPACE_ROOT, 'conversations', personalConversationKey)
      await mkdir(cwd, { recursive: true })
      await chmod(cwd, 0o777)
    }
    const workspace = workspaceId === undefined
      ? undefined
      : (await this.#workspaces.get(workspaceId, { requireAvailable: true })).workspace
    const composition = await this.#sessionComposer.prepare(presetId, {
      hasWorkspace: workspace !== undefined || cwd !== undefined,
    })
    const lineage = sessionCreationLineage(seed, parentSessionId)
    const handle = await this.#ctx.agents.create({
      sessionId: SessionId(sessionId),
      meta: {
        ...(workspace === undefined && cwd === undefined ? {} : { cwd: workspace?.path ?? resolve(cwd) }),
        agentPreset: composition.presetId,
        ...(personalConversationKey ? { personalConversationKey } : {}),
        ...lineage.meta,
      },
      ...lineage.options,
      agentOptions: this.#agentOptions(),
      setup: composition.setup,
    })
    this.#handles.set(sessionId, handle)
    try {
      if (presetId === 'code') {
        const policy = codePermissionPolicy({ permissionPreset, approvalReviewer, approvalPolicy })
        this.#ctx.permissionPresets.set(handle.agent.session, policy.permissionPreset)
        setApprovalPolicy(handle.agent.session, policy.approvalPolicy)
        this.#desktopApprovals.setReviewer(sessionId, policy.approvalReviewer)
      } else if (permissionPreset !== undefined) this.#ctx.permissionPresets.set(handle.agent.session, permissionPreset)
      if (workspace !== undefined) await this.#workspaces.attachSession(workspace.id, sessionId)
      return await this.describeSession(handle.agent)
    } catch (error) {
      this.#handles.delete(sessionId)
      await handle.dispose()
      throw error
    }
  }

  async exportCompletedSeed(sessionId) {
    const agent = this.#requireAgent(sessionId)
    await agent.whenIdle()
    return structuredClone(liveSessionEvents(agent.session))
  }

  deferredInvocationContext(agent) {
    const key = agent.session.header.personalConversationKey
    const events = liveSessionEvents(agent.session).map(event =>
      event.type === 'working-directory/change' && key
        ? { ...event, data: { ...event.data, cwd: `/job/home/conversations/${key}` } }
        : event)
    return {
      parentSessionId: agent.id,
      seed: events.length ? buildForkSeed(events, events.at(-1).seq) : [],
      personalConversationKey: key,
    }
  }

  async resumeSession(sessionId, cursorFloor = 0) {
    if (!Number.isSafeInteger(cursorFloor) || cursorFloor < 0) throw new TypeError('cursor floor must be a nonnegative safe integer')
    const result = await this.#resuming.run(sessionId, () => this.#resumeSession(sessionId, cursorFloor))
    this.#journal.ensureCursorFloor(sessionId, cursorFloor)
    return result
  }

  async #resumeSession(sessionId, cursorFloor = 0) {
    this.#assertStarted()
    if (!Number.isSafeInteger(cursorFloor) || cursorFloor < 0) throw new TypeError('invalid cursor floor')
    const live = this.#handles.get(sessionId)
    if (live !== undefined) {
      this.#journal.ensureCursorFloor(sessionId, cursorFloor)
      return await this.describeSession(live.agent)
    }
    const persisted = await this.#sessionComposer.persistedIdentity(sessionId)
    if (usesEnterpriseHost(this.modelProfile)) requireEnterprisePreset(persisted.presetId)
    const composition = await this.#sessionComposer.prepare(persisted.presetId, {
      hasWorkspace: Boolean(persisted.cwd),
    })
    const handle = await this.#ctx.agents.resume({
      resumeSessionId: SessionId(sessionId),
      agentOptions: this.#agentOptions(),
      setup: composition.setup,
    })
    this.#handles.set(sessionId, handle)
    const commands = new Set()
    this.#journal.resetFromEvents(
      sessionId,
      persisted.events.flatMap(event => compatibleSessionEvents(event, commands)),
    )
    this.#journal.ensureCursorFloor(sessionId, cursorFloor)
    this.#journal.append(sessionId, 'agent/status', { status: handle.agent.status })
    return await this.describeSession(handle.agent)
  }

  async send({ sessionId, mode, content, temporalContext, turnContext, permissionPreset, approvalReviewer, approvalPolicy }) {
    const agent = this.#requireAgent(sessionId)
    if (this.#compactionCommand.isActive(sessionId)) throw new Error('Session has an active compaction command')
    if (this.#compactionCommand.accepts(content)) return this.#compactionCommand.start(this.#ctx, agent)
    if (agent.session?.header?.agentPreset === 'code' && (permissionPreset !== undefined || approvalReviewer !== undefined || approvalPolicy !== undefined)) {
      const policy = codePermissionPolicy({ permissionPreset, approvalReviewer, approvalPolicy })
      this.#ctx.permissionPresets.set(agent.session, policy.permissionPreset)
      this.#ctx.approval.setPolicy(agent, policy.approvalPolicy)
      this.#desktopApprovals.setReviewer(sessionId, policy.approvalReviewer)
    }
    if (temporalContext === undefined || temporalContext === null) {
      throw new TypeError('temporalContext is required for every UTECH turn')
    }
    this.#temporalContext.update(sessionId, temporalContext)
    const resolvedTurnContext = resolveSkillTurnContext(this.modelProfile, turnContext)
    if (resolvedTurnContext.selectedSkill?.sourceScope === 'plugin') {
      const selected = resolvedTurnContext.selectedSkill
      const current = (await this.#ctx.skills.list({
        scope: scopeOf(agent.ctx),
        ...(agent.session.header.cwd ? { cwd: agent.session.header.cwd } : {}),
      })).find(item => item.name === resolvedTurnContext.skillName)
      if (!current || current.invocation?.userInvocable !== true ||
          current.provider !== selected.provider || current.source !== selected.source) {
        throw new Error('selected plugin Skill is not provided by the authorized plugin in this Session')
      }
    }
    this.#turnContext.update(sessionId, resolvedTurnContext.context)
    this.#modelAdapter?.setKnowledgeMode(sessionId, resolvedTurnContext.context?.knowledge_qa_enabled === true)
    const promptParts = content.map((block, index) => {
      if (block.type === 'text') {
        const text = String(block.data?.text ?? '')
        return { type: 'text', text: index === 0 ? invokeSelectedSkill(resolvedTurnContext.skillName, text) : text }
      }
      if (block.type === 'image') return {
        type: 'image', mediaType: String(block.data?.mediaType ?? ''),
        data: String(block.data?.data ?? ''), name: String(block.data?.name ?? ''),
      }
      throw new Error(`this Runtime Profile does not accept ${block.type} content`)
    })
    const admitted = promptParts.some(block => block.type === 'image')
      ? await this.#ctx.get('attachments').admitPromptContent(promptParts)
      : promptParts
    this.#skillInvocations.expectManual(sessionId, resolvedTurnContext.skillName)
    const message = createUserMessage({
      content: admitted,
      source: { kind: 'user' },
    })
    try {
      if (mode === 'steer') agent.steer(message)
      else agent.followup(message)
    } catch (error) {
      this.#skillInvocations.clear(sessionId)
      throw error
    }
    return { accepted: true, messageId: message.id }
  }

  async executePluginCommand(sessionId, selectedId, line) {
    const agent = this.#requireAgent(sessionId)
    const selected = resolvePluginCommand(this.modelProfile, selectedId, line)
    const commands = this.#ctx.get('commands')
    if (!commands) throw new Error('DSH command registry is unavailable')
    requireCurrentCommand(commands, agent, selected)
    await agent.whenIdle()
    const execution = await commands.execute(agent, line, [], AbortSignal.timeout(120_000))
    if (!execution) throw new Error('selected plugin command did not resolve in this Session')
    let idleTimer
    try {
      await Promise.race([
        agent.whenIdle(),
        new Promise((_, reject) => {
          idleTimer = setTimeout(() => reject(new Error('selected plugin command did not become idle')), 120_000)
          idleTimer.unref?.()
        }),
      ])
    } finally {
      clearTimeout(idleTimer)
    }
    return { commandId: execution.commandId, result: execution.result }
  }

  async compact(sessionId) {
    return this.#compactionCommand.start(this.#ctx, this.#requireAgent(sessionId))
  }

  async cancel(sessionId, cause) {
    const agent = this.#requireAgent(sessionId)
    await this.#compactionCommand.cancel(sessionId)
    return await cancelSessionWork(this.#ctx, agent, cause)
  }

  async startWorkflow({ sessionId, script, meta, args }) {
    if (typeof script !== 'string' || script.length === 0) throw new TypeError('workflow script is required')
    if (meta === null || typeof meta !== 'object' || Array.isArray(meta)) throw new TypeError('workflow meta must be an object')
    const agent = this.#requireAgent(sessionId)
    if (agent.status !== 'idle') throw new Error('Session must be idle to start a workflow')
    if (this.#activeWorkflowRun(sessionId) !== undefined) {
      throw new Error('Session already has an active workflow run')
    }
    // A preset may publish the engine inside an isolated service realm, where
    // neither the Runtime root nor the Agent context can resolve it directly.
    // The preset registry owns the read path for those realm-private services.
    const presets = this.#ctx.get('agentPresets')
    const engine = presets?.serviceFor?.(agent, 'workflowEngine')
    if (engine === undefined || typeof engine.start !== 'function') {
      throw new Error('workflow engine is unavailable for this Session preset')
    }
    const run = engine.start({ script, meta, args, parent: agent })
    const runId = String(run.id)
    const startedAt = Date.now()
    const entry = {
      runId,
      sessionId,
      status: 'running',
      cancelRequested: false,
      meta: jsonSafeValue(run.meta ?? meta),
      startedAt,
      endedAt: undefined,
      error: undefined,
      result: undefined,
      agentsStarted: 0,
      events: [],
      run,
      ttlTimer: undefined,
      settled: false,
    }
    this.#workflowRuns.set(runId, entry)
    let runIds = this.#workflowRunBySession.get(sessionId)
    if (runIds === undefined) {
      runIds = new Set()
      this.#workflowRunBySession.set(sessionId, runIds)
    }
    runIds.add(runId)
    this.#appendWorkflowEvent(entry, 'start', { meta: entry.meta })
    const configured = Number(process.env.UTECH_WORKFLOW_MAX_RUNTIME_MS)
    const ttlMs = Number.isFinite(configured) && configured > 0 ? configured : WORKFLOW_MAX_RUNTIME_MS
    entry.ttlTimer = setTimeout(() => {
      try {
        entry.cancelRequested = true
        run.cancel('workflow runtime limit exceeded')
      } catch (error) {
        console.warn('Workflow runtime limit cancellation failed', { runId, error: workflowErrorText(error) })
      }
    }, ttlMs)
    entry.ttlTimer.unref?.()
    run.result.then(
      result => this.#settleWorkflowRun(entry, result),
      error => this.#settleWorkflowRun(entry, {
        value: null,
        stopReason: 'error',
        error: workflowErrorText(error),
        agentsStarted: 0,
      }),
    )
    return this.#workflowRunSnapshot(entry)
  }

  async listWorkflowRuns(sessionId) {
    this.#requireAgent(sessionId)
    const runIds = this.#workflowRunBySession.get(sessionId)
    if (runIds === undefined) return { runs: [] }
    return {
      runs: [...runIds]
        .map(runId => this.#workflowRuns.get(runId))
        .filter(entry => entry !== undefined)
        .sort((left, right) => right.startedAt - left.startedAt)
        .map(entry => this.#workflowRunSnapshot(entry)),
    }
  }

  workflowRun(sessionId, runId) {
    this.#requireAgent(sessionId)
    const entry = this.#workflowRuns.get(String(runId))
    if (entry === undefined || entry.sessionId !== sessionId) {
      throw new Error(`workflow run not found: ${runId}`)
    }
    return { run: this.#workflowRunSnapshot(entry) }
  }

  async cancelWorkflowRun(sessionId, runId, reason) {
    this.#requireAgent(sessionId)
    const entry = this.#workflowRuns.get(String(runId))
    if (entry === undefined || entry.sessionId !== sessionId) {
      throw new Error(`workflow run not found: ${runId}`)
    }
    if (entry.status === 'running') {
      entry.cancelRequested = true
      entry.run.cancel(reason || 'cancelled')
    }
    return { run: this.#workflowRunSnapshot(entry) }
  }

  async listSubagents(sessionId) {
    this.#requireAgent(sessionId)
    const subagents = this.#ctx.get('subagents')
    if (subagents === undefined) throw new Error('subagent service is unavailable for this Runtime')
    const rows = await subagents.listDescendants(SessionId(sessionId))
    return {
      subagents: rows.filter(row => row.kind === 'child').map(row => this.#subagentRow(row)),
      diagnostics: rows.filter(row => row.kind === 'diagnostic').map(row => ({
        id: String(row.id),
        kind: 'diagnostic',
        reason: row.reason,
        parentId: String(row.parentId),
        depth: row.depth,
      })),
    }
  }

  async promptSubagent(sessionId, childId, request) {
    this.#requireAgent(sessionId)
    const subagents = this.#ctx.get('subagents')
    if (subagents === undefined) throw new Error('subagent service is unavailable for this Runtime')
    const rows = await subagents.listDescendants(SessionId(sessionId))
    if (!rows.some(row => row.kind === 'child' && String(row.id) === String(childId))) {
      throw new Error('target is not a subagent of this Session')
    }
    const content = Array.isArray(request?.content) && request.content.length > 0
      ? request.content
      : [{ type: 'text', text: String(request?.text ?? '') }]
    const receipt = await subagents.prompt({
      requestId: String(request?.requestId ?? ''),
      childSessionId: SessionId(childId),
      delivery: request?.delivery === 'steer' ? 'steer' : 'queue',
      content,
      ...(request?.clientTimeZone ? { clientTimeZone: String(request.clientTimeZone) } : {}),
    }, AbortSignal.timeout(120_000))
    return { messageId: String(receipt.messageId) }
  }

  async interruptSubagent(sessionId, childId) {
    this.#requireAgent(sessionId)
    const subagents = this.#ctx.get('subagents')
    if (subagents === undefined) throw new Error('subagent service is unavailable for this Runtime')
    const rows = await subagents.listDescendants(SessionId(sessionId))
    if (!rows.some(row => row.kind === 'child' && String(row.id) === String(childId))) {
      throw new Error('target is not a subagent of this Session')
    }
    const receipt = subagents.interruptByUser(SessionId(childId))
    return { accepted: receipt.accepted === true }
  }

  pendingApprovals(sessionId) {
    this.#requireAgent(sessionId)
    return this.#desktopApprovals.list(sessionId)
  }

  decideApproval(sessionId, approvalId, outcome, grantScope) {
    this.#requireAgent(sessionId)
    return this.#desktopApprovals.decide(sessionId, approvalId, outcome, grantScope)
  }

  pendingQuestions(sessionId) {
    this.#requireAgent(sessionId)
    return this.#userQuestions.list(sessionId)
  }

  answerQuestion(sessionId, questionId, answers) {
    this.#requireAgent(sessionId)
    return this.#userQuestions.answer(sessionId, questionId, answers)
  }

  events(sessionId, afterCursor) {
    this.#requireAgent(sessionId)
    return this.#journal.replay(sessionId, afterCursor)
  }

  headCursor(sessionId) {
    this.#requireAgent(sessionId)
    return this.#journal.head(sessionId)
  }

  subscribeEvents(sessionId, afterCursor, subscriber) {
    this.#requireAgent(sessionId)
    return this.#journal.subscribe(sessionId, afterCursor, subscriber)
  }

  refreshModelCredential(credential) {
    if (this.#modelAdapter === undefined) throw new Error('runtime does not use UTECH Model Gateway')
    this.#modelAdapter.updateCredential(credential)
    this.modelProfile = Object.freeze({ ...this.modelProfile, ...credential })
    this.#skillProvider?.materializer?.updateCredential(credential.accessToken)
    return { refreshed: true }
  }

  refreshToolCredential(credential) {
    if (this.#toolBridge === undefined) throw new Error('runtime does not use UTECH Tool Gateway')
    this.#toolBridge.updateCredential(credential.accessToken)
    this.modelProfile = Object.freeze({
      ...this.modelProfile,
      toolProfile: { ...this.modelProfile.toolProfile, accessToken: credential.accessToken },
    })
    this.#webSearchProvider?.updateCredential(credential.accessToken)
    return { refreshed: true }
  }

  async describeSession(agent) {
    const assembly = await this.#ctx.systemPrompt.assemble(assembleContextFor(agent))
    const workspace = await this.#workspaces.resolveSessionWorkspace(agent.session)
    return {
      sessionId: agent.id,
      status: agent.status,
      profileVersion: this.profileVersion,
      model: { provider: agent.options.provider, model: agent.options.model },
      presetId: normalizePersistedPreset(agent.session.header.agentPreset),
      seedLength: inheritedEventCount(agent.session),
      workspaceId: workspace === undefined ? null : String(workspace.id),
      permissionPreset: currentPermissionPreset(this.#ctx.permissionPresets, agent.session),
      modelTools: assembly.tools.map(tool => tool.name),
      capabilityTools: this.#ctx.tools.schemas(scopeOf(agent.ctx)).map(tool => tool.name),
    }
  }

  async listWorkspaces() { return await this.#workspaces.list() }
  async createWorkspace(input) { return await this.#workspaces.create(input) }
  async renameWorkspace(workspaceId, input) { return await this.#workspaces.rename(workspaceId, input.title) }
  async deleteWorkspace(workspaceId) { return await this.#workspaces.delete(workspaceId) }

  async describeLiveSession(sessionId) {
    return await this.describeSession(this.#requireAgent(sessionId))
  }

  async contextUsage(sessionId) {
    return readContextUsage(this.#ctx, this.#requireAgent(sessionId), this.#compactionCommand.isActive(sessionId))
  }

  async upgradeContractInventory(sessionId) {
    const agent = this.#requireAgent(sessionId)
    const assembly = await this.#ctx.systemPrompt.assemble(assembleContextFor(agent))
    return {
      modelTools: modelToolContracts(assembly.tools),
      capabilityTools: capabilityToolContracts(this.#ctx.tools.schemas(scopeOf(agent.ctx))),
    }
  }

  async disposeSession(sessionId) {
    const handle = this.#handles.get(sessionId)
    if (handle === undefined) return { disposed: false }
    await this.#compactionCommand.cancel(sessionId)
    this.#cancelSessionWorkflows(sessionId)
    this.#handles.delete(sessionId)
    this.#temporalContext.remove(sessionId)
    this.#turnContext.remove(sessionId)
    this.#modelAdapter?.clearKnowledgeMode(sessionId)
    this.#desktopApprovals.clearSession(sessionId)
    this.#userQuestions.clearSession(sessionId)
    await handle.agent.whenIdle()
    await handle.dispose()
    this.#liveAssistantStream.remove(sessionId)
    this.#journal.remove(sessionId)
    this.#dropSessionWorkflows(sessionId)
    return { disposed: true }
  }

  async loadPlugin(specifier) {
    return this.#plugins.load(specifier)
  }

  async probePlugin(specifier) {
    return this.#plugins.probe(specifier)
  }

  async unloadPlugin(specifier) {
    return this.#plugins.unload(specifier)
  }

  async managedPluginList() {
    return {
      ...(await this.#managedPlugins.list()),
      dshVersion: this.#composition.inventory().dshVersion,
      globalTools: this.#ctx.tools.schemas().map(tool => tool.name),
      ...(await globalPluginCapabilities(this.#ctx)),
    }
  }

  async callDeferredTool(sessionId, name, args, signal, operation = "tool") {
    return executePluginInvocation(this.#ctx, this.#requireAgent(sessionId),
      this.modelProfile?.plugins, name, args, signal, operation)
  }

  async managedSessionCapabilities(sessionId) {
    return await sessionPluginCapabilities(this.#ctx, this.#requireAgent(sessionId))
  }
  managedPluginInspect(spec, registry) { return this.#managedPlugins.inspect(spec, registry) }
  managedPluginManifest(name) { return this.#managedPlugins.manifest(name) }
  managedPluginInstall(spec, options) { return this.#managedPlugins.install(spec, options) }
  managedPluginEnable(name, enabled) { return this.#managedPlugins.enable(name, enabled) }
  managedPluginRemove(name) { return this.#managedPlugins.remove(name) }

  pluginInventory() {
    return {
      official: this.#composition.inventory(),
      dynamic: this.#plugins.list(),
    }
  }

  async dispose() {
    await this.#resuming.drain()
    this.#deferredToolDispose?.()
    this.#deferredSkillDispose?.()
    this.#deferredResourceDispose?.()
    for (const entry of this.#workflowRuns.values()) {
      clearTimeout(entry.ttlTimer)
      if (entry.status === 'running') {
        try { entry.run.cancel('runtime disposed') } catch { /* disposal is best effort */ }
      }
    }
    this.#workflowRuns.clear()
    this.#workflowRunBySession.clear()
    for (const [sessionId, handle] of [...this.#handles.entries()]) {
      await this.#compactionCommand.cancel(sessionId)
      this.#handles.delete(sessionId)
      handle.agent.cancel({ kind: 'disposed' })
      await handle.dispose()
      this.#liveAssistantStream.remove(sessionId)
    }
    this.#modelAdapterDispose?.()
    this.#desktopApprovals?.dispose()
    this.#userQuestions?.dispose()
    this.#isolationAdmissionDispose?.()
    this.#toolBridge?.dispose()
    this.#webSearchDispose?.()
    this.#skillResourceToolDispose?.()
    this.#skillProviderDispose?.()
    this.#temporalContext.dispose()
    this.#turnContext.dispose()
    this.#agentIdentityDispose?.()
    this.#agentIdentityDispose = undefined
    await this.#composition?.dispose()
    this.#ctx = undefined
  }

  #activeWorkflowRun(sessionId) {
    const runIds = this.#workflowRunBySession.get(sessionId)
    if (runIds === undefined) return undefined
    for (const runId of runIds) {
      const entry = this.#workflowRuns.get(runId)
      if (entry?.status === 'running') return entry
    }
    return undefined
  }

  #recordWorkflowEvent(runId, type, data) {
    if (runId === undefined || runId === null) return
    const entry = this.#workflowRuns.get(String(runId))
    if (entry === undefined) return
    this.#appendWorkflowEvent(entry, type, data)
  }

  #appendWorkflowEvent(entry, type, data) {
    entry.events.push({ seq: entry.events.length + 1, type, time: Date.now(), data })
    if (entry.events.length > WORKFLOW_MAX_EVENTS) {
      entry.events.splice(0, entry.events.length - WORKFLOW_MAX_EVENTS)
    }
  }

  #workflowAgentData(agent) {
    if (agent === null || typeof agent !== 'object') return jsonSafeValue(agent)
    return jsonSafeValue({
      seq: agent.seq,
      label: agent.label,
      phase: agent.phase,
      childId: agent.childId === undefined ? undefined : String(agent.childId),
      outcome: agent.outcome,
    })
  }

  #subagentRow(row) {
    return {
      id: String(row.id),
      kind: 'child',
      createdAt: row.createdAt ?? null,
      mode: row.mode,
      label: row.label ?? null,
      name: row.name ?? null,
      parentId: String(row.parentId),
      depth: row.depth,
      path: row.path ?? null,
      activity: row.activity ?? null,
      hasChildren: row.hasChildren === true,
    }
  }

  #workflowRunSnapshot(entry) {
    return {
      runId: entry.runId,
      sessionId: entry.sessionId,
      status: entry.status,
      cancelRequested: entry.cancelRequested,
      meta: entry.meta,
      startedAt: entry.startedAt,
      endedAt: entry.endedAt ?? null,
      error: entry.error ?? null,
      result: entry.result === undefined ? null : entry.result,
      agentsStarted: entry.agentsStarted,
      events: entry.events,
    }
  }

  async #settleWorkflowRun(entry, result) {
    if (entry.settled) return entry
    entry.settled = true
    clearTimeout(entry.ttlTimer)
    const stopReason = result?.stopReason
    entry.status = stopReason === 'completed'
      ? 'completed'
      : stopReason === 'cancelled' ? 'cancelled' : 'failed'
    entry.result = stopReason === 'completed' ? jsonSafeValue(result?.value) : null
    entry.error = stopReason === 'completed'
      ? undefined
      : String(result?.error ?? 'workflow failed')
    entry.agentsStarted = Number.isSafeInteger(result?.agentsStarted) && result.agentsStarted >= 0
      ? result.agentsStarted
      : entry.agentsStarted
    entry.endedAt = Date.now()
    const terminal = {
      stopReason: result?.stopReason ?? 'error',
      ...(entry.error === undefined ? {} : { error: entry.error }),
      agentsStarted: entry.agentsStarted,
    }
    if (!entry.events.some(event => event.type === 'end')) {
      this.#appendWorkflowEvent(entry, 'end', terminal)
    }
    entry.run.dispose().catch(error => {
      console.warn('Workflow run disposal failed', {
        runId: entry.runId, error: workflowErrorText(error),
      })
    })
    this.#pruneWorkflowRuns(entry.sessionId)
    return entry
  }

  #pruneWorkflowRuns(sessionId) {
    const runIds = this.#workflowRunBySession.get(sessionId)
    if (runIds === undefined) return
    const terminal = [...runIds]
      .map(runId => this.#workflowRuns.get(runId))
      .filter(entry => entry !== undefined && entry.status !== 'running')
      .sort((left, right) => (right.endedAt ?? right.startedAt) - (left.endedAt ?? left.startedAt))
    for (const entry of terminal.slice(WORKFLOW_MAX_TERMINAL_RUNS_PER_SESSION)) {
      runIds.delete(entry.runId)
      this.#workflowRuns.delete(entry.runId)
    }
    if (runIds.size === 0) this.#workflowRunBySession.delete(sessionId)
  }

  #cancelSessionWorkflows(sessionId) {
    const runIds = this.#workflowRunBySession.get(sessionId)
    if (runIds === undefined) return
    for (const runId of runIds) {
      const entry = this.#workflowRuns.get(runId)
      if (entry === undefined) continue
      clearTimeout(entry.ttlTimer)
      if (entry.status === 'running') {
        try { entry.run.cancel('session disposed') } catch { /* disposal is best effort */ }
      }
    }
  }

  #dropSessionWorkflows(sessionId) {
    const runIds = this.#workflowRunBySession.get(sessionId)
    if (runIds === undefined) return
    for (const runId of runIds) {
      const entry = this.#workflowRuns.get(runId)
      if (entry !== undefined) clearTimeout(entry.ttlTimer)
      this.#workflowRuns.delete(runId)
    }
    this.#workflowRunBySession.delete(sessionId)
  }

  #assertStarted() {
    if (this.#ctx === undefined) throw new Error('runtime is not started')
  }

  #agentOptions() {
    if (this.modelProfile === undefined) {
      return { provider: 'askai-deterministic', model: 'deterministic-v1' }
    }
    return {
      provider: 'askai-model-gateway',
      model: this.modelProfile.modelName,
      maxTokens: this.modelProfile.maxOutputTokens || undefined,
    }
  }

  #requireAgent(sessionId) {
    this.#assertStarted()
    const handle = this.#handles.get(sessionId)
    if (handle === undefined) throw new Error(`session is not live: ${sessionId}`)
    return handle.agent
  }
}
