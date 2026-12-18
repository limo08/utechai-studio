const { contextBridge, ipcRenderer } = require('electron')

const invoke = (namespace, method) => (...args) =>
  ipcRenderer.invoke('desktop:invoke', { namespace, method, args })

const listeners = new Map()
ipcRenderer.on('desktop:event', (_event, message) => {
  const group = listeners.get(message && message.name)
  if (!group) return
  for (const entry of [...group]) {
    try { entry(message.payload) } catch (error) { console.error('[desktop-event]', error) }
  }
})

function subscribe(name, listener, adapt = payload => [payload]) {
  const group = listeners.get(name) || new Set()
  const entry = payload => listener(...adapt(payload))
  group.add(entry)
  listeners.set(name, group)
  return () => {
    const current = listeners.get(name)
    if (!current) return
    current.delete(entry)
    if (current.size === 0) listeners.delete(name)
  }
}

const capabilities = Object.freeze({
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

const bridge = {
  capabilities,
  pluginUi: {
    relay: invoke('pluginUi', 'relay'),
  },
  compatibility: {
    state: invoke('compatibility', 'state'),
    check: invoke('compatibility', 'check'),
    onState: listener => subscribe('compatibility-state', listener),
  },
  settings: {
    get: invoke('settings', 'get'),
    update: invoke('settings', 'update'),
  },
  enterprise: {
    connect: invoke('enterprise', 'connect'),
  },
  agent: {
    status: invoke('agent', 'status'),
    start: invoke('agent', 'start'),
    stop: invoke('agent', 'stop'),
    restart: invoke('agent', 'restart'),
  },
  updates: {
    state: invoke('updates', 'state'),
    check: invoke('updates', 'check'),
    download: invoke('updates', 'download'),
    install: invoke('updates', 'install'),
    onState: listener => subscribe('updates-state', listener),
  },
  dshWorkspace: {
    list: invoke('dshWorkspace', 'list'),
    select: invoke('dshWorkspace', 'select'),
    rename: invoke('dshWorkspace', 'rename'),
    delete: invoke('dshWorkspace', 'delete'),
    branches: invoke('dshWorkspace', 'branches'),
    switchBranch: invoke('dshWorkspace', 'switchBranch'),
    createBranch: invoke('dshWorkspace', 'createBranch'),
    createCodeSession: invoke('dshWorkspace', 'createCodeSession'),
  },
  dshCodeSession: {
    openPresentedFile: invoke('dshCodeSession', 'openPresentedFile'),
    savePresentedFile: invoke('dshCodeSession', 'savePresentedFile'),
    readPresentedText: invoke('dshCodeSession', 'readPresentedText'),
    attach: invoke('dshCodeSession', 'attach'),
    send: invoke('dshCodeSession', 'send'),
    openPermissionConfig: invoke('dshCodeSession', 'openPermissionConfig'),
    validatePermissionConfig: invoke('dshCodeSession', 'validatePermissionConfig'),
    cancel: invoke('dshCodeSession', 'cancel'),
    subscribe: invoke('dshCodeSession', 'subscribe'),
    unsubscribe: invoke('dshCodeSession', 'unsubscribe'),
    onEvent: listener => subscribe('dsh-code-event', listener, payload => [payload.sessionId, payload.event]),
    approvals: invoke('dshCodeSession', 'approvals'),
    questions: invoke('dshCodeSession', 'questions'),
    answerQuestion: invoke('dshCodeSession', 'answerQuestion'),
    inspect: invoke('dshCodeSession', 'inspect'),
    summary: invoke('dshCodeSession', 'summary'),
    listDirectory: invoke('dshCodeSession', 'listDirectory'),
    previewFile: invoke('dshCodeSession', 'previewFile'),
    fileDiff: invoke('dshCodeSession', 'fileDiff'),
    commit: invoke('dshCodeSession', 'commit'),
    push: invoke('dshCodeSession', 'push'),
    latestTaskChanges: invoke('dshCodeSession', 'latestTaskChanges'),
    undoTaskChanges: invoke('dshCodeSession', 'undoTaskChanges'),
    taskFileDiff: invoke('dshCodeSession', 'taskFileDiff'),
    createTerminal: invoke('dshCodeSession', 'createTerminal'),
    writeTerminal: invoke('dshCodeSession', 'writeTerminal'),
    resizeTerminal: invoke('dshCodeSession', 'resizeTerminal'),
    closeTerminal: invoke('dshCodeSession', 'closeTerminal'),
    onTerminalEvent: listener => subscribe('dsh-terminal-event', listener),
    decideApproval: invoke('dshCodeSession', 'decideApproval'),
  },
  browser: {
    state: invoke('browser', 'state'),
    capturePreview: invoke('browser', 'capturePreview'),
    selectSession: invoke('browser', 'selectSession'),
    activateSession: invoke('browser', 'activateSession'),
    attachSurface: invoke('browser', 'attachSurface'),
    showSurface: invoke('browser', 'showSurface'),
    hideSurface: invoke('browser', 'hideSurface'),
    setSurfaceBounds: invoke('browser', 'setSurfaceBounds'),
    show: invoke('browser', 'show'),
    hide: invoke('browser', 'hide'),
    setBounds: invoke('browser', 'setBounds'),
    open: invoke('browser', 'open'),
    history: invoke('browser', 'history'),
    reload: invoke('browser', 'reload'),
    newTab: invoke('browser', 'newTab'),
    selectTab: invoke('browser', 'selectTab'),
    closeTab: invoke('browser', 'closeTab'),
    setOwner: invoke('browser', 'setOwner'),
    onState: listener => subscribe('browser-state', listener),
    onLayoutRequest: listener => subscribe('browser-layout-request', listener, () => []),
  },
  resources: {
    open: invoke('resources', 'open'),
    saveBytes: invoke('resources', 'saveBytes'),
  },
  windowTitlebar: {
    openMenu: invoke('windowTitlebar', 'openMenu'),
    setDark: invoke('windowTitlebar', 'setDark'),
    onAction: listener => subscribe('titlebar-action', listener),
  },
}

contextBridge.exposeInMainWorld('__ASKAI_ELECTRON__', bridge)
