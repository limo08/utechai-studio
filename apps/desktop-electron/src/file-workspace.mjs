import { promises as fs } from 'node:fs'
import { basename, extname, join } from 'node:path'
import { resolveWorkspacePath } from './git-workspace.mjs'

const MAX_PREVIEW_BYTES = 512 * 1024

const LANGUAGE_BY_EXTENSION = new Map(Object.entries({
  '.ts': 'typescript', '.tsx': 'typescript', '.mts': 'typescript', '.cts': 'typescript',
  '.js': 'javascript', '.jsx': 'javascript', '.mjs': 'javascript', '.cjs': 'javascript',
  '.vue': 'vue', '.py': 'python', '.json': 'json', '.jsonc': 'json', '.md': 'markdown',
  '.markdown': 'markdown', '.yml': 'yaml', '.yaml': 'yaml', '.toml': 'toml', '.ini': 'ini',
  '.sh': 'shell', '.bash': 'shell', '.zsh': 'shell', '.css': 'css', '.scss': 'scss',
  '.less': 'less', '.html': 'html', '.htm': 'html', '.xml': 'xml', '.sql': 'sql',
  '.java': 'java', '.kt': 'kotlin', '.go': 'go', '.rs': 'rust', '.c': 'c', '.h': 'c',
  '.cpp': 'cpp', '.hpp': 'cpp', '.cs': 'csharp', '.rb': 'ruby', '.php': 'php',
  '.txt': 'text', '.log': 'text', '.csv': 'csv', '.tsv': 'text', '.env': 'dotenv',
}))

const MIME_BY_EXTENSION = new Map(Object.entries({
  '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.gif': 'image/gif',
  '.webp': 'image/webp', '.bmp': 'image/bmp', '.ico': 'image/x-icon', '.svg': 'image/svg+xml',
  '.pdf': 'application/pdf', '.json': 'application/json', '.md': 'text/markdown',
  '.html': 'text/html', '.css': 'text/css', '.js': 'text/javascript', '.ts': 'text/typescript',
}))

const IMAGE_EXTENSIONS = new Set(['.png', '.jpg', '.jpeg', '.gif', '.webp', '.bmp', '.ico', '.svg'])

export async function listWorkspaceDirectory(root, relativePath = '') {
  const { absolute, relative } = resolveWorkspacePath(root, relativePath)
  const stat = await fs.stat(absolute)
  if (!stat.isDirectory()) throw new Error('path is not a directory')
  const entries = await fs.readdir(absolute, { withFileTypes: true })
  const result = []
  for (const entry of entries) {
    if (entry.name === '.git') continue
    const entryPath = relative ? `${relative}/${entry.name}` : entry.name
    if (entry.isDirectory()) {
      result.push({ name: entry.name, path: entryPath, kind: 'directory', size: null })
    } else if (entry.isFile()) {
      let size = null
      try { size = (await fs.stat(join(absolute, entry.name))).size } catch { size = null }
      result.push({ name: entry.name, path: entryPath, kind: 'file', size })
    }
  }
  result.sort((left, right) => Number(right.kind === 'directory') - Number(left.kind === 'directory')
    || left.name.localeCompare(right.name))
  return result
}

export async function previewWorkspaceFile(root, relativePath, { maxBytes = MAX_PREVIEW_BYTES } = {}) {
  const { absolute, relative } = resolveWorkspacePath(root, relativePath)
  const stat = await fs.stat(absolute)
  if (!stat.isFile()) throw new Error('path is not a file')
  const extension = extname(absolute).toLowerCase()
  const name = basename(absolute)
  const mimeType = MIME_BY_EXTENSION.get(extension) || 'application/octet-stream'
  if (IMAGE_EXTENSIONS.has(extension)) {
    const buffer = stat.size > 4 * 1024 * 1024
      ? (await fs.open(absolute, 'r').then(async handle => {
          try {
            const data = Buffer.alloc(4 * 1024 * 1024)
            const { bytesRead } = await handle.read(data, 0, data.length, 0)
            return data.subarray(0, bytesRead)
          } finally { await handle.close() }
        }))
      : await fs.readFile(absolute)
    return {
      path: relative,
      name,
      kind: 'image',
      language: 'image',
      content: `data:${mimeType};base64,${buffer.toString('base64')}`,
      mime_type: mimeType,
      size: stat.size,
      truncated: stat.size > buffer.length,
    }
  }
  const handle = await fs.open(absolute, 'r')
  let buffer
  try {
    const length = Math.min(stat.size, maxBytes)
    buffer = Buffer.alloc(length)
    const { bytesRead } = await handle.read(buffer, 0, length, 0)
    buffer = buffer.subarray(0, bytesRead)
  } finally {
    await handle.close()
  }
  const truncated = stat.size > buffer.length
  const binary = buffer.includes(0) || (!LANGUAGE_BY_EXTENSION.has(extension) && mimeType === 'application/octet-stream' && looksBinaryBytes(buffer))
  if (binary) {
    return {
      path: relative,
      name,
      kind: 'binary',
      language: 'binary',
      content: '',
      mime_type: mimeType,
      size: stat.size,
      truncated,
    }
  }
  return {
    path: relative,
    name,
    kind: 'text',
    language: LANGUAGE_BY_EXTENSION.get(extension) || 'text',
    content: buffer.toString('utf8'),
    mime_type: mimeType === 'application/octet-stream' ? 'text/plain' : mimeType,
    size: stat.size,
    truncated,
  }
}

function looksBinaryBytes(buffer) {
  for (let index = 0; index < buffer.length; index += 1) {
    if (buffer[index] === 0) return true
  }
  return false
}
