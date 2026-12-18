<p align="center">
  <img src="apps/user-web/public/logo.png" alt="UTECHS" width="180">
</p>

<h1 align="center">UTECH 社区版</h1>

<p align="center">
  基于 DeepSeek Harness（DSH）构建的可私有化部署企业 Agent 平台。
</p>

<p align="center">
  <a href="README.md">English</a> · <strong>简体中文</strong>
</p>

<p align="center">
  <a href="#5-分钟快速启动"><strong>🚀 快速开始</strong></a> ·
  <a href="https://utech.oss-cn-beijing.aliyuncs.com/5E22C353-55F1-45AB-B606-0ED16CC99833.mp4"><strong>▶ 产品演示</strong></a> ·
  <a href="#5-分钟快速启动"><strong>📘 使用文档</strong></a> ·
  <a href="https://github.com/limo08/utechai-studio/releases/latest"><strong>🆕 最新更新</strong></a>
</p>

<p align="center">
  <a href="https://github.com/limo08/utechai-studio"><img src="https://img.shields.io/github/stars/limo08/utechai-studio?style=social" alt="GitHub Stars"></a> · <a href="https://linux.do" alt="LINUX DO"><img src="https://shorturl.at/ggSqS" /></a><br>
  如果 UTECH 对你有帮助，请点击页面右上角的 <strong>Star</strong> 支持项目。
</p>

<br>

UTECH 帮助企业将 DSH Agent 从开发验证推进到生产使用。它在 DSH Runtime、Skill、工具和 MCP 生态之上，提供可部署的用户工作台、企业知识、身份与权限、管理治理和文件交付能力。

<br>

> **一句话理解 UTECH：** DSH 负责智能体如何运行，UTECH 负责智能体如何进入企业生产环境。

<br>

<p align="center">
  <img src="assets/dsh-utech-responsibilities-zh-cn.png" alt="DeepSeek Harness 与 UTECH 的职责分工" width="760">
</p>

<br>

本仓库包含可私有化部署的 UTECH 社区版。

## 5 分钟快速启动

安装 Git 和 Docker Desktop（或 Docker Engine 与 Docker Compose v2）后执行：

```bash
git clone https://github.com/limo08/utechai-studio.git
cd utechai-studio
chmod +x utech
./utech --lang zh-CN up
```

随后打开：

```text
http://localhost:3000/admin/setup
```

启动器会拉取本项目预构建镜像、等待服务健康并输出初始化地址，无需创建 `.env` 文件，也无需在本地构建镜像。Windows 用户应在 Ubuntu WSL 2 发行版中运行 UTECH，完整步骤见[5 分钟快速启动](#5-分钟快速启动)。

默认的 `./utech up` 会从 GHCR（`ghcr.io/limo08/utechai-studio-*`）拉取 UTECH 应用镜像，并从 Docker Hub 拉取基础镜像。镜像源由命令明确指定，不根据语言或 IP 自动猜测，当前未配置任何区域镜像源。升级时使用相同的 `update` 命令。从源码构建仍使用 `./utech up --build`。

如果 `.env` 中固定了 `UTECH_VERSION`，所选仓库也必须有相同标签。现有部署切换镜像源前请先备份数据。

> 已经成功运行 UTECH？欢迎点击页面右上角的 **Star**，让更多开发者发现这个项目。

## 产品演示

通过完整的产品演示视频了解 UTECH：

<p align="center">
  <a href="https://utech.oss-cn-beijing.aliyuncs.com/5E22C353-55F1-45AB-B606-0ED16CC99833.mp4"><strong>▶ 播放 UTECH 产品演示</strong></a>
</p>

视频将在浏览器中打开，无需提前下载即可直接播放。

## 为什么选择 UTECH

让 Agent 完成一次演示，与让一个 Agent 平台真正服务团队是两件事。UTECH 在 DSH 周围提供完整的产品与基础设施层，让你无需自行拼装身份、知识、管理、治理和交付系统，就能进入真实使用。

- **保持 DSH 原生。** 直接使用官方 DSH Runtime、Skill、工具、MCP 集成和子智能体能力，不引入割裂的私有运行时。
- **部署的是完整产品。** 通过 Docker Compose 一次启动用户工作台、管理后台、API、文档处理、检索和基础设施。
- **模型和数据由自己掌控。** 连接自己的模型服务，并将应用数据、企业知识和运行服务保留在自己的部署环境中。
- **同时服务员工和管理员。** 员工使用完整工作台，管理员统一管理账号、模型、知识、能力、配额和审计记录。
- **需求增长时无需重建基础。** 从可私有化部署的社区版起步，并在部署需求扩大时继续使用同一套共享源码基础。

如果你只需要底层 Agent Runtime，DSH 可能已经足够；当你需要把 Runtime 变成可部署、可管理、能服务真实用户的产品时，选择 UTECH。

## UTECH 提供什么

| 能力 | 可以完成的工作 |
| --- | --- |
| DSH 原生 Agent Runtime | 通过内置 DSH Runtime Host 使用任务规划、工具调用、Skill、子智能体和受控执行能力。 |
| 企业知识与研究 | 检索内部文档和公开信息，执行多轮研究，保留引用并查看支撑依据。 |
| 文档与多模态理解 | 解析 PDF、DOCX、XLSX、PPTX、CSV、Markdown，以及文档中的图片、图表等视觉内容。 |
| 内容与文件生成 | 生成报告、文章、PPTX 演示文稿、电子表格、PDF 和 Markdown 等交付成果。 |
| Skill、工具与 MCP | 复用工作流，通过 HTTP 或 MCP 服务连接企业业务系统。 |
| 自动化与治理 | 创建定时任务，对敏感工具操作进行审批，追踪执行过程并留存产物。 |
| DAG 流程编排 | 通过可视化画布编排流程，测试草稿后发布为租户内可供模型调用的工具。 |
| 企业管理后台 | 管理组织、用户、角色、模型、知识、Skill、工具、审计记录和运行状态。 |

典型场景包括企业知识问答、制度与项目资料检索、多源研究、竞品分析、报告和 PPT 生成、表格处理、翻译、模板填充，以及受控的业务系统集成。

## DAG 流程编排

管理后台内置可视化 DAG 编辑器，可将重复性的业务流程沉淀为受控流程：先定义、用样例输入测试，再发布。发布后，流程会作为租户内的模型工具暴露给 Agent，在对话中按需调用。

- **可视化画布。** 使用 `开始`、`结束`、`大模型`、`能力工具`、`条件分支`、`变量` 和 `并行分支` 节点自由编排，通过默认、成立或不成立端口连线，并在右侧面板配置提示词、能力调用、条件、变量、输入和输出。保存前会校验流程图：必须有且仅有一个开始节点、至少一个结束节点，不能存在循环、不可达节点或非法分支连线。编辑器还提供撤销/重做、多选、复制粘贴、自动整理、缩略图和缩放。
- **受控生命周期。** 新建流程默认为草稿；测试运行只执行当前草稿，不会暴露给模型。发布后生成不可变版本并对外生效；后续修改先保存为草稿，再次发布后才更新工具。非发布状态的流程可以停用、重新启用或删除。
- **模型工具。** 每个已发布流程会生成 `dagflow_<slug>` 工具，工具名称、描述、“何时使用”说明以及输入/输出结构均由流程图推导。发布、停用或修改会在下一轮对话时生效。
- **确定性执行。** 运行按拓扑顺序执行；条件节点只会激活一个分支，多条分支汇入同一节点时该节点只执行一次（OR 合并）。每次运行都会记录节点状态、耗时、输出和错误，长时间运行可以取消。
- **租户隔离。** 流程定义、版本和运行记录均按租户隔离；管理端通过内部服务令牌转发请求，控制平面运行在 chat-api 内，无需额外部署服务。

在 chat-api 服务中配置运行超时：

```env
DAG_WORKFLOW_DEFAULT_RUNTIME_SECONDS=300
DAG_WORKFLOW_MAX_RUNTIME_SECONDS=1800
```

在管理后台打开 **流程编排** 即可创建和测试流程。DAG 流程编排与 DSH Workflow Studio 相互独立：前者是可供模型调用的显式流程，后者用于编排 DSH 原生多代理自动化。

## 社区版说明

通过私有化初始化流程创建的租户会被标记为 `community`：

- 不限制成员数量；
- 不启用计费和商业套餐限制；
- 支持自行配置模型服务；
- 数据和运行服务保留在部署者自己的环境中。

本仓库包括用户工作台、管理后台、对话与 Agent API、DSH Runtime Host、文档解析与检索服务，以及完整的 Docker 部署配置。

### 浏览器 Agent 与 Code Agent

私有化部署的 Web 工作台支持对话、研究、知识、文件和内容生成。如需处理**本地文件夹**或使用 **Code Agent**，本仓库提供源码化的社区版桌面壳 [`apps/desktop-electron/`](apps/desktop-electron/README.md)：它基于 Electron 连接你自行部署的 UTECH 服务，由本机 DSH Runtime Host 提供本地工作区文件、Code Agent、项目终端和 Git 集成。

如需使用**浏览器 Agent**，请从[发布页面](https://github.com/limo08/utechai-studio/releases)下载安装 UTECH Desktop，并将它连接到你自行部署的 UTECH 服务。官方 UTECH Desktop 是独立分发的专有软件，源码不包含在本仓库中，也不属于社区版源码发布范围。

| 能力 | 私有化 Web 端 | 桌面端 |
| --- | :---: | :---: |
| 对话、研究与企业知识 | ✓ | ✓ |
| 文档理解与内容生成 | ✓ | ✓ |
| 本地文件夹、Code Agent、终端与 Git | — | ✓（本仓库桌面壳） |
| 浏览器 Agent | — | ✓（官方 UTECH Desktop） |
| 是否需要私有化部署 UTECH 服务 | ✓ | ✓，连接该服务 |
| 源码是否包含在本仓库 | ✓ | 社区版桌面壳包含；官方 UTECH Desktop 独立分发 |

## 社区版与企业版对比

本仓库包含可私有化部署的**社区版**，并在 [`extensions/knowledge_acl/`](extensions/knowledge_acl/README.md) 中提供企业知识权限扩展包的参考实现。该扩展包同时包含后端服务模块和管理端 UI，可作为一个整体发布。核心运行时通过稳定的扩展点加载企业扩展，使社区行为与企业能力共享同一套源码基础。

| 维度 | 社区版（本仓库） | 企业版（扩展包） |
| --- | --- | --- |
| 分发方式 | 源码以 [UTECH Community License](LICENSE) 在本仓库提供 | 独立分发扩展包 |
| 租户版本标记 | `community` | `enterprise` |
| 成员数量 | 不限制 | 按合同约定 |
| 计费与商业套餐 | 未启用 | 可用 |
| 模型接入 | 自行配置 | 自行配置或托管 |
| 租户隔离 | ✓（`main_id`） | ✓（`main_id`） |
| 知识文档权限 | 租户级隔离；个人知识的 owner 与有效分享授权 | 部门、角色、用户 ACL；目录继承；允许/拒绝规则；生效权限预览 |
| 敏感信息保护 | 不脱敏 | 字段级与分块级脱敏，例如订单金额仅授权角色可见 |
| 访问审批 | 不包含 | 可选的申请与审批流程 |
| 身份能力 | 账号密码登录 | 企业 SSO、短信/邮箱验证、按配置开放自助注册 |
| 审计与合规 | 基础审计记录 | 扩展访问审计、策略变更历史与导出 |
| 定制能力 | 共享源码基础 | 客户级策略与控制台扩展 |
| 支持方式 | 社区支持 | 商业支持 |

企业扩展包通过核心扩展点加载：

| 服务 | 环境变量 |
| --- | --- |
| chat-api | `UTECH_PRODUCT_EXTENSION_MODULE` |
| admin-api | `UTECH_ADMIN_PRODUCT_EXTENSION_MODULE` |
| document-parser | `UTECH_DOC_PROCESSING_RETRIEVAL_POLICY_MODULE` |
| user-web | `UTECH_PRODUCT_UI_EXTENSION` |
| admin-web | `UTECH_ADMIN_PRODUCT_UI_EXTENSION` |

未加载企业扩展时，UTECH 仅执行租户隔离以及个人知识的所有权与分享校验。部门、角色、字段级和分块级的精细权限控制需要企业版扩展包，具体实现、数据模型与管理 API 见 [`extensions/knowledge_acl/README.md`](extensions/knowledge_acl/README.md)。

`./dev.sh` 默认加载本仓库内的扩展；如需回到社区行为，可设置 `UTECH_ENTERPRISE_EXTENSIONS=0`。

> 请同时部署所有必需的后端扩展模块。只部署部分模块（例如只启用管理端策略而未启用检索策略）可能导致鉴权行为不一致。

> 生产环境请在 admin-api 上设置 `KNOWLEDGE_ACL_REQUIRED=true`。这样在未配置管理端知识策略时启动会直接失败，而不是静默回退为租户内全量可见。

## 系统架构

```mermaid
flowchart LR
    U[用户工作台] --> G[统一网关]
    A[管理后台] --> G
    G --> C[Chat API]
    G --> M[Admin API]
    C --> D[DSH Runtime Host]
    C --> P[文档服务]
    M --> P
    C --> S[(MongoDB / Redis / Weaviate)]
    M --> S
    P --> S
```

默认 Docker Compose 部署会启动 12 个服务：统一网关、两个 Web 应用、三个应用 API、DSH Runtime Host、文档 Worker、MongoDB、Redis、Weaviate，以及一次性的密钥初始化服务。

DAG 流程编排属于 chat-api（`app/dag_runtime`），不需要额外部署服务或端口。

## 部署与运维

### 环境要求与平台说明

- Git
- Docker Desktop，或 Docker Engine 与 Docker Compose v2 及更新版本（支持 `docker compose` 和独立的 `docker-compose`）
- 至少 8 GB 可用内存
- 至少 20 GB 可用磁盘空间，用于镜像和应用数据
- 首次拉取时可以访问 GHCR 和 Docker Hub
- 至少一个兼容模型 API 的访问凭证，用于完成初始化

上方快速启动命令适用于 Linux 和 macOS。启动器会串行拉取所选镜像源的 UTECH 及基础镜像；遇到网络失败时会持续重试，直到拉取成功或用户按 `Ctrl+C` 停止。首次启动需要下载多个容器镜像，可能需要一段时间。普通用户**不需要在本地构建镜像**。

Windows 用户推荐使用 Docker Desktop、WSL 2 与 Ubuntu。请先通过 `wsl -l -v` 确认已经安装 Ubuntu，再使用 `wsl -d Ubuntu` 进入；不要在提示符以 `docker-desktop:` 开头的内部发行版中执行 UTECH。完整步骤见[5 分钟快速启动](#5-分钟快速启动)。

也可以直接执行 `docker compose up -d` 启动默认的 GHCR/Docker Hub 镜像，包括在 Windows PowerShell 或命令提示符中使用。这两种方式默认都不需要 `.env` 文件；但原生 Compose 会并发拉取镜像，不包含启动器的持续重试与健康等待。如需从源码构建本地镜像并启动，请使用 `./utech up --build`。

打开：

```text
http://localhost:3000/admin/setup
```

初始化向导会检查部署状态，并引导你创建组织和初始账号、连接默认对话模型；还可以按需配置 Embedding、Rerank、Vision、图片生成和联网搜索服务。供应商凭证会加密后存储。

如果在离线环境或仅限局域网的环境中部署，请参阅[受限网络部署与初始化排查](deploy/RESTRICTED_NETWORKS.md)。

初始化完成后：

| 入口 | 默认地址 | 用途 |
| --- | --- | --- |
| 用户工作台 | `http://localhost:3000/` | 对话、研究、知识、文件和内容生成 |
| 管理后台 | `http://localhost:3000/admin/` | 用户、模型、知识、Skill、工具和治理配置 |
| 初始化向导 | `http://localhost:3000/admin/setup` | 仅用于首次初始化 |

### 常用运维命令

```bash
./utech status
./utech logs chat-api
./utech restart
./utech update
./utech fix       # 仅在升级提示会话序号冲突时使用；会暂时停止聊天
./utech backup /path/on/a/large-disk/utech-backup
./utech down       # 停止容器并保留数据
./utech down -v    # 确认后永久删除 UTECH 数据
```

生产部署应固定版本标签，不要直接使用 `latest`，升级前先备份数据。部署步骤见[5 分钟快速启动](#5-分钟快速启动)。

### 配置

默认本地部署不需要创建 `.env` 文件。如需修改公开端口、访问地址、镜像版本或数据卷前缀：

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

首次启动后应保持 `UTECH_VOLUME_PREFIX` 不变。DNS、TLS 证书和外部反向代理由部署者负责配置。
同一主机部署多个实例时，每个实例需使用不同的 `UTECH_PLUGIN_UI_PORT`。HTTPS 部署还需将 `UTECH_PLUGIN_UI_PUBLIC_ORIGIN` 设为独立的 HTTPS 地址，并由反向代理转发到插件页面网关端口。

## 从源码构建

本地构建主要面向贡献者和开发人员。使用下面的命令从源码构建并启动：

```bash
./utech up --build
```

如果只构建镜像但不启动服务：

```bash
./utech build
```

源码构建需要下载 Playwright、LibreOffice、Docling 和模型资源，因此会比使用预构建镜像消耗更多时间和磁盘空间。

## 仓库结构

| 路径 | 组件 |
| --- | --- |
| `apps/user-web/` | Vue 3 用户工作台 |
| `apps/admin-web/` | Vue 3 初始化与管理后台 |
| `apps/admin-web/src/views/dag-workflows/` | 可视化 DAG 流程列表与编辑器 |
| `services/chat-api/` | FastAPI 对话、任务、Agent、Skill 和 DSH 网关 |
| `services/chat-api/app/dag_runtime/` | DAG 流程校验、版本管理、执行器和模型工具目录 |
| `services/chat-api/dsh/runtime-host/` | Node.js DSH Runtime Host |
| `services/admin-api/` | FastAPI 组织、用户、模型和平台管理 API |
| `services/admin-api/app/api/routes/dag_runtime.py` | 面向租户的 DAG 流程管理代理 |
| `services/document-parser/` | 文档解析、预览、检索 API 和 Worker |
| `extensions/` | 企业扩展包；`knowledge_acl/` 同时包含知识权限后端模块与管理端 UI |
| `deploy/` | 初始化与统一网关配置 |

## 参与贡献与支持

欢迎提交 Issue 和功能建议。清晰的使用场景和可复现的反馈，如果能够帮助更多社区用户，就有可能被快速实现。例如，近期上线的“通过 ZIP 包直接安装外部 Skill”功能，就来自实际使用需求。

- [GitHub Discussions](https://github.com/limo08/utechai-studio/discussions)：使用问题、功能建议和部署经验交流
- [GitHub Issues](https://github.com/limo08/utechai-studio/issues)：提交可以复现的 Bug
- [贡献指南](CONTRIBUTING.md)
- [安全策略](SECURITY.md)
- [社区支持策略](SUPPORT.md)
- 安全问题、商业授权与支持：[GitHub Issues](https://github.com/limo08/utechai-studio/issues)

### 加入 UTECH 咨询群

扫描下方企业微信活码加入咨询群，获取产品咨询与社区交流支持。

<p align="center">
  <img src="assets/wecom-support-group-qr.png" alt="UTECH 企业微信咨询群二维码" width="240">
</p>

提交改动前，请按 [CONTRIBUTING.md](CONTRIBUTING.md) 运行对应检查。至少应执行仓库开源卫生检查：

```bash
python3 scripts/check_open_source_hygiene.py
```

## 许可证

UTECH 依据 [UTECH Community License](LICENSE) 提供源码。该许可证以 Apache License 2.0 为基础并附加了额外条件：未经书面授权，不允许将 UTECH 作为托管式多租户 SaaS 服务运营，不允许移除或修改所含前端中的 UTECH Logo 与版权声明，也不得将 UTECH 或其衍生版本作为主要产品，以 OEM、White-label（白标）或重新品牌的企业 Agent 平台向第三方商业销售。

由于存在这些附加限制，UTECH Community License 并非未经修改的 Apache License 2.0，也不应被描述为 OSI 认可的开源许可证。如需商业授权、多租户 SaaS 授权、OEM/白标分发或替换品牌，请通过 [GitHub Issues](https://github.com/limo08/utechai-studio/issues) 联系维护者。
