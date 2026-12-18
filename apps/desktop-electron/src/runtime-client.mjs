export class RuntimeClient {
  constructor() {
    this.baseUrl = ''
    this.token = ''
  }

  setHost(baseUrl, token) {
    this.baseUrl = String(baseUrl || '').replace(/\/+$/, '')
    this.token = String(token || '')
  }

  clearHost() {
    this.baseUrl = ''
    this.token = ''
  }

  #assertHost() {
    if (!this.baseUrl) throw new Error('DSH Runtime Host is not running')
  }

  async request(method, path, { body, params, timeoutMs = 30_000 } = {}) {
    this.#assertHost()
    const url = new URL(`${this.baseUrl}${path}`)
    if (params) {
      for (const [key, value] of Object.entries(params)) {
        if (value !== undefined && value !== null) url.searchParams.set(key, String(value))
      }
    }
    const headers = { authorization: `Bearer ${this.token}` }
    let payload
    if (body !== undefined) {
      headers['content-type'] = 'application/json'
      payload = JSON.stringify(body)
    }
    let response
    try {
      response = await fetch(url, {
        method,
        headers,
        body: payload,
        signal: AbortSignal.timeout(timeoutMs),
      })
    } catch (error) {
      throw new Error(`DSH Runtime Host is unavailable: ${error instanceof Error ? error.message : String(error)}`)
    }
    const text = await response.text()
    let data = {}
    try { data = text ? JSON.parse(text) : {} } catch { data = {} }
    if (!response.ok) {
      const message = data?.error?.message || data?.message || response.statusText || `HTTP ${response.status}`
      const failure = new Error(message)
      failure.status = response.status
      failure.code = data?.error?.code || ''
      throw failure
    }
    return data
  }

  createRuntime({ tenantId, profileVersion, isolationKey, modelProfile }) {
    return this.request('POST', '/v1/runtimes', {
      body: { tenantId, profileVersion, isolationKey, modelProfile },
      timeoutMs: 90_000,
    })
  }

  async discoverRuntime(isolationKey) {
    const data = await this.request('GET', '/v1/runtimes', { params: { isolationKey } })
    return data.runtime || null
  }

  disposeRuntime(runtimeId) {
    return this.request('DELETE', `/v1/runtimes/${encodeURIComponent(runtimeId)}`)
  }

  describeRuntime(runtimeId) {
    return this.request('GET', `/v1/runtimes/${encodeURIComponent(runtimeId)}`)
  }

  updateModelCredential(runtimeId, credential) {
    return this.request('PUT', `/v1/runtimes/${encodeURIComponent(runtimeId)}/model-credential`, { body: credential })
  }

  updateToolCredential(runtimeId, credential) {
    return this.request('PUT', `/v1/runtimes/${encodeURIComponent(runtimeId)}/tool-credential`, { body: credential })
  }

  listWorkspaces(runtimeId) {
    return this.request('GET', `/v1/runtimes/${encodeURIComponent(runtimeId)}/workspaces`)
  }

  createWorkspace(runtimeId, { path, title }) {
    return this.request('POST', `/v1/runtimes/${encodeURIComponent(runtimeId)}/workspaces`, { body: { path, title } })
  }

  renameWorkspace(runtimeId, workspaceId, title) {
    return this.request('PATCH', `/v1/runtimes/${encodeURIComponent(runtimeId)}/workspaces/${encodeURIComponent(workspaceId)}`, { body: { title } })
  }

  deleteWorkspace(runtimeId, workspaceId) {
    return this.request('DELETE', `/v1/runtimes/${encodeURIComponent(runtimeId)}/workspaces/${encodeURIComponent(workspaceId)}`)
  }

  createSession(runtimeId, body) {
    return this.request('POST', `/v1/runtimes/${encodeURIComponent(runtimeId)}/sessions`, { body, timeoutMs: 60_000 })
  }

  describeSession(runtimeId, sessionId) {
    return this.request('GET', `/v1/runtimes/${encodeURIComponent(runtimeId)}/sessions/${encodeURIComponent(sessionId)}`)
  }

  resumeSession(runtimeId, sessionId, cursorFloor = 0) {
    return this.request('POST', `/v1/runtimes/${encodeURIComponent(runtimeId)}/sessions/${encodeURIComponent(sessionId)}/resume`, { body: { cursorFloor }, timeoutMs: 60_000 })
  }

  disposeSession(runtimeId, sessionId) {
    return this.request('DELETE', `/v1/runtimes/${encodeURIComponent(runtimeId)}/sessions/${encodeURIComponent(sessionId)}`)
  }

  send(runtimeId, sessionId, body) {
    return this.request('POST', `/v1/runtimes/${encodeURIComponent(runtimeId)}/sessions/${encodeURIComponent(sessionId)}/send`, { body, timeoutMs: 60_000 })
  }

  cancel(runtimeId, sessionId, cause = 'user_cancelled') {
    return this.request('POST', `/v1/runtimes/${encodeURIComponent(runtimeId)}/sessions/${encodeURIComponent(sessionId)}/cancel`, { body: { cause }, timeoutMs: 30_000 })
  }

  events(runtimeId, sessionId, { after = -1, headOnly = false } = {}) {
    return this.request('GET', `/v1/runtimes/${encodeURIComponent(runtimeId)}/sessions/${encodeURIComponent(sessionId)}/events`, {
      params: { after, ...(headOnly ? { head_only: 1 } : {}) },
    })
  }

  approvals(runtimeId, sessionId) {
    return this.request('GET', `/v1/runtimes/${encodeURIComponent(runtimeId)}/sessions/${encodeURIComponent(sessionId)}/approvals`)
  }

  decideApproval(runtimeId, sessionId, approvalId, body) {
    return this.request('POST', `/v1/runtimes/${encodeURIComponent(runtimeId)}/sessions/${encodeURIComponent(sessionId)}/approvals/${encodeURIComponent(approvalId)}/decision`, { body })
  }

  questions(runtimeId, sessionId) {
    return this.request('GET', `/v1/runtimes/${encodeURIComponent(runtimeId)}/sessions/${encodeURIComponent(sessionId)}/questions`)
  }

  answerQuestion(runtimeId, sessionId, questionId, answers) {
    return this.request('POST', `/v1/runtimes/${encodeURIComponent(runtimeId)}/sessions/${encodeURIComponent(sessionId)}/questions/${encodeURIComponent(questionId)}/answer`, { body: { answers } })
  }

  async *streamEvents(runtimeId, sessionId, { after = 0, signal } = {}) {
    this.#assertHost()
    const url = new URL(`${this.baseUrl}/v1/runtimes/${encodeURIComponent(runtimeId)}/sessions/${encodeURIComponent(sessionId)}/event-stream`)
    url.searchParams.set('after', String(after))
    const response = await fetch(url, {
      headers: { authorization: `Bearer ${this.token}` },
      signal,
    })
    if (!response.ok) {
      const text = await response.text().catch(() => '')
      throw new Error(`Runtime event stream failed: ${response.status} ${text}`.trim())
    }
    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''
    try {
      while (true) {
        const { value, done } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })
        let newline = buffer.indexOf('\n')
        while (newline >= 0) {
          const line = buffer.slice(0, newline).trim()
          buffer = buffer.slice(newline + 1)
          if (line) {
            try { yield JSON.parse(line) } catch { /* heartbeat or malformed line */ }
          }
          newline = buffer.indexOf('\n')
        }
      }
    } finally {
      try { reader.releaseLock() } catch { /* ignore */ }
    }
  }
}
