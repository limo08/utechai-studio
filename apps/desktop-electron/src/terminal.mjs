import { spawn } from 'node:child_process'
import { randomUUID } from 'node:crypto'

function defaultShell() {
  if (process.platform === 'win32') return process.env.ComSpec || 'powershell.exe'
  return process.env.SHELL || (process.platform === 'darwin' ? 'zsh' : 'bash')
}

export class TerminalManager {
  #terminals = new Map()

  constructor({ onEvent }) {
    this._onEvent = typeof onEvent === 'function' ? onEvent : () => {}
  }

  create({ sessionId, cwd, cols = 80, rows = 24 } = {}) {
    if (!sessionId) throw new Error('sessionId is required')
    if (!cwd) throw new Error('Workspace directory is unavailable')
    const terminalId = `terminal-${randomUUID()}`
    const shell = defaultShell()
    const args = process.platform === 'win32' && shell.toLowerCase().includes('powershell')
      ? ['-NoLogo', '-NoProfile']
      : []
    const child = spawn(shell, args, {
      cwd,
      env: {
        ...process.env,
        TERM: 'xterm-256color',
        COLORTERM: 'truecolor',
        COLUMNS: String(cols),
        LINES: String(rows),
      },
      stdio: ['pipe', 'pipe', 'pipe'],
      windowsHide: true,
    })
    const entry = { terminalId, sessionId, child }
    this.#terminals.set(terminalId, entry)
    const emitData = chunk => {
      this._onEvent({
        terminal_id: terminalId,
        session_id: sessionId,
        type: 'data',
        data: Buffer.isBuffer(chunk) ? chunk.toString('utf8') : String(chunk),
      })
    }
    child.stdout?.on('data', emitData)
    child.stderr?.on('data', emitData)
    let settled = false
    const finish = (code) => {
      if (settled) return
      settled = true
      this.#terminals.delete(terminalId)
      this._onEvent({
        terminal_id: terminalId,
        session_id: sessionId,
        type: 'exit',
        exit_code: typeof code === 'number' ? code : null,
      })
    }
    child.once('exit', code => finish(code))
    child.once('error', error => {
      emitData(`\r\n${error instanceof Error ? error.message : String(error)}\r\n`)
      finish(1)
    })
    return { terminal_id: terminalId }
  }

  write(terminalId, data) {
    const entry = this.#terminals.get(String(terminalId || ''))
    if (!entry) throw new Error('terminal is not running')
    if (!entry.child.stdin || entry.child.stdin.destroyed) throw new Error('terminal input is unavailable')
    entry.child.stdin.write(String(data ?? ''))
    return { written: true }
  }

  resize(_terminalId, _cols, _rows) {
    // Pipe-based terminals cannot change the underlying PTY window size. The
    // renderer still tracks its own dimensions; keep the API contract stable.
    return { resized: true }
  }

  close(terminalId) {
    const entry = this.#terminals.get(String(terminalId || ''))
    if (!entry) return { closed: true }
    this.#terminals.delete(String(terminalId))
    try { entry.child.kill() } catch { /* already exited */ }
    return { closed: true }
  }

  closeSession(sessionId) {
    for (const entry of [...this.#terminals.values()]) {
      if (entry.sessionId === sessionId) this.close(entry.terminalId)
    }
  }

  dispose() {
    for (const entry of [...this.#terminals.values()]) this.close(entry.terminalId)
  }
}
