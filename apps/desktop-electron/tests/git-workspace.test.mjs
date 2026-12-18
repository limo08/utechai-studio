import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { mkdtemp, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import test from 'node:test'
import {
  commitChanges,
  fileDiff,
  gitBranchSnapshot,
  inspectWorkspace,
  resolveGitRef,
  workspaceSummary,
} from '../src/git-workspace.mjs'

function git(cwd, args) {
  execFileSync('git', args, { cwd, stdio: 'ignore' })
}

test('summarizes, diffs and commits a local Git workspace', async (t) => {
  let available = true
  try {
    execFileSync('git', ['--version'], { stdio: 'ignore' })
  } catch {
    available = false
  }
  if (!available) {
    t.skip('git is not installed')
    return
  }
  const root = await mkdtemp(join(tmpdir(), 'utech-git-'))
  try {
    git(root, ['init', '-b', 'main'])
    git(root, ['config', 'user.email', 'desktop@example.com'])
    git(root, ['config', 'user.name', 'UTECH Desktop'])
    await writeFile(join(root, 'README.md'), 'hello\n')
    git(root, ['add', '-A'])
    git(root, ['commit', '-m', 'initial'])

    await writeFile(join(root, 'README.md'), 'hello\nworld\n')
    await writeFile(join(root, 'new.txt'), 'new file\n')

    const snapshot = await gitBranchSnapshot(root)
    assert.equal(snapshot.current_branch, 'main')
    assert.equal(snapshot.dirty, true)

    const summary = await workspaceSummary(root)
    assert.equal(summary.git_available, true)
    assert.equal(summary.branch, 'main')
    assert.deepEqual(summary.changes.map(item => [item.path, item.status]).sort(), [
      ['README.md', 'M'], ['new.txt', '??'],
    ])
    const modified = summary.changes.find(item => item.path === 'README.md')
    assert.equal(modified.additions, 1)
    assert.equal(modified.deletions, 0)

    const diff = await fileDiff(root, 'README.md')
    assert.match(diff.diff, /\+world/)

    const inspected = await inspectWorkspace(root)
    assert.ok(inspected.files.some(item => item.path === 'README.md'))

    const committed = await commitChanges(root, 'Update files')
    assert.equal(committed.branch, 'main')
    assert.equal(committed.changed_files, 2)
    assert.equal(await resolveGitRef(root, 'HEAD'), committed.commit_hash)

    const clean = await workspaceSummary(root)
    assert.equal(clean.changes.length, 0)
  } finally {
    await rm(root, { recursive: true, force: true })
  }
})
