import { randomBytes } from 'node:crypto'
import { existsSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { app, BrowserWindow, dialog, ipcMain, Menu, nativeTheme, shell } from 'electron'
import { fileURLToPath } from 'node:url'
import { DesktopBridge } from './bridge.mjs'
import { RuntimeClient } from './runtime-client.mjs'
import { RuntimeHostManager, resolveRuntimeHostDir } from './runtime-host.mjs'
import { ServerApi } from './server-api.mjs'
import { SettingsStore } from './settings.mjs'

const currentDir = fileURLToPath(new URL('.', import.meta.url))
const appRoot = join(currentDir, '..')
const SETUP_PAGE = join(appRoot, 'renderer', 'setup.html')

let mainWindow = null
let bridge = null
let hostManager = null
let settingsStore = null
let allowedOrigins = new Set()

function isAllowedNavigation(targetUrl) {
  try {
    const url = new URL(targetUrl)
    if (url.protocol === 'file:') return targetUrl.startsWith('file://') && targetUrl.includes('/renderer/setup.html')
    if (url.protocol !== 'http:' && url.protocol !== 'https:') return false
    if (allowedOrigins.has(url.origin)) return true
    const settings = settingsStore?.get()
    if (settings?.service_url) {
      try { if (new URL(settings.service_url).origin === url.origin) return true } catch { /* ignore */ }
    }
    return false
  } catch {
    return false
  }
}

function rememberOrigin(targetUrl) {
  try {
    const url = new URL(targetUrl)
    if (url.protocol === 'http:' || url.protocol === 'https:') allowedOrigins.add(url.origin)
  } catch { /* ignore */ }
}

function emitEvent(name, payload) {
  if (!mainWindow || mainWindow.isDestroyed()) return
  try { mainWindow.webContents.send('desktop:event', { name, payload }) } catch { /* window closing */ }
}

function resolveHostDirectory() {
  try {
    return resolveRuntimeHostDir({ appPath: app.getAppPath(), resourcesPath: process.resourcesPath })
  } catch (error) {
    console.warn('[desktop]', error instanceof Error ? error.message : error)
    return ''
  }
}

function resolveNodeExecutable() {
  if (process.env.UTECH_DESKTOP_NODE) return process.env.UTECH_DESKTOP_NODE
  const extension = process.platform === 'win32' ? '.exe' : ''
  const fileName = `node${extension}`
  const candidates = []
  if (process.resourcesPath) {
    candidates.push(join(process.resourcesPath, 'node', `node-${process.arch}${extension}`))
    candidates.push(join(process.resourcesPath, 'node', fileName))
  }
  candidates.push(join(appRoot, '.bundle', 'node', fileName))
  candidates.push(join(appRoot, '.bundle', 'node', `node-${process.arch}${extension}`))
  return candidates.find(candidate => existsSync(candidate)) || ''
}

function readDefaultServiceUrl() {
  const candidates = [
    join(appRoot, 'config', 'default-service.generated.json'),
    join(appRoot, 'config', 'default-service.json'),
    ...(process.resourcesPath ? [join(process.resourcesPath, 'default-service.json')] : []),
  ]
  for (const candidate of candidates) {
    try {
      if (!existsSync(candidate)) continue
      const payload = JSON.parse(readFileSync(candidate, 'utf8'))
      const value = String(payload?.service_url || '').trim().replace(/\/+$/, '')
      if (/^https?:\/\//i.test(value)) return value
    } catch { /* ignore malformed optional config */ }
  }
  return ''
}

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1360,
    height: 900,
    minWidth: 960,
    minHeight: 640,
    show: false,
    backgroundColor: '#ffffff',
    title: 'UTECH Desktop',
    webPreferences: {
      preload: join(currentDir, 'preload.cjs'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      spellcheck: false,
    },
  })
  mainWindow.once('ready-to-show', () => mainWindow?.show())
  mainWindow.on('closed', () => { mainWindow = null })
  mainWindow.webContents.setWindowOpenHandler(({ url }) => {
    if (/^https?:\/\//i.test(url) || /^mailto:/i.test(url)) void shell.openExternal(url)
    return { action: 'deny' }
  })
  mainWindow.webContents.on('will-navigate', (event, url) => {
    if (isAllowedNavigation(url)) return
    event.preventDefault()
    if (/^https?:\/\//i.test(url) || /^mailto:/i.test(url)) void shell.openExternal(url)
  })
  mainWindow.webContents.on('will-redirect', (event, url) => {
    if (isAllowedNavigation(url)) return
    event.preventDefault()
  })
  return mainWindow
}

async function loadInitialPage() {
  const settings = settingsStore.get()
  const devServerUrl = process.env.UTECH_DESKTOP_DEV_SERVER_URL
    || (!app.isPackaged ? 'http://localhost:3000' : '')
  if (devServerUrl) {
    const normalized = devServerUrl.replace(/\/+$/, '')
    if (!settings.server_configured || !settings.service_url
        || process.env.UTECH_DESKTOP_FORCE_DEV_SERVER === '1') {
      settingsStore.configureServer(normalized)
    }
    rememberOrigin(normalized)
    await mainWindow.loadURL(normalized)
    return
  }
  if (!settings.server_configured || !settings.service_url) {
    const defaultServiceUrl = readDefaultServiceUrl()
    if (defaultServiceUrl) {
      settingsStore.configureServer(defaultServiceUrl)
      settings = settingsStore.get()
    }
  }
  if (settings.server_configured && settings.service_url) {
    rememberOrigin(settings.service_url)
    await mainWindow.loadURL(settings.service_url)
    return
  }
  await mainWindow.loadFile(SETUP_PAGE)
}

async function loadServiceUrl(url) {
  const normalized = String(url || '').trim().replace(/\/+$/, '')
  if (!normalized || !mainWindow || mainWindow.isDestroyed()) return
  rememberOrigin(normalized)
  try {
    await mainWindow.loadURL(normalized)
  } catch (error) {
    console.warn('[desktop] failed to load enterprise service', error instanceof Error ? error.message : error)
  }
}

function handleTitlebarInvoke(method, args) {
  if (method === 'openMenu') {
    const [name] = args
    if (!mainWindow || mainWindow.isDestroyed()) return
    const template = [
      { label: '新建对话', click: () => emitEvent('titlebar-action', 'new-chat') },
      { label: '添加项目', click: () => emitEvent('titlebar-action', 'add-project') },
      { label: '切换侧边栏', click: () => emitEvent('titlebar-action', 'toggle-sidebar') },
    ]
    if (name === 'edit') {
      template.splice(0, template.length,
        { role: 'undo', label: '撤销' },
        { role: 'redo', label: '重做' },
        { type: 'separator' },
        { role: 'cut', label: '剪切' },
        { role: 'copy', label: '复制' },
        { role: 'paste', label: '粘贴' },
        { role: 'selectAll', label: '全选' },
      )
    }
    const menu = Menu.buildFromTemplate(template)
    menu.popup({ window: mainWindow })
    return
  }
  if (method === 'setDark') {
    const [dark] = args
    nativeTheme.themeSource = dark ? 'dark' : 'light'
    return true
  }
  throw new Error(`Unknown windowTitlebar method: ${method}`)
}

async function bootstrap() {
  const userData = app.getPath('userData')
  settingsStore = new SettingsStore(join(userData, 'settings.json'))
  settingsStore.load()
  const token = randomBytes(32).toString('hex')
  const hostDir = resolveHostDirectory()
  const runtimeClient = new RuntimeClient()
  if (hostDir) {
    hostManager = new RuntimeHostManager({
      hostDir,
      storageRoot: join(userData, 'dsh-runtime'),
      logPath: join(userData, 'logs', 'dsh-runtime.log'),
      token,
      nodePath: resolveNodeExecutable(),
      electronPath: process.execPath,
    })
  }
  const serverApi = new ServerApi({
    getSettings: () => settingsStore.get(),
    getDeviceId: () => settingsStore.deviceId(),
    language: () => settingsStore.get().language,
  })
  bridge = new DesktopBridge({
    settingsStore,
    hostManager,
    runtimeClient,
    serverApi,
    paths: {
      permissionConfigPath: join(userData, 'code-permissions.toml'),
      worktreesRoot: join(userData, 'worktrees'),
    },
    dialogs: {
      showOpenDialog: options => mainWindow
        ? dialog.showOpenDialog(mainWindow, options)
        : dialog.showOpenDialog(options),
      showSaveDialog: options => mainWindow
        ? dialog.showSaveDialog(mainWindow, options)
        : dialog.showSaveDialog(options),
      openExternal: url => shell.openExternal(url),
    },
    openPath: filePath => shell.openPath(filePath),
    loadServiceUrl,
    emit: emitEvent,
    appVersion: () => app.getVersion(),
  })

  ipcMain.handle('desktop:invoke', async (event, message) => {
    if (!mainWindow || event.sender !== mainWindow.webContents) {
      throw new Error('Untrusted desktop bridge caller')
    }
    const namespace = String(message?.namespace || '')
    const method = String(message?.method || '')
    const args = Array.isArray(message?.args) ? message.args : []
    if (namespace === 'windowTitlebar') return handleTitlebarInvoke(method, args)
    return await bridge.invoke(namespace, method, args)
  })

  createWindow()
  await loadInitialPage()
  if (!mainWindow) return
  void bridge.invoke('compatibility', 'check').catch(() => {})
}

const gotLock = app.requestSingleInstanceLock()
if (!gotLock) {
  app.quit()
} else {
  app.on('second-instance', () => {
    if (!mainWindow) return
    if (mainWindow.isMinimized()) mainWindow.restore()
    mainWindow.focus()
  })
  app.on('window-all-closed', () => {
    if (process.platform !== 'darwin') app.quit()
  })
  app.on('activate', () => {
    if (!mainWindow && app.isReady() && settingsStore) {
      createWindow()
      void loadInitialPage()
    }
  })
  app.on('before-quit', () => {
    try { bridge?.dispose() } catch { /* ignore */ }
  })
  app.whenReady().then(bootstrap).catch(error => {
    console.error('[desktop] startup failed', error)
    dialog.showErrorBox('UTECH Desktop 启动失败', error instanceof Error ? error.message : String(error))
    app.quit()
  })
}
