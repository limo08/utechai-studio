import assert from 'node:assert/strict'
import { mkdtemp, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import test from 'node:test'
import { SettingsStore } from '../src/settings.mjs'

test('persists settings and keeps a stable device id across reloads', async () => {
  const root = await mkdtemp(join(tmpdir(), 'utech-settings-'))
  try {
    const file = join(root, 'settings.json')
    const first = new SettingsStore(file)
    first.load()
    const deviceId = first.deviceId()
    assert.ok(deviceId)
    first.update({ user_id: 'u-1', auth_token: 'token-1', language: 'en' })
    const second = new SettingsStore(file)
    second.load()
    assert.equal(second.deviceId(), deviceId)
    assert.equal(second.get().user_id, 'u-1')
    assert.equal(second.get().language, 'en')
    assert.equal(Object.hasOwn(second.get(), 'device_id'), false)
  } finally {
    await rm(root, { recursive: true, force: true })
  }
})

test('configuring an enterprise server resets identity and sets backend URL', async () => {
  const root = await mkdtemp(join(tmpdir(), 'utech-settings-'))
  try {
    const store = new SettingsStore(join(root, 'settings.json'))
    store.load()
    store.update({ user_id: 'u-1', auth_token: 'token-1' })
    const next = store.configureServer('https://utech.example.com/')
    assert.equal(next.service_url, 'https://utech.example.com')
    assert.equal(next.backend_url, 'https://utech.example.com/askai-api')
    assert.equal(next.server_configured, true)
    assert.equal(next.user_id, '')
    assert.equal(next.auth_token, '')
  } finally {
    await rm(root, { recursive: true, force: true })
  }
})
