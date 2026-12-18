#!/usr/bin/env node
// Stages everything the installer ships beside the Electron app:
// - .bundle/dsh-runtime-host: pinned DSH Runtime Host + production node_modules
// - .bundle/node: Node.js runtime copied by the release workflow
// - config/default-service.json: optional baked enterprise service address
import { execFileSync } from 'node:child_process'
import { cp, mkdir, readFile, rm, stat, writeFile, chmod } from 'node:fs/promises'
import { existsSync } from 'node:fs'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const appDir = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const repoRoot = resolve(appDir, '..', '..')
const hostDir = process.env.UTECH_DSH_RUNTIME_HOST_DIR || join(repoRoot, 'services', 'chat-api', 'dsh', 'runtime-host')
const bundleDir = join(appDir, '.bundle')
const targetHostDir = join(bundleDir, 'dsh-runtime-host')
const nodeTargetDir = join(bundleDir, 'node')

function log(message) {
  process.stdout.write(`[prepare-runtime] ${message}\n`)
}

async function copyHostSources() {
  await rm(targetHostDir, { recursive: true, force: true })
  await mkdir(targetHostDir, { recursive: true })
  for (const entry of ['src', 'config', 'package.json', 'pnpm-lock.yaml', 'pnpm-workspace.yaml']) {
    const source = join(hostDir, entry)
    if (!existsSync(source)) throw new Error(`Runtime host file is missing: ${source}`)
    await cp(source, join(targetHostDir, entry), { recursive: true })
  }
  const verifyScript = join(hostDir, 'scripts', 'verify-runtime-package.mjs')
  if (existsSync(verifyScript)) {
    await mkdir(join(targetHostDir, 'scripts'), { recursive: true })
    await cp(verifyScript, join(targetHostDir, 'scripts', 'verify-runtime-package.mjs'))
  }
}

function listEnvValues(name) {
  return String(process.env[name] || '').split(',').map(item => item.trim()).filter(Boolean)
}

async function applySupportedArchitectures() {
  const osList = listEnvValues('UTECH_DESKTOP_BUNDLE_OS')
  const cpuList = listEnvValues('UTECH_DESKTOP_BUNDLE_CPU')
  if (osList.length === 0 && cpuList.length === 0) return
  // pnpm 11 reads supportedArchitectures from pnpm-workspace.yaml. Its --cpu
  // CLI flag only accepts one value, so a macOS universal build needs the
  // workspace setting to keep both x64 and arm64 optional native packages.
  const workspacePath = join(targetHostDir, 'pnpm-workspace.yaml')
  const existing = await readFile(workspacePath, 'utf8')
  const lines = ['supportedArchitectures:']
  if (osList.length > 0) {
    lines.push('  os:')
    for (const value of osList) lines.push(`    - ${value}`)
  }
  if (cpuList.length > 0) {
    lines.push('  cpu:')
    for (const value of cpuList) lines.push(`    - ${value}`)
  }
  await writeFile(workspacePath, `${existing.trimEnd()}\n${lines.join('\n')}\n`, 'utf8')
  log(`runtime host supported architectures: os=${osList.join(',') || 'host'} cpu=${cpuList.join(',') || 'host'}`)
}

async function installProductionModules() {
  const pnpm = process.platform === 'win32' ? 'pnpm.cmd' : 'pnpm'
  const args = ['install', '--prod', '--frozen-lockfile', '--node-linker=hoisted']
  if (process.env.UTECH_NPM_REGISTRY) args.push(`--registry=${process.env.UTECH_NPM_REGISTRY}`)
  await applySupportedArchitectures()
  try {
    log('installing production runtime host dependencies with hoisted node_modules')
    execFileSync(pnpm, args, {
      cwd: targetHostDir,
      stdio: 'inherit',
      // Windows cannot spawn .cmd wrappers (pnpm.cmd) with execFile unless a
      // shell is used; Node >=18.20 throws EINVAL otherwise.
      shell: process.platform === 'win32',
    })
  } catch (error) {
    log(`pnpm hoisted install failed: ${error instanceof Error ? error.message : String(error)}`)
    const existingModules = join(hostDir, 'node_modules')
    if (!existsSync(existingModules)) {
      throw new Error('Runtime host node_modules is unavailable; run pnpm install in services/chat-api/dsh/runtime-host first')
    }
    log('falling back to copying the existing runtime host node_modules')
    await cp(existingModules, join(targetHostDir, 'node_modules'), {
      recursive: true,
      verbatimSymlinks: true,
    })
  }
  const installedManifest = join(targetHostDir, 'node_modules', '@deepseek-ai', 'dsh', 'package.json')
  if (!existsSync(installedManifest)) {
    throw new Error('Bundled runtime host node_modules is missing @deepseek-ai/dsh')
  }
  const declared = JSON.parse(await readFile(join(targetHostDir, 'package.json'), 'utf8')).dependencies?.['@deepseek-ai/dsh']
  const installed = JSON.parse(await readFile(installedManifest, 'utf8')).version
  if (declared !== installed) {
    throw new Error(`Bundled DSH version mismatch: declared=${declared} installed=${installed}`)
  }
  log(`bundled @deepseek-ai/dsh ${installed}`)
}

async function stageNodeRuntime() {
  await mkdir(nodeTargetDir, { recursive: true })
  const explicit = String(process.env.UTECH_DESKTOP_NODE_BINARY || '').trim()
  if (!explicit) return
  if (!existsSync(explicit)) throw new Error(`UTECH_DESKTOP_NODE_BINARY does not exist: ${explicit}`)
  const fileName = process.platform === 'win32' ? 'node.exe' : 'node'
  const target = join(nodeTargetDir, fileName)
  await cp(explicit, target)
  if (process.platform !== 'win32') await chmod(target, 0o755)
  log(`staged Node.js runtime from ${explicit}`)
}

async function writeDefaultService() {
  const serviceUrl = String(process.env.UTECH_DESKTOP_DEFAULT_SERVICE_URL || '').trim().replace(/\/+$/, '')
  if (serviceUrl && !/^https?:\/\//i.test(serviceUrl)) {
    throw new Error('UTECH_DESKTOP_DEFAULT_SERVICE_URL must start with http:// or https://')
  }
  const target = join(appDir, 'config', 'default-service.generated.json')
  await mkdir(dirname(target), { recursive: true })
  await writeFile(target, JSON.stringify({ service_url: serviceUrl }, null, 2) + '\n', 'utf8')
  if (serviceUrl) log(`baked default enterprise service address: ${serviceUrl}`)
}

async function directorySize(path) {
  let total = 0
  const stack = [path]
  while (stack.length) {
    const current = stack.pop()
    let info
    try { info = await stat(current) } catch { continue }
    if (info.isDirectory()) {
      const { readdir } = await import('node:fs/promises')
      for (const entry of await readdir(current)) stack.push(join(current, entry))
    } else {
      total += info.size
    }
  }
  return total
}

async function main() {
  if (!existsSync(join(hostDir, 'package.json'))) {
    throw new Error(`DSH Runtime Host directory is invalid: ${hostDir}`)
  }
  await mkdir(bundleDir, { recursive: true })
  await copyHostSources()
  await installProductionModules()
  await stageNodeRuntime()
  await writeDefaultService()
  const bytes = await directorySize(targetHostDir)
  log(`bundled runtime host size: ${(bytes / 1024 / 1024).toFixed(1)} MiB`)
}

main().catch(error => {
  process.stderr.write(`[prepare-runtime] ${error instanceof Error ? error.stack || error.message : String(error)}\n`)
  process.exitCode = 1
})
