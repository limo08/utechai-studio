import { execFile } from 'node:child_process'
import { promises as fs } from 'node:fs'
import { basename, join, relative, resolve, sep } from 'node:path'

const MAX_BUFFER = 8 * 1024 * 1024
const MAX_DIFF_BYTES = 512 * 1024

function execGit(cwd, args, { timeoutMs = 30_000, maxBuffer = MAX_BUFFER } = {}) {
  return new Promise((resolvePromise, reject) => {
    execFile('git', args, {
      cwd,
      timeout: timeoutMs,
      maxBuffer,
      windowsHide: true,
      encoding: 'utf8',
      env: { ...process.env, GIT_TERMINAL_PROMPT: '0', GIT_OPTIONAL_LOCKS: '0' },
    }, (error, stdout, stderr) => {
      if (error) {
        const message = String(stderr || stdout || error.message || 'git command failed').trim()
        const failure = new Error(message)
        failure.code = error.code
        failure.stdout = String(stdout || '')
        failure.stderr = String(stderr || '')
        reject(failure)
        return
      }
      resolvePromise({ stdout: String(stdout || ''), stderr: String(stderr || '') })
    })
  })
}

function trimSlash(value) {
  return String(value || '').replace(/\/+$/, '')
}

function splitLines(text) {
  return String(text || '').split(/\r?\n/).filter(Boolean)
}

function toPosix(value) {
  return String(value || '').split(sep).join('/').replace(/\\/g, '/')
}

async function isGitRepository(cwd) {
  try {
    const { stdout } = await execGit(cwd, ['rev-parse', '--is-inside-work-tree'])
    return stdout.trim() === 'true'
  } catch {
    return false
  }
}

async function safeGit(cwd, args, fallback = '') {
  try {
    return (await execGit(cwd, args)).stdout.trim()
  } catch {
    return fallback
  }
}

function normalizeStatus(x, y) {
  if (x === '?' && y === '?') return '??'
  if (x === 'U' || y === 'U') return 'UU'
  if (x !== ' ' && x !== '?') return x
  if (y !== ' ' && y !== '?') return y
  return x.trim() || y.trim() || 'M'
}

async function readStatusEntries(cwd) {
  if (!(await isGitRepository(cwd))) return []
  const { stdout } = await execGit(cwd, ['-c', 'core.quotepath=false', 'status', '--porcelain=v1', '-uall'])
  const entries = []
  for (const line of String(stdout).split(/\r?\n/)) {
    if (!line.trim()) continue
    const x = line[0] || ' '
    const y = line[1] || ' '
    const rawPath = line.slice(3)
    const path = rawPath.includes(' -> ') ? rawPath.split(' -> ').pop() : rawPath
    entries.push({ path: toPosix(path), status: normalizeStatus(x, y), untracked: x === '?' && y === '?' })
  }
  return entries
}

async function readNumstat(cwd) {
  const map = new Map()
  let text = ''
  try {
    text = (await execGit(cwd, ['diff', '--numstat', 'HEAD'])).stdout
  } catch {
    try {
      text = (await execGit(cwd, ['diff', '--numstat', '--cached'])).stdout
    } catch {
      text = ''
    }
  }
  for (const line of String(text).split(/\r?\n/)) {
    if (!line.trim()) continue
    const parts = line.split('\t')
    if (parts.length < 3) continue
    const additionsRaw = parts[0]
    const deletionsRaw = parts[1]
    const path = parts.slice(2).join('\t').replace(/^"|"$/g, '')
    const binary = additionsRaw === '-' || deletionsRaw === '-'
    map.set(toPosix(path), {
      additions: binary ? null : Number(additionsRaw),
      deletions: binary ? null : Number(deletionsRaw),
      binary,
    })
  }
  return map
}

async function looksBinary(filePath) {
  try {
    const handle = await fs.open(filePath, 'r')
    try {
      const buffer = Buffer.alloc(4096)
      const { bytesRead } = await handle.read(buffer, 0, buffer.length, 0)
      return buffer.subarray(0, bytesRead).includes(0)
    } finally {
      await handle.close()
    }
  } catch {
    return false
  }
}

async function untrackedStats(cwd, relativePath) {
  const absolute = join(cwd, relativePath)
  try {
    const stat = await fs.stat(absolute)
    if (stat.isDirectory()) return { additions: 0, deletions: 0, binary: false }
    if (stat.size > 2 * 1024 * 1024) return { additions: null, deletions: null, binary: false }
    if (await looksBinary(absolute)) return { additions: null, deletions: null, binary: true }
    const content = await fs.readFile(absolute, 'utf8')
    const lines = content ? content.split(/\r?\n/).length - (content.endsWith('\n') ? 1 : 0) : 0
    return { additions: Math.max(0, lines), deletions: 0, binary: false }
  } catch {
    return { additions: 0, deletions: 0, binary: false }
  }
}

export async function gitBranchSnapshot(cwd) {
  if (!(await isGitRepository(cwd))) throw new Error('Workspace is not a Git repository')
  const currentBranch = await safeGit(cwd, ['symbolic-ref', '--quiet', '--short', 'HEAD'], '')
  const headCommit = await safeGit(cwd, ['rev-parse', 'HEAD'], '')
  const statusText = await safeGit(cwd, ['status', '--porcelain=v1'], '')
  const refs = await safeGit(cwd, [
    'for-each-ref',
    '--format=%(refname)%09%(objectname)%09%(refname:short)',
    'refs/heads', 'refs/remotes',
  ], '')
  const branches = []
  for (const line of splitLines(refs)) {
    const [fullRef, commit, short] = line.split('\t')
    if (!fullRef || !commit || !short) continue
    if (fullRef.endsWith('/HEAD')) continue
    const kind = fullRef.startsWith('refs/heads/') ? 'local' : 'remote'
    const name = kind === 'local' ? short : short.replace(/^[^/]+\//, '')
    if (!name) continue
    branches.push({ name, full_ref: fullRef, kind, commit, current: kind === 'local' && name === currentBranch })
  }
  branches.sort((left, right) => Number(right.current) - Number(left.current)
    || left.kind.localeCompare(right.kind) || left.name.localeCompare(right.name))
  return {
    current_branch: currentBranch || 'HEAD',
    head_commit: headCommit,
    detached: !currentBranch && Boolean(headCommit),
    dirty: Boolean(statusText.trim()),
    branches,
  }
}

export async function switchBranch(cwd, fullRef) {
  const ref = String(fullRef || '').trim()
  if (!ref.startsWith('refs/heads/') && !ref.startsWith('refs/remotes/')) {
    throw new Error('invalid branch reference')
  }
  if (ref.startsWith('refs/heads/')) {
    await execGit(cwd, ['switch', ref.slice('refs/heads/'.length)])
  } else {
    const remoteBranch = ref.slice('refs/remotes/'.length)
    const localName = remoteBranch.includes('/') ? remoteBranch.slice(remoteBranch.indexOf('/') + 1) : remoteBranch
    try {
      await execGit(cwd, ['switch', localName])
    } catch {
      await execGit(cwd, ['switch', '-c', localName, '--track', ref])
    }
  }
  return await gitBranchSnapshot(cwd)
}

export async function createBranch(cwd, name, sourceRef = 'HEAD') {
  const branch = String(name || '').trim()
  if (!branch) throw new Error('branch name is required')
  await execGit(cwd, ['check-ref-format', '--branch', branch])
  const source = String(sourceRef || 'HEAD').trim() || 'HEAD'
  await execGit(cwd, ['switch', '-c', branch, source])
  return await gitBranchSnapshot(cwd)
}

export async function createWorktree(cwd, worktreePath, commit) {
  await execGit(cwd, ['worktree', 'add', '--detach', worktreePath, commit], { timeoutMs: 120_000 })
  return worktreePath
}

export async function removeWorktree(cwd, worktreePath) {
  try {
    await execGit(cwd, ['worktree', 'remove', '--force', worktreePath], { timeoutMs: 60_000 })
  } catch {
    // fall through to filesystem cleanup
  }
  try { await fs.rm(worktreePath, { recursive: true, force: true }) } catch { /* ignore */ }
  try { await execGit(cwd, ['worktree', 'prune']) } catch { /* ignore */ }
}

export async function workspaceSummary(cwd) {
  const gitAvailable = await isGitRepository(cwd)
  if (!gitAvailable) {
    return {
      generated_at: Date.now(),
      branch: '',
      changes: [],
      git_available: false,
      head_commit: '',
      upstream: '',
      ahead: null,
      behind: null,
      remote_names: [],
    }
  }
  const status = await gitBranchSnapshot(cwd)
  const branch = status.current_branch === 'HEAD' ? '' : status.current_branch
  const entries = await readStatusEntries(cwd)
  const numstat = await readNumstat(cwd)
  const changes = []
  for (const entry of entries) {
    const stats = numstat.get(entry.path) || (entry.untracked
      ? await untrackedStats(cwd, entry.path)
      : { additions: 0, deletions: 0, binary: false })
    changes.push({
      path: entry.path,
      status: entry.status,
      additions: stats.additions,
      deletions: stats.deletions,
      binary: stats.binary,
    })
  }
  changes.sort((left, right) => left.path.localeCompare(right.path))
  const upstream = await safeGit(cwd, ['rev-parse', '--abbrev-ref', '--symbolic-full-name', '@{u}'], '')
  let ahead = null
  let behind = null
  if (upstream) {
    const counts = await safeGit(cwd, ['rev-list', '--left-right', '--count', 'HEAD...@{u}'], '')
    const [left, right] = counts.split(/\s+/).map(Number)
    if (Number.isFinite(left) && Number.isFinite(right)) {
      ahead = left
      behind = right
    }
  }
  const remoteNames = splitLines(await safeGit(cwd, ['remote'], ''))
  return {
    generated_at: Date.now(),
    branch,
    changes,
    git_available: true,
    head_commit: status.head_commit,
    upstream,
    ahead,
    behind,
    remote_names: remoteNames,
  }
}

async function walkFiles(root, dir, depth, output, limit) {
  if (output.length >= limit) return
  let entries = []
  try {
    entries = await fs.readdir(dir, { withFileTypes: true })
  } catch {
    return
  }
  entries.sort((left, right) => Number(right.isDirectory()) - Number(left.isDirectory())
    || left.name.localeCompare(right.name))
  for (const entry of entries) {
    if (output.length >= limit) return
    if (entry.name === '.git' || entry.name === 'node_modules') continue
    const absolute = join(dir, entry.name)
    const rel = toPosix(relative(root, absolute))
    if (entry.isDirectory()) {
      output.push({ path: rel, kind: 'directory', depth })
      await walkFiles(root, absolute, depth + 1, output, limit)
    } else if (entry.isFile()) {
      output.push({ path: rel, kind: 'file', depth })
    }
  }
}

function clampDiff(diff, maxBytes = MAX_DIFF_BYTES) {
  const text = String(diff || '')
  const buffer = Buffer.from(text, 'utf8')
  if (buffer.length <= maxBytes) return { diff: text, truncated: false }
  return { diff: buffer.subarray(0, maxBytes).toString('utf8'), truncated: true }
}

export async function inspectWorkspace(cwd) {
  const summary = await workspaceSummary(cwd)
  const files = []
  await walkFiles(cwd, cwd, 0, files, 2000)
  let rawDiff = ''
  if (summary.git_available) {
    try {
      rawDiff = (await execGit(cwd, ['diff', 'HEAD'], { maxBuffer: 16 * 1024 * 1024 })).stdout
    } catch {
      try {
        rawDiff = (await execGit(cwd, ['diff', '--cached'], { maxBuffer: 16 * 1024 * 1024 })).stdout
      } catch { rawDiff = '' }
    }
  }
  const clamped = clampDiff(rawDiff)
  return {
    generated_at: summary.generated_at,
    branch: summary.branch,
    files,
    changes: summary.changes,
    diff: clamped.diff,
    diff_truncated: clamped.truncated,
    git_available: summary.git_available,
  }
}

export function resolveWorkspacePath(cwd, relativePath) {
  const root = resolve(cwd)
  const requested = String(relativePath || '').replace(/^[/\\]+/, '')
  const absolute = resolve(root, requested)
  const rel = relative(root, absolute)
  if (rel === '..' || rel.startsWith(`..${sep}`) || resolve(root, rel) !== absolute) {
    throw new Error('path escapes the Workspace')
  }
  return { root, absolute, relative: toPosix(rel) }
}

export async function fileDiff(cwd, relativePath) {
  if (!(await isGitRepository(cwd))) throw new Error('Workspace is not a Git repository')
  const { absolute, relative: rel } = resolveWorkspacePath(cwd, relativePath)
  if (!rel) throw new Error('file path is required')
  const entries = await readStatusEntries(cwd)
  const entry = entries.find(item => item.path === rel)
  let raw = ''
  let binary = false
  if (entry?.untracked) {
    if (await looksBinary(absolute)) {
      binary = true
    } else {
      const content = await fs.readFile(absolute, 'utf8').catch(() => '')
      const lines = content.split(/\r?\n/)
      if (lines.length && lines[lines.length - 1] === '') lines.pop()
      raw = [
        `diff --git a/${rel} b/${rel}`,
        'new file mode 100644',
        '--- /dev/null',
        `+++ b/${rel}`,
        `@@ -0,0 +1,${lines.length} @@`,
        ...lines.map(line => `+${line}`),
      ].join('\n') + '\n'
    }
  } else {
    try {
      raw = (await execGit(cwd, ['diff', 'HEAD', '--', rel], { maxBuffer: 16 * 1024 * 1024 })).stdout
    } catch {
      raw = (await execGit(cwd, ['diff', '--', rel], { maxBuffer: 16 * 1024 * 1024 })).stdout
    }
    if (raw.includes('Binary files') && raw.includes('differ')) binary = true
  }
  const clamped = clampDiff(raw)
  return { path: rel, diff: clamped.diff, truncated: clamped.truncated, binary }
}

async function currentBranch(cwd) {
  return await safeGit(cwd, ['symbolic-ref', '--quiet', '--short', 'HEAD'], '')
}

export async function pushChanges(cwd, expectedCommitHash) {
  if (!(await isGitRepository(cwd))) throw new Error('Workspace is not a Git repository')
  const branch = await currentBranch(cwd)
  if (!branch) throw new Error('cannot push from a detached HEAD')
  const head = await safeGit(cwd, ['rev-parse', 'HEAD'], '')
  if (!head) throw new Error('Workspace has no commits to push')
  if (expectedCommitHash && String(expectedCommitHash) !== head) {
    throw new Error('Workspace changed after commit; refresh and try again')
  }
  const remotes = splitLines(await safeGit(cwd, ['remote'], ''))
  if (remotes.length === 0) throw new Error('Workspace has no Git remote configured')
  const remote = remotes.includes('origin') ? 'origin' : remotes[0]
  await execGit(cwd, ['push', '-u', remote, branch], { timeoutMs: 120_000, maxBuffer: 16 * 1024 * 1024 })
  const upstream = await safeGit(cwd, ['rev-parse', '--abbrev-ref', '--symbolic-full-name', '@{u}'], `${remote}/${branch}`)
  return { commit_hash: head, branch, remote, upstream }
}

export async function commitChanges(cwd, message, { push = false, branchName } = {}) {
  if (!(await isGitRepository(cwd))) throw new Error('Workspace is not a Git repository')
  const text = String(message || '').trim()
  if (!text) throw new Error('commit message is required')
  await execGit(cwd, ['add', '-A'])
  const branch = await currentBranch(cwd)
  if (branchName) {
    const target = String(branchName).trim()
    await execGit(cwd, ['check-ref-format', '--branch', target])
    if (branch !== target) {
      if (!branch) {
        try {
          await execGit(cwd, ['switch', '-c', target])
        } catch {
          await execGit(cwd, ['switch', target])
        }
      } else {
        throw new Error(`Workspace is on branch ${branch}; switch to ${target} first`)
      }
    }
  }
  try {
    await execGit(cwd, ['commit', '-m', text], { timeoutMs: 60_000 })
  } catch (error) {
    const detail = String(error?.message || '')
    if (detail.includes('nothing to commit')) throw new Error('No changes to commit')
    throw error
  }
  const commitHash = await safeGit(cwd, ['rev-parse', 'HEAD'], '')
  const shortHash = await safeGit(cwd, ['rev-parse', '--short', 'HEAD'], commitHash.slice(0, 8))
  const changedFiles = splitLines(await safeGit(cwd, ['show', '--pretty=format:', '--name-only', 'HEAD'], '')).length
  const result = {
    commit_hash: commitHash,
    short_hash: shortHash,
    branch: (await currentBranch(cwd)) || branch || '',
    message: text,
    changed_files: changedFiles,
  }
  if (push) {
    try {
      result.push = await pushChanges(cwd, commitHash)
    } catch (error) {
      result.push_error = error instanceof Error ? error.message : String(error)
    }
  }
  return result
}

export function workspaceNameFromPath(value) {
  return basename(trimSlash(value)) || basename(value)
}

export async function gitIsRepository(cwd) {
  return await isGitRepository(cwd)
}

export async function resolveGitRef(cwd, ref) {
  const value = String(ref || 'HEAD').trim() || 'HEAD'
  try {
    const { stdout } = await execGit(cwd, ['rev-parse', '--verify', `${value}^{commit}`])
    return stdout.trim()
  } catch {
    return ''
  }
}

export async function currentGitBranch(cwd) {
  return await currentBranch(cwd)
}

export async function gitHeadCommit(cwd) {
  return await safeGit(cwd, ['rev-parse', 'HEAD'], '')
}
