import { existsSync, mkdirSync, readFileSync, renameSync, writeFileSync } from 'node:fs'
import { randomUUID } from 'node:crypto'
import { dirname } from 'node:path'

const PUBLIC_FIELDS = [
  'service_url', 'server_configured', 'backend_url', 'agent_ws_url',
  'user_id', 'auth_token', 'auto_start_agent', 'language', 'timezone',
]

export const DEFAULT_SETTINGS = Object.freeze({
  service_url: '',
  server_configured: false,
  backend_url: '',
  agent_ws_url: '',
  user_id: '',
  auth_token: '',
  auto_start_agent: true,
  language: 'zh',
  timezone: 'Asia/Shanghai',
})

function normalize(next, previous) {
  const merged = { ...previous }
  for (const key of PUBLIC_FIELDS) {
    if (next && Object.hasOwn(next, key)) merged[key] = next[key]
  }
  merged.language = merged.language === 'en' ? 'en' : 'zh'
  merged.timezone = String(merged.timezone || '').trim() || DEFAULT_SETTINGS.timezone
  merged.service_url = String(merged.service_url || '').trim().replace(/\/+$/, '')
  merged.backend_url = String(merged.backend_url || '').trim().replace(/\/+$/, '')
  merged.agent_ws_url = String(merged.agent_ws_url || '').trim()
  merged.user_id = String(merged.user_id || '')
  merged.auth_token = String(merged.auth_token || '')
  merged.auto_start_agent = Boolean(merged.auto_start_agent)
  merged.server_configured = Boolean(merged.server_configured)
  return merged
}

export class SettingsStore {
  constructor(filePath) {
    this.filePath = filePath
    this.values = null
  }

  load() {
    if (this.values) return this.get()
    let stored = {}
    try {
      if (this.filePath && existsSync(this.filePath)) {
        stored = JSON.parse(readFileSync(this.filePath, 'utf8'))
      }
    } catch {
      stored = {}
    }
    const base = { ...DEFAULT_SETTINGS }
    this.values = normalize(stored, base)
    this.values.device_id = String(stored.device_id || '').trim() || randomUUID()
    if (stored.device_id !== this.values.device_id) this.#persist()
    return this.get()
  }

  get() {
    if (!this.values) this.load()
    const result = {}
    for (const key of PUBLIC_FIELDS) result[key] = this.values[key]
    return result
  }

  deviceId() {
    if (!this.values) this.load()
    return this.values.device_id
  }

  update(patch) {
    if (!this.values) this.load()
    this.values = normalize(patch, this.values)
    this.#persist()
    return this.get()
  }

  configureServer(address) {
    if (!this.values) this.load()
    const url = String(address || '').trim().replace(/\/+$/, '')
    this.values = {
      ...this.values,
      service_url: url,
      server_configured: Boolean(url),
      backend_url: url ? `${url}/askai-api` : '',
      user_id: '',
      auth_token: '',
    }
    this.#persist()
    return this.get()
  }

  #persist() {
    if (!this.filePath) return
    mkdirSync(dirname(this.filePath), { recursive: true })
    const temp = `${this.filePath}.${process.pid}.tmp`
    writeFileSync(temp, JSON.stringify(this.values, null, 2), { encoding: 'utf8', mode: 0o600 })
    renameSync(temp, this.filePath)
  }
}
