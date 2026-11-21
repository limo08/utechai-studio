# UTECH 知识库权限控制扩展包

`knowledge_acl` 是一个完整、可独立发布的扩展包，同时包含后端服务模块和管理端 UI。它通过主仓提供的稳定扩展点加载，不修改社区版的核心数据模型。

发布时只需打包 `extensions/knowledge_acl/` 一个目录，不再需要分别提供后端包和 UI 包。

## 已实现能力

| 能力 | 说明 |
| --- | --- |
| 部门隔离 | 按 `org_units` 给目录/文档配置允许或拒绝规则；规则支持继承到子目录和文档 |
| 角色/用户 ACL | 支持岗位角色（`position_roles`）、终端用户（`end_users`）、管理员角色（`admin_accounts.role_name`） |
| 拒绝优先 | 同一资源上拒绝规则始终覆盖允许规则 |
| 目录继承 | 目录规则自动作用于其所有后代目录和文档 |
| 默认策略 | 未配置规则的资源按租户 `defaultEffect` 处理；默认 `allow`，可切换为严格 `deny` |
| 字段级脱敏 | 用正则定义敏感字段（如订单金额），仅允许指定主体查看原文；检索分块、对话全文读取、后台分块详情均返回脱敏文本 |
| 生效权限预览 | 管理端可按「资源 + 主体 + 操作」实时预览最终决策和命中的规则 |
| 规则变更审计 | 规则与脱敏策略的增删改写入 `knowledge_acl_audit_logs` |
| 管理端 UI | 目录树「权限设置」和文档预览「权限」面板；部门、角色、用户、管理员角色均支持多选批量配置 |

## 目录结构

```text
extensions/
└── knowledge_acl/                  # 一个完整扩展包
    ├── README.md
    ├── __init__.py
    ├── backend/                    # 后端：admin-api / chat-api / document-parser
    │   ├── admin_extension.py      # admin-api 入口
    │   ├── chat_extension.py       # chat-api 入口
    │   ├── retrieval_extension.py  # document-parser 入口
    │   ├── admin_api/routes.py     # 管理端 ACL API
    │   ├── engine.py               # 纯 allow/deny 决策引擎
    │   ├── subjects.py             # 主体身份与超级管理员判定
    │   ├── store_async.py          # admin-api/chat-api 数据访问
    │   ├── store_sync.py           # document-parser 数据访问
    │   ├── async_policy.py         # 异步访问策略
    │   ├── retrieval_policy.py     # 同步检索策略 + 脱敏
    │   ├── masking.py              # 字段/分块脱敏
    │   ├── admin_service.py        # 规则 CRUD、预览、审计
    │   └── tests/                  # 决策引擎、脱敏、策略测试
    └── admin_ui/                   # 前端：admin-web UI 扩展
        ├── index.ts                # UI 入口
        ├── api.ts                  # 管理 API 客户端
        ├── AclPermissionsPanel.vue
        ├── KnowledgeDirectoryPermissions.vue
        └── KnowledgeDocumentPermissions.vue
```

## 加载方式

| 服务 | 环境变量 | 值 |
| --- | --- | --- |
| admin-api | `UTECH_ADMIN_PRODUCT_EXTENSION_MODULE` | `knowledge_acl.backend.admin_extension` |
| chat-api | `UTECH_PRODUCT_EXTENSION_MODULE` | `knowledge_acl.backend.chat_extension` |
| document-parser | `UTECH_DOC_PROCESSING_RETRIEVAL_POLICY_MODULE` | `knowledge_acl.backend.retrieval_extension` |
| admin-web | `UTECH_ADMIN_PRODUCT_UI_EXTENSION` | 本包 `admin_ui/index.ts` 的绝对路径 |

同时需要让各服务能导入本包：

```bash
export PYTHONPATH="$PYTHONPATH:/path/to/utech/extensions"
```

`./dev.sh` 默认会设置以上变量并把 `extensions/` 加入 `PYTHONPATH`。如需回到社区行为：

```bash
UTECH_ENTERPRISE_EXTENSIONS=0 ./dev.sh
```

生产环境建议在 admin-api 设置 `KNOWLEDGE_ACL_REQUIRED=true`。未加载策略时启动会失败，避免静默回退为租户内全量可见。

## 数据模型

### `knowledge_acl_bindings`

```json
{
  "_id": "rule-id",
  "main_id": "tenant-id",
  "resource_type": "directory | document",
  "resource_id": "目录 id 或文档 id",
  "subject_type": "everyone | user | department | role | admin | admin_role",
  "subject_id": "对应主体 id；everyone 可为空",
  "permission": "view | download | manage",
  "effect": "allow | deny",
  "deleted_at": null
}
```

权限等级：`view < download < manage`。

- 允许规则需要等级大于等于请求操作；
- 拒绝规则会阻断其等级及更低等级的操作（拒绝 `download` 同时阻断 `manage` 的下载语义，拒绝 `view` 阻断所有操作）；
- 超级管理员、以及开启 `adminFullAccess` 时的管理员账号不受可见性规则限制。

### `knowledge_acl_settings`

按 `main_id` 保存租户级策略：

- `default_effect`：无规则资源的默认行为，`allow` 或 `deny`
- `admin_full_access`：管理员账号是否全量可见
- `superuser_role_ids` / `superuser_role_system_keys`：超级管理员角色
- `masking_enabled`：是否启用字段脱敏

### `knowledge_acl_field_policies`

```json
{
  "name": "订单金额",
  "resource_type": "all | directory | document",
  "resource_id": "",
  "patterns": [{"name": "订单金额", "regex": "订单金额[:：]\\s*[0-9,]+"}],
  "replacement": "[已脱敏]",
  "visible_to": [{"subject_type": "role", "subject_id": "boss-role-id"}]
}
```

不在 `visible_to` 中的主体，在检索分块和后台分块视图中看到的是替换后的文本。

> 二进制原文下载无法做字段级脱敏。敏感文档应通过 `download`/`manage` 权限收口，或关闭下载能力。

## 管理 API

所有接口位于 `/api/enterprise/knowledge-acl`：

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET/PUT | `/settings` | 租户默认策略 |
| GET | `/subjects` | 部门、角色、用户、管理员角色选项 |
| GET | `/bindings?resourceType=&resourceId=&includeInherited=` | 直接与继承规则 |
| POST | `/bindings` | 新增规则 |
| PUT/DELETE | `/bindings/{id}` | 修改/删除规则 |
| POST | `/effective-permission` | 生效权限预览 |
| GET/POST | `/field-policies` | 脱敏规则列表/新增 |
| PUT/DELETE | `/field-policies/{id}` | 修改/删除脱敏规则 |

## 典型场景

### 技术资料只允许技术部访问

1. 在目录「技术资料」打开「权限设置」；
2. 新增：部门 = 技术部，权限 = 查看，效果 = 允许；
3. 把租户默认策略设为 `deny`，或在根目录增加「所有人 / 查看 / 拒绝」规则；
4. 其他部门没有允许规则，因此无法在列表、详情、检索和对话引用中访问。

### 销售客户资料隔离

在「客户资料」目录新增：部门 = 销售部，权限 = 查看，效果 = 允许；其他部门拒绝。

### 订单金额仅老板可见

新增字段脱敏规则：

- 正则：`订单金额[:：]\\s*[0-9,]+`
- 可见主体：岗位角色 = 老板角色
- 替换文本：`[已脱敏]`

## 测试

```bash
PYTHONPATH=extensions \
  services/chat-api/venv/bin/python -m pytest extensions/knowledge_acl/backend/tests -q
```

主仓相关测试：

```bash
cd services/admin-api
PYTHONPATH=.:../../extensions \
  ../../services/chat-api/venv/bin/python -m pytest tests -q
```
