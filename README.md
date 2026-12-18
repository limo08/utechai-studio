<p align="center">
  <img src="apps/user-web/public/logo.png" alt="UTECHS" width="180">
</p>

<h1 align="center">Utechai Studio Community Edition</h1>

<p align="center">
  A self-hosted enterprise Agent platform built on DeepSeek Harness (DSH).
</p>

<p align="center">
  <strong>English</strong> · <a href="README.zh-CN.md">简体中文</a>
</p>

<p align="center">
  <a href="#start-in-5-minutes"><strong>🚀 Quick Start</strong></a> ·
  <a href="https://utech.oss-cn-beijing.aliyuncs.com/5E22C353-55F1-45AB-B606-0ED16CC99833.mp4"><strong>▶ Watch Demo</strong></a> ·
  <a href="#start-in-5-minutes"><strong>📘 Documentation</strong></a> ·
  <a href="https://github.com/limo08/utechai-studio/releases/latest"><strong>🆕 What's New</strong></a>
</p>

<p align="center">
  <a href="https://github.com/limo08/utechai-studio"><img src="https://img.shields.io/github/stars/limo08/utechai-studio?style=social" alt="GitHub Stars"></a> · <a href="https://linux.do" alt="LINUX DO"><img src="https://shorturl.at/ggSqS" /></a><br>
  If Utechai Studio is useful to you, click <strong>Star</strong> in the upper-right corner to support the project.
</p>

<br>

UTECH brings DSH Agents from development experiments into enterprise production. It combines the DSH Runtime, Skills, Tools and MCP ecosystem with a deployable user workspace, enterprise knowledge, identity and access control, administration, governance and file delivery.

> **In one sentence:** DSH runs the Agent; UTECH brings the Agent into enterprise production.

<br>

<p align="center">
  <img src="assets/dsh-utech-responsibilities-en.png" alt="How DeepSeek Harness and UTECH divide responsibilities" width="760">
</p>

<br>

This repository contains the self-hosted UTECH Community Edition.

## Start in 5 minutes

With Git and Docker Desktop (or Docker Engine with Docker Compose v2) installed:

```bash
git clone https://github.com/limo08/utechai-studio.git
cd utechai-studio
chmod +x utech
./utech up
```

Then open:

```text
http://localhost:3000/admin/setup
```

The launcher pulls the project's prebuilt images, waits for the services to become healthy and prints the setup address. No `.env` file or local image build is required. Windows users should run UTECH inside an Ubuntu WSL 2 distribution; see [Quick Start](#start-in-5-minutes).

The default `./utech up` pulls the UTECH application images from GHCR (`ghcr.io/limo08/utechai-studio-*`) and the infrastructure images from Docker Hub. Mirror selection is explicit; no regional mirror is configured. Use the same command with `update` when upgrading. Source builds remain `./utech up --build` without a mirror flag.

If `.env` pins `UTECH_VERSION`, the same tag must exist in the selected registry. Back up your data before switching an existing deployment between registries.

> Got UTECH running? Please click **Star** in the upper-right corner. It helps more developers discover the project.

## Product demo

See UTECH in action in the complete product walkthrough:

<p align="center">
  <a href="https://utech.oss-cn-beijing.aliyuncs.com/5E22C353-55F1-45AB-B606-0ED16CC99833.mp4"><strong>▶ Watch the UTECH demo video</strong></a>
</p>

The video opens in your browser and can be played directly without downloading it first.

## Why UTECH

Running an Agent demo is very different from operating an Agent platform for a team. UTECH provides the product and infrastructure layer around DSH so you can move into real use without assembling authentication, knowledge, administration, governance and delivery systems yourself.

- **Stay native to DSH.** Use the official DSH Runtime, Skills, Tools, MCP integrations and sub-agent capabilities instead of adopting a disconnected proprietary runtime.
- **Deploy a complete product.** Start the user workspace, admin console, APIs, document processing, retrieval and infrastructure together with Docker Compose.
- **Keep control of models and data.** Connect your own model providers and keep application data, knowledge and runtime services in your deployment.
- **Serve users as well as developers.** Give employees a usable workspace while administrators manage accounts, models, knowledge, capabilities, quotas and audit records.
- **Grow without rebuilding the foundation.** Begin with the self-hosted Community Edition and retain the same shared source foundation as deployment requirements expand.

If you only need a low-level Agent runtime, DSH may be enough. Choose UTECH when you need to turn that runtime into a deployable, manageable product for real users.

## What UTECH provides

| Capability | What you can do |
| --- | --- |
| DSH-native Agent runtime | Use planning, tool calls, Skills, sub-agents and governed execution through the bundled DSH Runtime Host. |
| Enterprise knowledge and research | Search internal documents and public sources, run multi-round research, retain citations and inspect supporting evidence. |
| Document and multimodal intelligence | Parse PDF, DOCX, XLSX, PPTX, CSV and Markdown files, including images, charts and other visual content. |
| Content and file generation | Create reports, articles, PPTX presentation files, spreadsheets, PDFs and Markdown deliverables. |
| Skills, Tools and MCP | Reuse workflows and connect HTTP or MCP services to business systems. |
| Automation and governance | Schedule tasks, require approval for sensitive tool actions, trace executions and retain generated artifacts. |
| DAG workflow orchestration | Build visual workflows, test drafts, and publish them as tenant-scoped tools the model can call. |
| Enterprise administration | Manage organizations, users, roles, models, knowledge, Skills, Tools, audit records and runtime health. |

Typical use cases include enterprise knowledge Q&A, policy and project-material retrieval, multi-source research, competitive analysis, report and presentation generation, spreadsheet processing, translation, template filling and controlled system integration.

## DAG workflow orchestration

The admin console includes a visual DAG editor for turning repeatable business procedures into controlled workflows. Define a process once, test it with sample inputs, and publish it; a published workflow is exposed to the model as a tenant-scoped tool that the Agent can call during a conversation.

- **Visual canvas.** Compose `start`, `end`, `LLM`, `tool`, `condition`, `variable` and `parallel` nodes, connect them through default or true/false ports, and configure prompts, capability calls, conditions, variables, inputs and outputs in the side panel. The graph is validated when saved: it must have exactly one start node, at least one end node, no cycles, no unreachable nodes and only valid branch connections. The editor also provides undo/redo, multi-select, copy/paste, auto layout, a minimap and zoom controls.
- **Controlled lifecycle.** A new workflow starts as a draft. Test runs execute the current draft and are never exposed to the model. Publishing creates an immutable version and makes the workflow available; later edits are stored as a draft until the next publish. Workflows that are not published can be disabled, re-enabled or deleted.
- **Model-facing tool.** Each published workflow becomes a `dagflow_<slug>` tool. Its display name, description, "when to use" guidance and input/output schema are derived from the graph. Publishing, disabling or updating a workflow takes effect at the next conversation turn.
- **Deterministic execution.** Runs execute in topological order. A condition node activates exactly one outgoing branch, and a node reached by several active branches runs once (OR-merge). Every run records node status, duration, output and error, and a long-running run can be cancelled.
- **Tenant isolation.** Definitions, versions and run records are scoped to the tenant. The admin API forwards requests with the internal service token, and the control plane runs inside chat-api; no additional service is deployed.

Configure run timeouts for the chat-api service:

```env
DAG_WORKFLOW_DEFAULT_RUNTIME_SECONDS=300
DAG_WORKFLOW_MAX_RUNTIME_SECONDS=1800
```

Open **Workflow Orchestration** in the admin console to create and test workflows. DAG workflows are separate from DSH Workflow Studio: DAG workflows are explicit, model-callable processes, while DSH workflows orchestrate native multi-agent automation.

## Community Edition

A tenant created by the self-hosted setup flow is marked as `community`:

- no member-count limit;
- billing and commercial plan enforcement are disabled;
- self-managed model connections are enabled;
- data and runtime services remain in your own deployment.

The repository includes the Web user workspace, administration console, conversation and Agent APIs, DSH Runtime Host, document parser and retrieval services, and Docker deployment configuration.

### Browser Agent and Code Agent

The self-hosted Web workspace supports chat, research, knowledge, files and content generation. To work with **local folders** or use **Code Agent**, this repository includes a source-available community desktop shell under [`apps/desktop-electron/`](apps/desktop-electron/README.md). It runs an Electron window connected to your self-hosted UTECH service and uses a local DSH Runtime Host for workspace files, Code Agent, project terminal and Git integration.

To use **Browser Agent**, install UTECH Desktop from the [releases page](https://github.com/limo08/utechai-studio/releases) and connect it to your self-hosted UTECH service. The official UTECH Desktop is distributed separately as proprietary software; its source code is not included in this repository and is not part of the Community Edition source release.

| Capability | Self-hosted Web | Desktop |
| --- | :---: | :---: |
| Chat, research and enterprise knowledge | ✓ | ✓ |
| Document understanding and content generation | ✓ | ✓ |
| Local folders, Code Agent, terminal and Git | — | ✓ (desktop shell in this repository) |
| Browser Agent | — | ✓ (official UTECH Desktop) |
| Requires a self-hosted UTECH service | ✓ | ✓, connects to that service |
| Source included in this repository | ✓ | Community desktop shell included; official UTECH Desktop distributed separately |

## Community Edition vs. Enterprise Edition

This repository contains the self-hosted **Community Edition** plus a reference implementation of the enterprise knowledge-permission extension package under [`extensions/knowledge_acl/`](extensions/knowledge_acl/README.md). The package ships both the backend service modules and the admin UI as one releasable unit. The core runtime exposes stable extension points, so the same source foundation can run either the community behaviour or an enterprise extension package.

| Dimension | Community Edition (this repository) | Enterprise Edition (extension package) |
| --- | --- | --- |
| Distribution | Source available in this repository under the [UTECH Community License](LICENSE) | Separately distributed package |
| Tenant edition | `community` | `enterprise` |
| Member limit | Unlimited | Per contract |
| Billing and commercial plans | Disabled | Available |
| Model connections | Self-managed | Self-managed or managed |
| Tenant isolation | Yes (`main_id`) | Yes (`main_id`) |
| Knowledge access control | Tenant-level isolation; personal knowledge owner and active share grants | Department, role and user ACL; directory inheritance; allow and deny rules; effective-permission preview |
| Sensitive information | Not masked | Field- and chunk-level masking, for example order amounts visible only to authorized roles |
| Access approval | Not included | Optional request and approval workflows |
| Identity | Password login | Enterprise SSO, SMS or email verification and self-registration as configured |
| Audit and compliance | Basic audit records | Extended access audit, policy change history and export |
| Customization | Shared source foundation | Customer-specific policies and console extensions |
| Support | Community support | Commercial support |

Enterprise packages are loaded through the core extension points:

| Service | Environment variable |
| --- | --- |
| chat-api | `UTECH_PRODUCT_EXTENSION_MODULE` |
| admin-api | `UTECH_ADMIN_PRODUCT_EXTENSION_MODULE` |
| document-parser | `UTECH_DOC_PROCESSING_RETRIEVAL_POLICY_MODULE` |
| user-web | `UTECH_PRODUCT_UI_EXTENSION` |
| admin-web | `UTECH_ADMIN_PRODUCT_UI_EXTENSION` |

Without an enterprise extension, UTECH enforces tenant isolation and personal-knowledge ownership and sharing only. Fine-grained department, role, field-level and chunk-level access control requires the enterprise extension package. See [`extensions/knowledge_acl/README.md`](extensions/knowledge_acl/README.md) for the included implementation, data model and management API.

`./dev.sh` loads the included extension by default. Set `UTECH_ENTERPRISE_EXTENSIONS=0` to run the community behaviour.

> Deploy all required backend extension modules together. A partial deployment, for example an admin API policy without the matching retrieval policy, can produce inconsistent enforcement.

> In production, set `KNOWLEDGE_ACL_REQUIRED=true` on admin-api. Startup then fails when no admin knowledge policy is configured, instead of silently falling back to tenant-wide access.

## Architecture

```mermaid
flowchart LR
    U[User workspace] --> G[Gateway]
    A[Admin console] --> G
    G --> C[Chat API]
    G --> M[Admin API]
    C --> D[DSH Runtime Host]
    C --> P[Document services]
    M --> P
    C --> S[(MongoDB / Redis / Weaviate)]
    M --> S
    P --> S
```

The default Docker Compose deployment starts 12 services: the gateway, two Web applications, three application APIs, the DSH Runtime Host, a document worker, MongoDB, Redis, Weaviate and a one-time secret bootstrap service.

DAG workflow orchestration is part of chat-api (`app/dag_runtime`), so it requires no additional service or port.

## Deployment and operations

### Requirements and platform notes

- Git
- Docker Desktop, or Docker Engine with Docker Compose v2 or newer (`docker compose` or standalone `docker-compose`)
- at least 8 GB of available memory
- at least 20 GB of available disk space for images and application data
- network access to GHCR and Docker Hub during the initial image pull
- credentials for at least one compatible model API to complete setup

The quick-start command above works on Linux and macOS. The launcher pulls the selected UTECH and infrastructure images sequentially and keeps retrying network failures until the pull succeeds or the user presses `Ctrl+C`. The first startup downloads several container images and can take some time. Normal users do **not** need to build the images locally.

On Windows, use Docker Desktop with WSL 2 and Ubuntu. Check that Ubuntu exists with `wsl -l -v`, then enter it explicitly with `wsl -d Ubuntu`; do not run UTECH from a prompt beginning with `docker-desktop:`. See [Quick Start](#start-in-5-minutes) for the Windows setup steps.

You can also start the default GHCR/Docker Hub images directly with `docker compose up -d`, including from Windows PowerShell or Command Prompt. Neither command requires an `.env` file, but native Compose pulls in parallel and does not provide the launcher's continuous retry loop or readiness wait. To build and start local images from source instead, use `./utech up --build`.

Open:

```text
http://localhost:3000/admin/setup
```

The setup wizard checks the deployment and guides you through creating the organization and initial accounts, connecting a default chat model, and optionally configuring embedding, reranking, vision, image generation and Web search providers. Provider credentials are encrypted before storage.

For offline or LAN-only installs, see [restricted-network deployment and setup troubleshooting](deploy/RESTRICTED_NETWORKS.md).

After setup:

| Entry | Default URL | Purpose |
| --- | --- | --- |
| User workspace | `http://localhost:3000/` | Conversations, research, knowledge, files and content generation |
| Admin console | `http://localhost:3000/admin/` | Users, models, knowledge, Skills, Tools and governance |
| Setup wizard | `http://localhost:3000/admin/setup` | First-run initialization only |

### Common operations

```bash
./utech status
./utech logs chat-api
./utech restart
./utech update
./utech fix       # Only for sequence conflicts reported during upgrade; pauses chat
./utech backup /path/on/a/large-disk/utech-backup
./utech down       # Stop containers and preserve data
./utech down -v    # Permanently delete UTECH data after confirmation
```

For production, pin a release tag instead of using `latest`, and back up data before upgrades. See [Quick Start](#start-in-5-minutes) for setup details.

### Configuration

The default local deployment does not require an `.env` file. To change the public port, canonical URL, image version or volume prefix:

```bash
cp .env.example .env
```

```env
UTECH_PORT=3000
UTECH_PLUGIN_UI_PORT=3100
UTECH_VOLUME_PREFIX=utech
UTECH_IMAGE_PREFIX=ghcr.io/limo08/utechai-studio
UTECH_VERSION=vX.Y.Z
PUBLIC_BASE_URL=https://utech.example.com
```

Keep `UTECH_VOLUME_PREFIX` stable after first startup. DNS, TLS certificates and the external reverse proxy remain the deployment operator's responsibility.
Set a distinct `UTECH_PLUGIN_UI_PORT` for each deployment on the same host. For HTTPS, configure `UTECH_PLUGIN_UI_PUBLIC_ORIGIN` to a separate HTTPS origin routed to the plugin UI gateway port.

## Build from source

Building locally is intended for contributors and developers. Build and start
the source tree with:

```bash
./utech up --build
```

To build the images without starting the services:

```bash
./utech build
```

Source builds download Playwright, LibreOffice, Docling and model assets, so they need substantially more time and disk space than the prebuilt-image path.

## Repository layout

| Path | Component |
| --- | --- |
| `apps/user-web/` | Vue 3 user workspace |
| `apps/admin-web/` | Vue 3 setup and administration console |
| `apps/admin-web/src/views/dag-workflows/` | Visual DAG workflow list and editor |
| `services/chat-api/` | FastAPI conversation, task, Agent, Skill and DSH gateway |
| `services/chat-api/app/dag_runtime/` | DAG workflow validation, versioning, execution and the model-tool catalog |
| `services/chat-api/dsh/runtime-host/` | Node.js DSH Runtime Host |
| `services/admin-api/` | FastAPI organization, user, model and platform management API |
| `services/admin-api/app/api/routes/dag_runtime.py` | Tenant-scoped admin proxy for DAG workflows |
| `services/document-parser/` | Document parsing, preview, retrieval API and worker |
| `extensions/` | Enterprise extension packages; `knowledge_acl/` ships both the knowledge-permission backend and admin UI |
| `deploy/` | Bootstrap and gateway configuration |

## Contributing and support

Issues and feature requests are welcome. Clear use cases and reproducible feedback may be implemented quickly when they benefit the wider community. A recent example is the ability to install external Skills directly from ZIP packages.

- [GitHub Discussions](https://github.com/limo08/utechai-studio/discussions) for questions, ideas and deployment experience
- [GitHub Issues](https://github.com/limo08/utechai-studio/issues) for reproducible bugs
- [Contribution guide](CONTRIBUTING.md)
- [Security policy](SECURITY.md)
- [Community support policy](SUPPORT.md)
- Security, commercial licensing and support: [GitHub Issues](https://github.com/limo08/utechai-studio/issues)

Before submitting a change, run the relevant checks described in [CONTRIBUTING.md](CONTRIBUTING.md). At minimum, the repository hygiene check is:

```bash
python3 scripts/check_open_source_hygiene.py
```

## License

UTECH is source-available under the [UTECH Community License](LICENSE), based on Apache License 2.0 with additional conditions. Without written authorization, the license does not permit operating a hosted multi-tenant SaaS offering, removing or modifying the UTECH logo and copyright notices in the included frontends, or selling UTECH or a derivative as an OEM, white-label, or rebranded enterprise Agent platform whose primary product is UTECH itself.

These additional restrictions mean that the UTECH Community License is not the unmodified Apache License 2.0 and should not be represented as an OSI-approved open-source license. For commercial licensing, multi-tenant SaaS authorization, OEM or white-label distribution, or alternative branding rights, contact the maintainers through [GitHub Issues](https://github.com/limo08/utechai-studio/issues).
