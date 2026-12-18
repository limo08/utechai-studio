import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { dirname } from 'node:path'

export const PERMISSION_PRESETS = new Set(['read-only', 'workspace-write', 'danger-full-access'])
export const APPROVAL_REVIEWERS = new Set(['user', 'auto_review'])
export const APPROVAL_POLICIES = new Set(['ask', 'never'])

export const DEFAULT_POLICY = Object.freeze({
  permissionPreset: 'workspace-write',
  approvalReviewer: 'user',
  approvalPolicy: 'ask',
})

const CONFIG_TEMPLATE = `# UTECH Desktop Code permission configuration.
# Edit the three settings below, save the file, then select "Custom" again.
permission_preset = "workspace-write"   # read-only | workspace-write | danger-full-access
approval_reviewer = "user"              # user | auto_review
approval_policy = "ask"                 # ask | never
`

const KEY_MAP = new Map([
  ['permission_preset', 'permissionPreset'],
  ['permissionpreset', 'permissionPreset'],
  ['approval_reviewer', 'approvalReviewer'],
  ['approvalreviewer', 'approvalReviewer'],
  ['approval_policy', 'approvalPolicy'],
  ['approvalpolicy', 'approvalPolicy'],
])

export function ensurePermissionConfig(filePath) {
  if (existsSync(filePath)) return filePath
  mkdirSync(dirname(filePath), { recursive: true })
  writeFileSync(filePath, CONFIG_TEMPLATE, { encoding: 'utf8', mode: 0o600 })
  return filePath
}

export function validatePolicy(policy) {
  const permissionPreset = String(policy?.permissionPreset ?? '')
  const approvalReviewer = String(policy?.approvalReviewer ?? '')
  const approvalPolicy = String(policy?.approvalPolicy ?? '')
  if (!PERMISSION_PRESETS.has(permissionPreset)) throw new Error('unsupported permission_preset')
  if (!APPROVAL_REVIEWERS.has(approvalReviewer)) throw new Error('unsupported approval_reviewer')
  if (!APPROVAL_POLICIES.has(approvalPolicy)) throw new Error('unsupported approval_policy')
  if (permissionPreset === 'danger-full-access' && approvalReviewer === 'auto_review') {
    throw new Error('automatic review requires a sandbox boundary')
  }
  if (approvalPolicy === 'never' && approvalReviewer === 'auto_review') {
    throw new Error('automatic review requires approval_policy ask')
  }
  return { permissionPreset, approvalReviewer, approvalPolicy }
}

export function parsePermissionConfig(text) {
  const values = {}
  for (const rawLine of String(text || '').split(/\r?\n/)) {
    const line = rawLine.replace(/#.*$/, '').trim()
    if (!line) continue
    const match = /^([A-Za-z_][A-Za-z0-9_-]*)\s*=\s*(?:"([^"]*)"|'([^']*)')$/.exec(line)
    if (!match) throw new Error(`invalid config line: ${rawLine.trim()}`)
    const mapped = KEY_MAP.get(match[1].toLowerCase())
    if (!mapped) throw new Error(`unknown config setting: ${match[1]}`)
    if (values[mapped] !== undefined) throw new Error(`duplicate config setting: ${match[1]}`)
    values[mapped] = match[2] ?? match[3] ?? ''
  }
  for (const key of ['permissionPreset', 'approvalReviewer', 'approvalPolicy']) {
    if (values[key] === undefined) throw new Error(`missing config setting: ${key}`)
  }
  return validatePolicy(values)
}

export function readPermissionConfig(filePath) {
  ensurePermissionConfig(filePath)
  return parsePermissionConfig(readFileSync(filePath, 'utf8'))
}

export function policyForPermissionMode(mode, filePath) {
  switch (mode) {
    case 'auto':
      return { permissionPreset: 'workspace-write', approvalReviewer: 'auto_review', approvalPolicy: 'ask' }
    case 'full':
      return { permissionPreset: 'danger-full-access', approvalReviewer: 'user', approvalPolicy: 'never' }
    case 'custom':
      return readPermissionConfig(filePath)
    case 'ask':
    default:
      return { ...DEFAULT_POLICY }
  }
}
