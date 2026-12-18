import assert from 'node:assert/strict'
import { mkdtemp, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import test from 'node:test'
import {
  ensurePermissionConfig,
  parsePermissionConfig,
  policyForPermissionMode,
  readPermissionConfig,
} from '../src/permission-config.mjs'

test('creates and reads the default custom permission config', async () => {
  const root = await mkdtemp(join(tmpdir(), 'utech-permission-'))
  try {
    const path = join(root, 'code-permissions.toml')
    ensurePermissionConfig(path)
    const policy = readPermissionConfig(path)
    assert.deepEqual(policy, {
      permissionPreset: 'workspace-write',
      approvalReviewer: 'user',
      approvalPolicy: 'ask',
    })
  } finally {
    await rm(root, { recursive: true, force: true })
  }
})

test('rejects invalid values and unsafe automatic full access', () => {
  assert.throws(() => parsePermissionConfig('permission_preset = "root"\napproval_reviewer = "user"\napproval_policy = "ask"'), /permission_preset/)
  assert.throws(() => parsePermissionConfig('permission_preset = "danger-full-access"\napproval_reviewer = "auto_review"\napproval_policy = "ask"'), /sandbox boundary/)
  assert.throws(() => parsePermissionConfig('permission_preset = "workspace-write"\napproval_reviewer = "auto_review"\napproval_policy = "never"'), /approval_policy ask/)
  assert.throws(() => parsePermissionConfig('unknown_key = "x"'), /unknown config setting/)
})

test('maps built-in permission modes', async () => {
  assert.deepEqual(policyForPermissionMode('ask', ''), { permissionPreset: 'workspace-write', approvalReviewer: 'user', approvalPolicy: 'ask' })
  assert.deepEqual(policyForPermissionMode('auto', ''), { permissionPreset: 'workspace-write', approvalReviewer: 'auto_review', approvalPolicy: 'ask' })
  assert.deepEqual(policyForPermissionMode('full', ''), { permissionPreset: 'danger-full-access', approvalReviewer: 'user', approvalPolicy: 'never' })
})

test('reads a custom config file', async () => {
  const root = await mkdtemp(join(tmpdir(), 'utech-permission-'))
  try {
    const path = join(root, 'code-permissions.toml')
    await writeFile(path, [
      '# custom policy',
      'permission_preset = "read-only"',
      'approval_reviewer = "user"',
      'approval_policy = "ask"',
    ].join('\n'))
    assert.deepEqual(policyForPermissionMode('custom', path), {
      permissionPreset: 'read-only',
      approvalReviewer: 'user',
      approvalPolicy: 'ask',
    })
  } finally {
    await rm(root, { recursive: true, force: true })
  }
})
