export class ServerApiError extends Error {
  constructor(message, { status = 0, code = '', detail = null } = {}) {
    super(message)
    this.name = 'ServerApiError'
    this.status = status
    this.code = code
    this.detail = detail
  }
}

export class ServerApi {
  constructor({ getSettings, getDeviceId, language = () => 'zh' }) {
    this._getSettings = getSettings
    this._getDeviceId = getDeviceId
    this._language = language
    this._tenantCache = new Map()
  }

  baseUrl() {
    const settings = this._getSettings()
    const configured = String(settings.backend_url || '').trim().replace(/\/+$/, '')
    if (configured) return configured
    const service = String(settings.service_url || '').trim().replace(/\/+$/, '')
    if (!service) throw new ServerApiError('Enterprise service address is not configured')
    return `${service}/askai-api`
  }

  deviceId() {
    return this._getDeviceId()
  }

  clearCache() {
    this._tenantCache.clear()
  }

  async request(method, path, { body, token, timeoutMs = 30_000, headers = {}, rawResponse = false } = {}) {
    const settings = this._getSettings()
    const authToken = token !== undefined ? token : settings.auth_token
    const requestHeaders = {
      Accept: 'application/json',
      'Accept-Language': this._language() === 'en' ? 'en-US' : 'zh-CN',
      ...headers,
    }
    if (authToken) requestHeaders.Authorization = `Bearer ${authToken}`
    let payload
    if (body !== undefined) {
      requestHeaders['Content-Type'] = 'application/json'
      payload = JSON.stringify(body)
    }
    let response
    try {
      response = await fetch(`${this.baseUrl()}${path}`, {
        method,
        headers: requestHeaders,
        body: payload,
        signal: AbortSignal.timeout(timeoutMs),
      })
    } catch (error) {
      if (error?.name === 'TimeoutError') throw new ServerApiError('Enterprise service request timed out')
      throw new ServerApiError(`Enterprise service is unavailable: ${error instanceof Error ? error.message : String(error)}`)
    }
    const text = await response.text().catch(() => '')
    let data = null
    try { data = text ? JSON.parse(text) : null } catch { data = null }
    if (response.status === 401) {
      throw new ServerApiError('[UTECH_AUTH_EXPIRED] 登录已过期，请重新登录', { status: 401, code: 'unauthorized', detail: data })
    }
    if (!response.ok) {
      const detail = data?.detail
      const message = typeof detail === 'string'
        ? detail
        : (detail?.message || data?.message || response.statusText || `HTTP ${response.status}`)
      const code = typeof detail === 'object' && detail ? String(detail.code || '') : ''
      throw new ServerApiError(message, { status: response.status, code, detail: data?.detail ?? data })
    }
    if (data && typeof data === 'object' && data.code !== undefined && data.code !== 0 && data.success !== true) {
      throw new ServerApiError(String(data.message || 'Enterprise service rejected the request'), { status: response.status, code: String(data.code), detail: data })
    }
    if (rawResponse) return data
    return data?.data !== undefined ? data.data : data
  }

  runtimeProfile({ localWorkspace = true, modelId, profileVersion } = {}) {
    const body = { localWorkspace }
    if (modelId) body.modelId = modelId
    if (profileVersion) body.profileVersion = profileVersion
    return this.request('POST', '/api/desktop/dsh/runtime-profile', { body, timeoutMs: 60_000 })
  }

  capabilityCheck() {
    return this.request('POST', '/api/desktop/dsh/capability-check', { body: {}, timeoutMs: 15_000 })
  }

  commitSession(identity, title = 'Code task') {
    return this.request('POST', '/api/desktop/dsh/sessions/commit', {
      body: { ...identity, title },
      timeoutMs: 30_000,
    })
  }

  startTurn(kernelSessionId, { deviceId, messageId, text }) {
    return this.request('POST', `/api/desktop/dsh/sessions/${encodeURIComponent(kernelSessionId)}/turns/start`, {
      body: { device_id: deviceId, message_id: messageId, text },
      timeoutMs: 30_000,
    })
  }

  postTurnEvents(kernelSessionId, { deviceId, messageId, events }) {
    return this.request('POST', `/api/desktop/dsh/sessions/${encodeURIComponent(kernelSessionId)}/turns/events`, {
      body: { device_id: deviceId, message_id: messageId, events },
      timeoutMs: 30_000,
    })
  }

  cancelTurn(kernelSessionId, { deviceId, reason = 'user_cancelled' }) {
    return this.request('POST', `/api/desktop/dsh/sessions/${encodeURIComponent(kernelSessionId)}/turns/cancel`, {
      body: { device_id: deviceId, reason },
      timeoutMs: 30_000,
    })
  }

  updateGitState(kernelSessionId, { deviceId, gitBranch, headCommit }) {
    return this.request('POST', `/api/desktop/dsh/sessions/${encodeURIComponent(kernelSessionId)}/git-state`, {
      body: { device_id: deviceId, git_branch: gitBranch, head_commit: headCommit },
      timeoutMs: 15_000,
    })
  }

  binding(conversationId, deviceId) {
    const query = new URLSearchParams({ device_id: String(deviceId || '') })
    return this.request('GET', `/api/desktop/dsh/conversations/${encodeURIComponent(conversationId)}/binding?${query.toString()}`, { timeoutMs: 15_000 })
  }

  rebindRuntime(conversationId, { deviceId, runtimeId, profileVersion }) {
    return this.request('POST', `/api/desktop/dsh/conversations/${encodeURIComponent(conversationId)}/runtime`, {
      body: { device_id: deviceId, runtime_id: runtimeId, profile_version: profileVersion },
      timeoutMs: 15_000,
    })
  }

  recordQuestionAnswer(kernelSessionId, payload) {
    return this.request('POST', `/api/desktop/dsh/sessions/${encodeURIComponent(kernelSessionId)}/question-answers`, {
      body: payload,
      timeoutMs: 15_000,
    })
  }

  async releaseInfo() {
    const settings = this._getSettings()
    const service = String(settings.service_url || '').trim().replace(/\/+$/, '')
    if (!service) return null
    const response = await fetch(`${service}/askai-api/api/desktop/release`, {
      headers: { Accept: 'application/json' },
      signal: AbortSignal.timeout(5_000),
    })
    if (!response.ok) throw new ServerApiError(`Release endpoint returned ${response.status}`, { status: response.status })
    return await response.json()
  }

  async authMe() {
    const settings = this._getSettings()
    const cacheKey = `${settings.service_url}|${settings.auth_token}`
    if (this._tenantCache.has(cacheKey)) return this._tenantCache.get(cacheKey)
    const profile = await this.request('GET', '/api/auth/me', { timeoutMs: 15_000 })
    this._tenantCache.set(cacheKey, profile)
    return profile
  }

  static async probeService(address) {
    const url = String(address || '').trim().replace(/\/+$/, '')
    if (!/^https?:\/\//i.test(url)) throw new ServerApiError('Enterprise service address must start with http:// or https://')
    const candidates = [`${url}/healthz`, `${url}/askai-api/health`]
    let lastError = null
    for (const candidate of candidates) {
      try {
        const response = await fetch(candidate, { signal: AbortSignal.timeout(5_000) })
        if (response.ok) return true
        lastError = new ServerApiError(`Enterprise service returned ${response.status}`, { status: response.status })
      } catch (error) {
        lastError = new ServerApiError(`Enterprise service is unreachable: ${error instanceof Error ? error.message : String(error)}`)
      }
    }
    throw lastError || new ServerApiError('Enterprise service is unreachable')
  }
}
