import { spawn } from 'node:child_process'
import { createWriteStream, existsSync, mkdirSync } from 'node:fs'
import { dirname, join } from 'node:path'

export function resolveRuntimeHostDir({ appPath, resourcesPath, env = process.env }) {
  const candidates = []
  if (env.UTECH_DSH_RUNTIME_HOST_DIR) candidates.push(env.UTECH_DSH_RUNTIME_HOST_DIR)
  if (appPath) {
    candidates.push(join(appPath, '..', '..', 'services', 'chat-api', 'dsh', 'runtime-host'))
    candidates.push(join(appPath, 'services', 'chat-api', 'dsh', 'runtime-host'))
  }
  if (resourcesPath) {
    candidates.push(join(resourcesPath, 'dsh-runtime-host'))
    candidates.push(join(resourcesPath, 'app.asar.unpacked', 'dsh-runtime-host'))
  }
  for (const candidate of candidates) {
    if (candidate && existsSync(join(candidate, 'src', 'host.mjs'))) return candidate
  }
  throw new Error('DSH Runtime Host directory was not found. Set UTECH_DSH_RUNTIME_HOST_DIR to the runtime-host directory.')
}

export class RuntimeHostManager {
  constructor({
    hostDir,
    storageRoot,
    logPath,
    token,
    nodePath = '',
    electronPath = '',
    startupTimeoutMs = 45_000,
    onExit = null,
  }) {
    this.hostDir = hostDir
    this.storageRoot = storageRoot
    this.logPath = logPath
    this.token = String(token || '')
    this.nodePath = nodePath
    this.electronPath = electronPath
    this.startupTimeoutMs = startupTimeoutMs
    this.onExit = onExit
    this.child = null
    this.baseUrl = ''
    this.starting = null
    this.logStream = null
  }

  get running() {
    return Boolean(this.child && this.child.exitCode === null && this.baseUrl)
  }

  status() {
    return { running: this.running, baseUrl: this.baseUrl, pid: this.child?.pid ?? null }
  }

  async start() {
    if (this.running) return this.baseUrl
    if (this.starting) return await this.starting
    this.starting = this.#start().finally(() => { this.starting = null })
    return await this.starting
  }

  async #start() {
    if (!this.token || this.token.length < 32) throw new Error('DSH Runtime Host authentication token is too short')
    mkdirSync(this.storageRoot, { recursive: true })
    mkdirSync(dirname(this.logPath), { recursive: true })
    const hostEntry = join(this.hostDir, 'src', 'host.mjs')
    const strategies = this.#spawnStrategies(hostEntry)
    const failures = []
    for (const strategy of strategies) {
      try {
        return await this.#startStrategy(strategy, hostEntry)
      } catch (error) {
        failures.push(`${strategy.label}: ${error instanceof Error ? error.message : String(error)}`)
      }
    }
    throw new Error(`DSH Runtime Host could not be started. ${failures.join(' | ')}`)
  }

  #spawnStrategies(hostEntry) {
    const hostArgs = [
      hostEntry,
      '--host', '127.0.0.1',
      '--port', '0',
      '--storage-root', this.storageRoot,
    ]
    const strategies = []
    const nodeCommand = process.platform === 'win32' ? 'node.exe' : 'node'
    if (this.nodePath) strategies.push({ label: 'node', command: this.nodePath, args: hostArgs, env: {} })
    else strategies.push({ label: 'node', command: nodeCommand, args: hostArgs, env: {} })
    if (this.electronPath) {
      strategies.push({
        label: 'electron-node',
        command: this.electronPath,
        args: hostArgs,
        env: { ELECTRON_RUN_AS_NODE: '1' },
      })
    }
    return strategies
  }

  async #startStrategy(strategy, hostEntry) {
    const child = spawn(strategy.command, strategy.args, {
      cwd: this.hostDir,
      env: {
        ...process.env,
        ...strategy.env,
        DSH_RUNTIME_HOST_TOKEN: this.token,
        DSH_TELEMETRY_DISABLED: '1',
        NODE_NO_WARNINGS: '1',
      },
      stdio: ['ignore', 'pipe', 'pipe'],
      windowsHide: true,
    })
    this.logStream = createWriteStream(this.logPath, { flags: 'a' })
    const tail = []
    let readyResolve
    let readyReject
    const ready = new Promise((resolvePromise, reject) => {
      readyResolve = resolvePromise
      readyReject = reject
    })
    let buffer = ''
    const record = line => {
      this.logStream?.write(`${line}\n`)
      tail.push(line)
      if (tail.length > 40) tail.shift()
    }
    const onData = chunk => {
      buffer += chunk.toString('utf8')
      let newline = buffer.indexOf('\n')
      while (newline >= 0) {
        const line = buffer.slice(0, newline).trim()
        buffer = buffer.slice(newline + 1)
        if (line) {
          record(line)
          try {
            const value = JSON.parse(line)
            if (value?.type === 'askai-dsh-runtime-ready' && Number.isInteger(value.port)) {
              readyResolve({ port: value.port })
            }
          } catch { /* human-readable log line */ }
        }
        newline = buffer.indexOf('\n')
      }
    }
    child.stdout?.on('data', onData)
    child.stderr?.on('data', onData)
    const spawnFailure = new Promise((_, reject) => {
      child.once('error', error => reject(error))
    })
    const exitFailure = new Promise((_, reject) => {
      child.once('exit', (code, signal) => {
        if (this.child === child) {
          this.child = null
          this.baseUrl = ''
          this.logStream?.end()
          this.logStream = null
          this.onExit?.({ code, signal })
        }
        reject(new Error(`DSH Runtime Host exited during startup (code=${code}, signal=${signal}): ${tail.slice(-5).join(' ')}`))
      })
    })
    let timeoutId
    const timeout = new Promise((_, reject) => {
      timeoutId = setTimeout(() => {
        reject(new Error(`DSH Runtime Host did not become ready within ${this.startupTimeoutMs}ms: ${tail.slice(-5).join(' ')}`))
      }, this.startupTimeoutMs)
    })
    try {
      const { port } = await Promise.race([ready, spawnFailure, exitFailure, timeout])
      const baseUrl = `http://127.0.0.1:${port}`
      const healthy = await this.#probeHealth(baseUrl)
      if (!healthy) throw new Error('DSH Runtime Host health check failed (pinned DSH version mismatch or startup error)')
      this.child = child
      this.baseUrl = baseUrl
      child.once('exit', () => {
        if (this.child === child) {
          this.child = null
          this.baseUrl = ''
          this.logStream?.end()
          this.logStream = null
          this.onExit?.({})
        }
      })
      return baseUrl
    } catch (error) {
      try { child.kill('SIGKILL') } catch { /* ignore */ }
      this.logStream?.end()
      this.logStream = null
      throw error
    } finally {
      clearTimeout(timeoutId)
    }
  }

  async #probeHealth(baseUrl) {
    try {
      const response = await fetch(`${baseUrl}/health`, {
        headers: { authorization: `Bearer ${this.token}` },
        signal: AbortSignal.timeout(5_000),
      })
      if (!response.ok) return false
      const payload = await response.json()
      return payload?.ok === true
    } catch {
      return false
    }
  }

  async #closeLogStream() {
    const stream = this.logStream
    this.logStream = null
    if (!stream) return
    await new Promise(resolvePromise => {
      const timer = setTimeout(resolvePromise, 500)
      timer.unref?.()
      try {
        stream.end(() => { clearTimeout(timer); resolvePromise() })
      } catch {
        clearTimeout(timer)
        resolvePromise()
      }
    })
  }

  async stop() {
    const child = this.child
    this.child = null
    this.baseUrl = ''
    if (!child || child.exitCode !== null) {
      await this.#closeLogStream()
      return
    }
    await new Promise(resolvePromise => {
      const timer = setTimeout(() => {
        try { child.kill('SIGKILL') } catch { /* ignore */ }
      }, 5_000)
      child.once('exit', () => {
        clearTimeout(timer)
        resolvePromise()
      })
      try { child.kill('SIGTERM') } catch { clearTimeout(timer); resolvePromise() }
    })
    await this.#closeLogStream()
  }

  killSync() {
    const child = this.child
    this.child = null
    this.baseUrl = ''
    if (child && child.exitCode === null) {
      try { child.kill('SIGTERM') } catch { /* ignore */ }
    }
    try { this.logStream?.end() } catch { /* ignore */ }
    this.logStream = null
  }
}
