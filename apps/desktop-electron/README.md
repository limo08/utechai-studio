# UTECH Desktop (community shell)

Electron desktop shell for UTECH Community Edition. It connects to a self-hosted
UTECH service and runs a **local DSH Runtime Host** on the user's machine so
employees can work with local folders (Code Agent, workspace files, project
terminal and Git) while the enterprise service remains the model, quota, policy
and audit plane.

The official UTECH Desktop distribution remains a separately distributed
product; this shell focuses on local Workspaces. Embedded browser automation and
signed automatic updates are intentionally disabled (`embeddedBrowser: false`,
`desktopUpdates: false`) in this shell.

## What runs where

- **Enterprise service (`service_url`)**: serves the Web UI, `/askai-api/api/...`,
  tenant isolation, model access and quota.
- **Local DSH Runtime Host**: spawned by the Electron main process on loopback
  with a per-launch bearer token and storage under the app `userData` directory
  (`dsh-runtime/`). It runs the pinned `services/chat-api/dsh/runtime-host`
  packages, the workspace registry, Code sessions, approvals and questions.
- **Desktop shell (`apps/desktop-electron`)**:
  - `src/main.mjs` - window, navigation policy, IPC registration, host lifecycle.
  - `src/preload.cjs` - exposes the `window.__ASKAI_ELECTRON__` bridge contract
    consumed by `apps/user-web/src/platform/electron.ts`.
  - `src/bridge.mjs` - implements the web/test bridge: settings, enterprise
    connect, compatibility, workspaces, Code sessions, event pump and the
    desktop-specific surfaces (files, Git, terminal, approvals, questions).
  - `src/runtime-host.mjs` - supervises the local DSH Runtime Host process.
  - `src/runtime-client.mjs` - authenticated HTTP/NDJSON client for the host.
  - `src/server-api.mjs` - calls the existing `/api/desktop/dsh/...` control
    plane endpoints. Only `dsh_workspace_id` and device identity are stored on
    the server; local filesystem paths never leave the device through bindings.
  - `src/event-projector.mjs` - projects DSH native events into
    `ExecutionEventV3`, including approval items, and posts turn events back to
    the server for conversation history.
  - `src/git-workspace.mjs`, `src/file-workspace.mjs`, `src/terminal.mjs`,
    `src/permission-config.mjs` - local inspection and permission helpers.

## Server-side permission and isolation

No server permission model or isolation setting is relaxed. Before using local
Workspaces:

1. The user's position role (or per-user capability override) must allow
   `code_generation`; the `/api/desktop/dsh/*` endpoints reject other users with
   `403 position_role_denied`.
2. The Runtime Profile is issued by `/api/desktop/dsh/runtime-profile` with
   `localWorkspace: true`. Model and tool calls still go through the signed
   enterprise gateways; quota and model access are unchanged.
3. Code execution and local tools execute on the employee's device with the
   employee's OS account. They are outside server container isolation by design.
   Use the built-in permission modes (`ask`, `auto`, `full`, `custom`) and tool
   approvals; `custom` reads `code-permissions.toml` from the app `userData`
   directory (`permission_preset`, `approval_reviewer`, `approval_policy`).

## Prerequisites

- Node.js 24.9+ (the pinned runtime host engine requirement).
- The repository runtime host dependencies:
  ```bash
  cd services/chat-api/dsh/runtime-host
  pnpm install --frozen-lockfile
  ```
- Electron for the shell (downloads an Electron binary):
  ```bash
  cd apps/desktop-electron
  npm install
  ```
- A self-hosted UTECH service reachable from the device.

## Development

```bash
# From repository root: starts the local services and then the Electron shell.
./dev_dsh.sh --desktop

# Or start the shell directly against a running Web dev server on :3000.
cd apps/desktop-electron && npm run dev
```

Environment variables:

| Variable | Purpose |
| --- | --- |
| `UTECH_DESKTOP_DEV_SERVER_URL` | Load the Web UI from this URL (defaults to `http://localhost:3000` when unpackaged). |
| `UTECH_DESKTOP_FORCE_DEV_SERVER=1` | Point `service_url` at the dev server even if a different server was configured. |
| `UTECH_DSH_RUNTIME_HOST_DIR` | Absolute path to the runtime host directory when it is not in the default repository location. |
| `UTECH_DESKTOP_NODE` | Node.js executable used to spawn the runtime host (defaults to `node`; falls back to Electron's Node with `ELECTRON_RUN_AS_NODE=1`). |

## Packaging and GitHub Releases

`electron-builder.yml` packages the shell for Windows (NSIS installer), macOS
(universal DMG/ZIP for Intel and Apple Silicon) and Linux (AppImage + deb). The
installed app ships together with the local DSH Runtime Host and a Node.js 24
runtime, so enterprise users only need to install the package and connect to
their UTECH service.

### How a release is produced

The GitHub Actions workflow `.github/workflows/desktop-release.yml` runs on:

- pushing a tag such as `desktop-v0.1.0`, or
- manual **Actions → Desktop Release → Run workflow**.

It builds all three platforms in a matrix, then creates/updates a GitHub Release
and attaches the installers. Users can download the package for their OS from
the repository **Releases** page and install it like any desktop app.

Optional manual inputs:

| Input | Purpose |
| --- | --- |
| `service_url` | Enterprise service address baked into the installer. The app opens directly into login for this server on first launch. Can also be set as repository variable `UTECH_DESKTOP_SERVICE_URL`. |
| `tag` | Release tag to create/update (defaults to `desktop-v<version>` from `package.json`). |

After installation the user can sign in immediately (the app loads the
enterprise service Web UI). If no default service address was baked in, the
first screen asks for the address once; it is saved on the device.

### What is bundled

- `src/**/*`, `renderer/**/*`, `config/**/*` in the app ASAR.
- `resources/dsh-runtime-host` - pinned DSH Runtime Host (`src`, `config`,
  `package.json`) with production `node_modules` installed per target OS via
  `pnpm install --prod --frozen-lockfile --config.node-linker=hoisted`.
- `resources/node` - Node.js 24 runtime: `node.exe` on Windows, `node` on
  Linux, and both `node-x64`/`node-arm64` for the macOS universal build.
- `config/default-service.generated.json` - optional preconfigured enterprise service URL (generated at build time, gitignored).

The macOS universal build merges the x64 and arm64 app bundles with
`@electron/universal`. Because `.bundle/` is staged once and ships both
architectures' native files, its Mach-O binaries are identical in both builds;
`mac.x64ArchFiles` in `electron-builder.yml` marks
`Contents/Resources/dsh-runtime-host/**` (including its `.pnpm` store) and
`Contents/Resources/node/**` so those files are kept as-is instead of being
lipo-merged a second time.

`npm run prepare:bundle` builds `.bundle/` and can be run locally. To package on
your own machine:

```bash
cd apps/desktop-electron
npm install
npm run dist
```

Environment variables for custom builds:

| Variable | Purpose |
| --- | --- |
| `UTECH_DESKTOP_DEFAULT_SERVICE_URL` | Bakes a default enterprise service URL into `config/default-service.generated.json`. |
| `UTECH_DESKTOP_NODE_BINARY` | Copies a specific Node.js executable into `.bundle/node`. |
| `UTECH_DSH_RUNTIME_HOST_DIR` | Alternative runtime host source directory. |
| `UTECH_NPM_REGISTRY` | Registry passed to the bundled runtime host's `pnpm install`. |
| `UTECH_DESKTOP_BUNDLE_OS` / `UTECH_DESKTOP_BUNDLE_CPU` | Platform-specific optional dependencies to include in the bundled runtime host (macOS universal uses `darwin` + `x64,arm64`). |

### Code signing (optional but recommended)

- Windows: configure repository secrets `CSC_LINK` and `CSC_KEY_PASSWORD` with a
  code-signing certificate to avoid SmartScreen warnings.
- macOS: configure `CSC_LINK`/`CSC_KEY_PASSWORD` plus `APPLE_ID`,
  `APPLE_APP_SPECIFIC_PASSWORD` and `APPLE_TEAM_ID` for signing and
  notarization; otherwise Gatekeeper warns on first open.
- Linux AppImage/deb packages work without signing.

Signed application auto-updates are not wired up in this build
(`desktopUpdates: false`); users receive new versions by downloading the new
installer from the Release page.

Security notes: keep `contextIsolation: true`, `nodeIntegration: false` and
`sandbox: true` in `BrowserWindow`; preserve UTECH branding and copyright
notices in the frontend per `LICENSE`.

## Current scope

- Local Workspace selection, workspace rename/delete, Git branch list/switch/create,
  worktree creation, local and worktree Code sessions.
- Code turn streaming, approvals, user questions, cancellation, workspace file
  browser/preview, unified diffs, Git summary/commit/push, and pipe-based project
  terminals.
- Not included in this community shell: embedded browser automation, automatic
  application updates, task-level change undo, rich PTY terminal resizing, and
  presented-file open/save integration.

## Tests

```bash
cd apps/desktop-electron
npm test
```

The integration test starts the real pinned DSH Runtime Host with a stub model
gateway and verifies Code session creation, streaming, V3 projection, and server
turn-event posting.
