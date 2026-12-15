"""Tenant data source configurations managed from the admin settings page."""

from __future__ import annotations

import asyncio
import datetime
import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.api.deps import get_current_admin_user
from app.api.time_utils import utc_iso
from app.core.db import get_db
from app.repositories.model_repository import decrypt_secret, encrypt_secret, mask_secret
from app.services import data_source_connectivity, data_source_resources

router = APIRouter()

COLLECTION = "data_source_configs"


def _field(key: str, *, required: bool = True, secret: bool = False, default: str = "", max_length: int = 2000) -> dict[str, Any]:
    return {"key": key, "required": required, "secret": secret, "default": default, "maxLength": max_length}


PROVIDER_CATALOG: list[dict[str, Any]] = [
    {
        "key": "confluence",
        "label": "Confluence",
        "fields": [
            _field("baseUrl", default="https://your-domain.atlassian.net/wiki", max_length=500),
            _field("username", max_length=200),
            _field("apiToken", secret=True),
            _field("spaceKeys", required=False, max_length=500),
        ],
    },
    {
        "key": "notion",
        "label": "Notion",
        "fields": [
            _field("integrationToken", secret=True),
            _field("databaseId", required=False, max_length=300),
        ],
    },
    {
        "key": "google_drive",
        "label": "Google Drive",
        "fields": [
            _field("clientId", max_length=500),
            _field("clientSecret", secret=True),
            _field("refreshToken", secret=True),
            _field("folderId", required=False, max_length=300),
        ],
    },
    {
        "key": "gmail",
        "label": "Gmail",
        "fields": [
            _field("clientId", max_length=500),
            _field("clientSecret", secret=True),
            _field("refreshToken", secret=True),
            _field("mailbox", required=False, max_length=300),
        ],
    },
    {
        "key": "google_cloud_storage",
        "label": "Google Cloud Storage",
        "fields": [
            _field("bucket", max_length=300),
            _field("projectId", max_length=300),
            _field("credentialsJson", secret=True, max_length=8000),
            _field("prefix", required=False, max_length=500),
        ],
    },
    {
        "key": "oracle_storage",
        "label": "Oracle Storage",
        "fields": [
            _field("namespace", max_length=300),
            _field("bucket", max_length=300),
            _field("region", max_length=120),
            _field("accessKey", max_length=500),
            _field("secretKey", secret=True),
        ],
    },
    {
        "key": "s3",
        "label": "S3",
        "fields": [
            _field("bucket", max_length=300),
            _field("region", max_length=120),
            _field("accessKeyId", max_length=500),
            _field("secretAccessKey", secret=True),
            _field("endpoint", required=False, max_length=500),
            _field("prefix", required=False, max_length=500),
        ],
    },
    {
        "key": "r2",
        "label": "R2",
        "fields": [
            _field("bucket", max_length=300),
            _field("accountId", max_length=300),
            _field("accessKeyId", max_length=500),
            _field("secretAccessKey", secret=True),
            _field("prefix", required=False, max_length=500),
        ],
    },
    {
        "key": "jira",
        "label": "Jira",
        "fields": [
            _field("baseUrl", default="https://your-domain.atlassian.net", max_length=500),
            _field("email", max_length=300),
            _field("apiToken", secret=True),
            _field("projectKeys", required=False, max_length=500),
        ],
    },
    {
        "key": "box",
        "label": "Box",
        "fields": [
            _field("clientId", max_length=500),
            _field("clientSecret", secret=True),
            _field("accessToken", secret=True),
        ],
    },
    {
        "key": "dropbox",
        "label": "Dropbox",
        "fields": [
            _field("accessToken", secret=True),
            _field("folderPath", required=False, max_length=500),
        ],
    },
    {
        "key": "bitbucket",
        "label": "Bitbucket",
        "fields": [
            _field("workspace", max_length=300),
            _field("username", max_length=300),
            _field("appPassword", secret=True),
        ],
    },
    {
        "key": "gitlab",
        "label": "GitLab",
        "fields": [
            _field("baseUrl", default="https://gitlab.com", max_length=500),
            _field("accessToken", secret=True),
            _field("projectIds", required=False, max_length=500),
        ],
    },
    {
        "key": "github",
        "label": "GitHub",
        "fields": [
            _field("accessToken", secret=True),
            _field("baseUrl", required=False, default="https://api.github.com", max_length=500),
            _field("repositories", required=False, max_length=500),
        ],
    },
    {
        "key": "moodle",
        "label": "Moodle",
        "fields": [
            _field("baseUrl", max_length=500),
            _field("token", secret=True),
            _field("courseIds", required=False, max_length=500),
        ],
    },
    {
        "key": "discord",
        "label": "Discord",
        "fields": [
            _field("guildId", max_length=300),
            _field("botToken", secret=True),
        ],
    },
    {
        "key": "zendesk",
        "label": "Zendesk",
        "fields": [
            _field("subdomain", max_length=300),
            _field("email", max_length=300),
            _field("apiToken", secret=True),
        ],
    },
    {
        "key": "webdav",
        "label": "WebDAV",
        "fields": [
            _field("baseUrl", max_length=500),
            _field("username", required=False, max_length=300),
            _field("password", required=False, secret=True),
            _field("remotePath", required=False, max_length=500),
        ],
    },
    {
        "key": "airtable",
        "label": "Airtable",
        "fields": [
            _field("apiKey", secret=True),
            _field("baseId", max_length=300),
            _field("tableName", required=False, max_length=300),
        ],
    },
    {
        "key": "asana",
        "label": "Asana",
        "fields": [
            _field("accessToken", secret=True),
            _field("workspaceId", max_length=300),
        ],
    },
    # Additional connectors
    {
        "key": "imap",
        "label": "IMAP",
        "fields": [
            _field("host", max_length=300),
            _field("port", default="993", max_length=10),
            _field("username", max_length=300),
            _field("password", secret=True),
            _field("mailboxes", required=False, max_length=500),
        ],
    },
    {
        "key": "lark",
        "label": "Lark",
        "fields": [
            _field("appId", max_length=300),
            _field("appSecret", secret=True),
            _field("folderToken", required=False, max_length=500),
        ],
    },
    {
        "key": "dingtalk_ai_table",
        "label": "Dingtalk AI Table",
        "fields": [
            _field("appKey", max_length=300),
            _field("appSecret", secret=True),
            _field("baseId", max_length=300),
            _field("tableId", required=False, max_length=300),
        ],
    },
    {
        "key": "seafile",
        "label": "SeaFile",
        "fields": [
            _field("serverUrl", max_length=500),
            _field("username", max_length=300),
            _field("password", secret=True),
            _field("libraryId", required=False, max_length=300),
        ],
    },
    {
        "key": "mysql",
        "label": "MySQL",
        "fields": [
            _field("host", max_length=300),
            _field("port", default="3306", max_length=10),
            _field("database", max_length=300),
            _field("username", max_length=300),
            _field("password", secret=True),
            _field("query", required=False, max_length=8000),
        ],
    },
    {
        "key": "postgresql",
        "label": "PostgreSQL",
        "fields": [
            _field("host", max_length=300),
            _field("port", default="5432", max_length=10),
            _field("database", max_length=300),
            _field("username", max_length=300),
            _field("password", secret=True),
            _field("query", required=False, max_length=8000),
        ],
    },
    {
        "key": "bigquery",
        "label": "BigQuery",
        "fields": [
            _field("projectId", max_length=300),
            _field("datasetId", max_length=300),
            _field("credentialsJson", secret=True, max_length=8000),
            _field("query", required=False, max_length=8000),
        ],
    },
    {
        "key": "rest_api",
        "label": "REST API",
        "fields": [
            _field("baseUrl", max_length=500),
            _field("authHeader", required=False, default="Authorization", max_length=200),
            _field("authToken", required=False, secret=True),
            _field("headers", required=False, max_length=4000),
            _field("params", required=False, max_length=4000),
        ],
    },
    {
        "key": "rss",
        "label": "RSS",
        "fields": [
            _field("feedUrl", max_length=500),
        ],
    },
    {
        "key": "onedrive",
        "label": "OneDrive",
        "fields": [
            _field("clientId", max_length=500),
            _field("clientSecret", secret=True),
            _field("refreshToken", secret=True),
            _field("driveId", required=False, max_length=300),
            _field("folderId", required=False, max_length=300),
        ],
    },
    {
        "key": "outlook",
        "label": "Outlook",
        "fields": [
            _field("clientId", max_length=500),
            _field("clientSecret", secret=True),
            _field("refreshToken", secret=True),
            _field("mailbox", required=False, max_length=300),
        ],
    },
    {
        "key": "salesforce",
        "label": "Salesforce",
        "fields": [
            _field("instanceUrl", max_length=500),
            _field("clientId", max_length=500),
            _field("clientSecret", secret=True),
            _field("refreshToken", secret=True),
            _field("soql", required=False, max_length=8000),
        ],
    },
    {
        "key": "azure_blob_storage",
        "label": "Azure Blob Storage",
        "require_any_of": ["connectionString", "accountKey", "sasToken"],
        "fields": [
            _field("accountName", required=False, max_length=300),
            _field("container", max_length=300),
            _field("connectionString", required=False, secret=True, max_length=4000),
            _field("accountKey", required=False, secret=True, max_length=2000),
            _field("sasToken", required=False, secret=True, max_length=4000),
        ],
    },
    {
        "key": "microsoft_teams",
        "label": "Microsoft Teams",
        "fields": [
            _field("tenantId", max_length=300),
            _field("clientId", max_length=500),
            _field("clientSecret", secret=True),
            _field("teamId", required=False, max_length=300),
            _field("channelId", required=False, max_length=300),
        ],
    },
    {
        "key": "slack",
        "label": "Slack",
        "fields": [
            _field("botToken", secret=True),
            _field("channelIds", required=False, max_length=500),
        ],
    },
    {
        "key": "sharepoint",
        "label": "SharePoint",
        "fields": [
            _field("tenantId", max_length=300),
            _field("clientId", max_length=500),
            _field("clientSecret", secret=True),
            _field("siteUrl", max_length=500),
            _field("libraryName", required=False, max_length=300),
        ],
    },
    # Common database connectors
    {
        "key": "oracle_db",
        "label": "Oracle Database",
        "fields": [
            _field("host", max_length=300),
            _field("port", default="1521", max_length=10),
            _field("serviceName", max_length=300),
            _field("username", max_length=300),
            _field("password", secret=True),
            _field("query", required=False, max_length=8000),
        ],
    },
    {
        "key": "sql_server",
        "label": "SQL Server",
        "fields": [
            _field("host", max_length=300),
            _field("port", default="1433", max_length=10),
            _field("database", max_length=300),
            _field("username", max_length=300),
            _field("password", secret=True),
            _field("query", required=False, max_length=8000),
        ],
    },
    {
        "key": "mongodb",
        "label": "MongoDB",
        "fields": [
            _field("uri", secret=True, max_length=1000),
            _field("database", required=False, max_length=300),
            _field("collection", required=False, max_length=300),
        ],
    },
    {
        "key": "redis",
        "label": "Redis",
        "fields": [
            _field("host", max_length=300),
            _field("port", default="6379", max_length=10),
            _field("password", required=False, secret=True),
            _field("db", required=False, default="0", max_length=10),
            _field("keyPattern", required=False, max_length=500),
        ],
    },
    {
        "key": "mariadb",
        "label": "MariaDB",
        "fields": [
            _field("host", max_length=300),
            _field("port", default="3306", max_length=10),
            _field("database", max_length=300),
            _field("username", max_length=300),
            _field("password", secret=True),
            _field("query", required=False, max_length=8000),
        ],
    },
    {
        "key": "clickhouse",
        "label": "ClickHouse",
        "fields": [
            _field("host", max_length=300),
            _field("port", default="8123", max_length=10),
            _field("database", max_length=300),
            _field("username", max_length=300),
            _field("password", secret=True),
            _field("query", required=False, max_length=8000),
        ],
    },
    {
        "key": "snowflake",
        "label": "Snowflake",
        "fields": [
            _field("account", max_length=300),
            _field("warehouse", required=False, max_length=300),
            _field("database", max_length=300),
            _field("schema", required=False, max_length=300),
            _field("role", required=False, max_length=300),
            _field("username", max_length=300),
            _field("password", secret=True),
            _field("query", required=False, max_length=8000),
        ],
    },
    {
        "key": "elasticsearch",
        "label": "Elasticsearch",
        "fields": [
            _field("baseUrl", max_length=500),
            _field("index", max_length=300),
            _field("username", required=False, max_length=300),
            _field("password", required=False, secret=True),
            _field("apiKey", required=False, secret=True),
        ],
    },
    {
        "key": "dameng",
        "label": "Dameng",
        "fields": [
            _field("host", max_length=300),
            _field("port", default="5236", max_length=10),
            _field("schema", max_length=300),
            _field("username", max_length=300),
            _field("password", secret=True),
            _field("query", required=False, max_length=8000),
        ],
    },
    {
        "key": "oceanbase",
        "label": "OceanBase",
        "fields": [
            _field("host", max_length=300),
            _field("port", default="2881", max_length=10),
            _field("tenant", max_length=300),
            _field("database", max_length=300),
            _field("username", max_length=300),
            _field("password", secret=True),
            _field("query", required=False, max_length=8000),
        ],
    },
    {
        "key": "sqlite",
        "label": "SQLite",
        "fields": [
            _field("filePath", max_length=1000),
            _field("query", required=False, max_length=8000),
        ],
    },
    {
        "key": "oss",
        "label": "Alibaba Cloud OSS",
        "fields": [
            _field("bucket", max_length=300),
            _field("endpoint", max_length=500),
            _field("accessKeyId", max_length=500),
            _field("accessKeySecret", secret=True),
            _field("prefix", required=False, max_length=500),
        ],
    },
    {
        "key": "tencent_cos",
        "label": "Tencent Cloud COS",
        "fields": [
            _field("bucket", max_length=300),
            _field("region", max_length=120),
            _field("secretId", max_length=500),
            _field("secretKey", secret=True),
            _field("prefix", required=False, max_length=500),
        ],
    },
    {
        "key": "huawei_obs",
        "label": "Huawei Cloud OBS",
        "fields": [
            _field("bucket", max_length=300),
            _field("endpoint", max_length=500),
            _field("accessKeyId", max_length=500),
            _field("secretAccessKey", secret=True),
            _field("prefix", required=False, max_length=500),
        ],
    },
    {
        "key": "baidu_bos",
        "label": "Baidu Cloud BOS",
        "fields": [
            _field("bucket", max_length=300),
            _field("endpoint", max_length=500),
            _field("accessKeyId", max_length=500),
            _field("secretAccessKey", secret=True),
            _field("prefix", required=False, max_length=500),
        ],
    },
    {
        "key": "qiniu_kodo",
        "label": "Qiniu Kodo",
        "fields": [
            _field("bucket", max_length=300),
            _field("domain", max_length=500),
            _field("accessKey", max_length=500),
            _field("secretKey", secret=True),
            _field("prefix", required=False, max_length=500),
        ],
    },
    {
        "key": "volcengine_tos",
        "label": "Volcengine TOS",
        "fields": [
            _field("bucket", max_length=300),
            _field("endpoint", max_length=500),
            _field("region", max_length=120),
            _field("accessKeyId", max_length=500),
            _field("secretAccessKey", secret=True),
            _field("prefix", required=False, max_length=500),
        ],
    },
    {
        "key": "jdcloud_oss",
        "label": "JD Cloud OSS",
        "fields": [
            _field("bucket", max_length=300),
            _field("endpoint", max_length=500),
            _field("region", max_length=120),
            _field("accessKeyId", max_length=500),
            _field("secretAccessKey", secret=True),
            _field("prefix", required=False, max_length=500),
        ],
    },
    {
        "key": "ks3",
        "label": "Kingsoft Cloud KS3",
        "fields": [
            _field("bucket", max_length=300),
            _field("endpoint", max_length=500),
            _field("accessKeyId", max_length=500),
            _field("secretAccessKey", secret=True),
            _field("prefix", required=False, max_length=500),
        ],
    },
    {
        "key": "ucloud_us3",
        "label": "UCloud US3",
        "fields": [
            _field("bucket", max_length=300),
            _field("endpoint", max_length=500),
            _field("region", max_length=120),
            _field("publicKey", max_length=500),
            _field("privateKey", secret=True),
            _field("prefix", required=False, max_length=500),
        ],
    },
    {
        "key": "minio",
        "label": "MinIO",
        "fields": [
            _field("endpoint", max_length=500),
            _field("bucket", max_length=300),
            _field("accessKeyId", max_length=500),
            _field("secretAccessKey", secret=True),
            _field("region", required=False, max_length=120),
            _field("prefix", required=False, max_length=500),
        ],
    },
    {
        "key": "ibm_cos",
        "label": "IBM Cloud Object Storage",
        "fields": [
            _field("endpoint", max_length=500),
            _field("bucket", max_length=300),
            _field("accessKeyId", max_length=500),
            _field("secretAccessKey", secret=True),
            _field("prefix", required=False, max_length=500),
        ],
    },
    {
        "key": "backblaze_b2",
        "label": "Backblaze B2",
        "fields": [
            _field("endpoint", max_length=500),
            _field("bucket", max_length=300),
            _field("applicationKeyId", max_length=500),
            _field("applicationKey", secret=True),
            _field("prefix", required=False, max_length=500),
        ],
    },
    {
        "key": "digitalocean_spaces",
        "label": "DigitalOcean Spaces",
        "fields": [
            _field("bucket", max_length=300),
            _field("region", max_length=120),
            _field("accessKeyId", max_length=500),
            _field("secretAccessKey", secret=True),
            _field("prefix", required=False, max_length=500),
        ],
    },
    {
        "key": "wasabi",
        "label": "Wasabi",
        "fields": [
            _field("bucket", max_length=300),
            _field("region", max_length=120),
            _field("accessKeyId", max_length=500),
            _field("secretAccessKey", secret=True),
            _field("endpoint", required=False, max_length=500),
            _field("prefix", required=False, max_length=500),
        ],
    },
]

PROVIDER_MAP: dict[str, dict[str, Any]] = {item["key"]: item for item in PROVIDER_CATALOG}


class DataSourcePayload(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    provider: str = Field(min_length=1, max_length=64)
    enabled: bool = True
    config: dict[str, Any] = Field(default_factory=dict)


class DataSourceStatusPayload(BaseModel):
    enabled: bool


class DataSourceTestPayload(BaseModel):
    provider: str = Field(min_length=1, max_length=64)
    config: dict[str, Any] = Field(default_factory=dict)
    dataSourceId: str = Field(default="", max_length=128)


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def _main_id(current_user: dict[str, Any]) -> str:
    return str(current_user.get("main_id") or "default")


def _actor(current_user: dict[str, Any]) -> str:
    return str(current_user.get("username") or "")


def _provider_def(provider: str) -> dict[str, Any]:
    definition = PROVIDER_MAP.get(provider)
    if not definition:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="不支持的数据源类型")
    return definition


def _stored_config(doc: dict[str, Any] | None) -> tuple[dict[str, str], dict[str, dict[str, str]]]:
    raw = (doc or {}).get("config")
    raw = raw if isinstance(raw, dict) else {}
    values = raw.get("values") if isinstance(raw.get("values"), dict) else {}
    secrets = raw.get("secrets") if isinstance(raw.get("secrets"), dict) else {}
    clean_values = {str(k): str(v) for k, v in values.items() if isinstance(v, (str, int, float))}
    clean_secrets = {
        str(k): dict(v)
        for k, v in secrets.items()
        if isinstance(v, dict) and (v.get("encrypted") or v.get("masked"))
    }
    return clean_values, clean_secrets


def _serialize(doc: dict[str, Any]) -> dict[str, Any]:
    provider = str(doc.get("provider") or "")
    definition = PROVIDER_MAP.get(provider, {"label": provider})
    values, secrets = _stored_config(doc)
    return {
        "id": str(doc.get("_id") or ""),
        "name": str(doc.get("name") or ""),
        "provider": provider,
        "providerLabel": definition["label"],
        "enabled": bool(doc.get("enabled", True)),
        "config": values,
        "secrets": {key: str(item.get("masked") or "") for key, item in secrets.items()},
        "createdAt": utc_iso(doc.get("created_at")),
        "updatedAt": utc_iso(doc.get("updated_at")),
        "createdBy": str(doc.get("created_by") or ""),
        "updatedBy": str(doc.get("updated_by") or ""),
    }


def _normalize_payload(
    payload: DataSourcePayload,
    existing: dict[str, Any] | None = None,
) -> tuple[str, str, dict[str, str], dict[str, dict[str, str]]]:
    definition = _provider_def(payload.provider)
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="数据源名称不能为空")

    existing_values, existing_secrets = _stored_config(existing)
    values: dict[str, str] = {}
    secrets: dict[str, dict[str, str]] = {}
    missing: list[str] = []

    for field in definition["fields"]:
        key = field["key"]
        raw_value = payload.config.get(key, "")
        value = "" if raw_value is None else str(raw_value).strip()
        if len(value) > int(field.get("maxLength") or 2000):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"配置项 {key} 超出长度限制")
        if field.get("secret"):
            if value:
                secrets[key] = {"encrypted": encrypt_secret(value), "masked": mask_secret(value)}
            elif key in existing_secrets:
                secrets[key] = existing_secrets[key]
            elif field.get("required"):
                missing.append(key)
        else:
            if value:
                values[key] = value
            elif existing_values.get(key):
                values[key] = existing_values[key]
            elif field.get("default"):
                values[key] = str(field["default"])
            if field.get("required") and not values.get(key):
                missing.append(key)

    require_any = definition.get("require_any_of") or []
    if require_any and not any(key in values or key in secrets for key in require_any):
        missing.append(" / ".join(require_any))

    if missing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"请填写必填配置项：{', '.join(missing)}")

    return payload.provider, name, values, secrets


def _resolve_test_config(
    provider: str,
    raw_config: dict[str, Any],
    existing: dict[str, Any] | None = None,
) -> dict[str, str]:
    definition = _provider_def(provider)
    existing_values, existing_secrets = _stored_config(existing)
    resolved: dict[str, str] = {}
    missing: list[str] = []

    for field in definition["fields"]:
        key = field["key"]
        raw_value = raw_config.get(key, "")
        value = "" if raw_value is None else str(raw_value).strip()
        if len(value) > int(field.get("maxLength") or 2000):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"配置项 {key} 超出长度限制")
        if value:
            resolved[key] = value
        elif field.get("secret") and key in existing_secrets:
            try:
                resolved[key] = decrypt_secret(str(existing_secrets[key].get("encrypted") or ""))
            except ValueError:
                resolved[key] = ""
        elif existing_values.get(key):
            resolved[key] = existing_values[key]
        elif field.get("default"):
            resolved[key] = str(field["default"])
        if field.get("required") and not resolved.get(key):
            missing.append(key)

    require_any = definition.get("require_any_of") or []
    if require_any and not any(resolved.get(key) for key in require_any):
        missing.append(" / ".join(require_any))

    if missing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"请填写必填配置项：{', '.join(missing)}")
    return resolved


async def _ensure_unique_name(main_id: str, name: str, exclude_id: str = "") -> None:
    query: dict[str, Any] = {
        "main_id": main_id,
        "name_normalized": name.casefold(),
    }
    if exclude_id:
        query["_id"] = {"$ne": exclude_id}
    if await get_db()[COLLECTION].find_one(query, {"_id": 1}):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="数据源名称已存在")


@router.get("")
async def list_data_sources(current_user: dict[str, Any] = Depends(get_current_admin_user)) -> list[dict[str, Any]]:
    main_id = _main_id(current_user)
    cursor = get_db()[COLLECTION].find({"main_id": main_id}).sort("created_at", -1)
    return [_serialize(doc) async for doc in cursor]


@router.get("/providers")
async def list_available_data_sources(current_user: dict[str, Any] = Depends(get_current_admin_user)) -> list[dict[str, Any]]:
    return [
        {
            "key": item["key"],
            "label": item["label"],
            "fields": item["fields"],
            **({"requireAnyOf": item["require_any_of"]} if item.get("require_any_of") else {}),
        }
        for item in PROVIDER_CATALOG
    ]


@router.get("/{data_source_id}/resources")
async def list_data_source_resources(
    data_source_id: str,
    current_user: dict[str, Any] = Depends(get_current_admin_user),
) -> dict[str, Any]:
    doc = await get_db()[COLLECTION].find_one({
        "_id": data_source_id,
        "main_id": _main_id(current_user),
    })
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="数据源不存在")
    if not bool(doc.get("enabled", True)):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="数据源未启用")
    provider = str(doc.get("provider") or "")
    _provider_def(provider)
    config = _resolve_test_config(provider, {}, doc)
    try:
        items = await asyncio.to_thread(data_source_resources.list_resources, provider, config)
    except data_source_resources.DataSourceResourceError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return {"kind": data_source_resources.resource_kind(provider), "items": items}


@router.post("/test")
async def test_data_source(
    payload: DataSourceTestPayload,
    current_user: dict[str, Any] = Depends(get_current_admin_user),
) -> dict[str, Any]:
    _provider_def(payload.provider)
    existing = None
    if payload.dataSourceId:
        existing = await get_db()[COLLECTION].find_one({
            "_id": payload.dataSourceId,
            "main_id": _main_id(current_user),
        })
        if not existing:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="数据源不存在")
    config = _resolve_test_config(payload.provider, payload.config, existing)
    ok, message = await asyncio.to_thread(
        data_source_connectivity.probe_provider,
        payload.provider,
        config,
    )
    return {"ok": bool(ok), "message": message, "provider": payload.provider}


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_data_source(
    payload: DataSourcePayload,
    current_user: dict[str, Any] = Depends(get_current_admin_user),
) -> dict[str, Any]:
    main_id = _main_id(current_user)
    provider, name, values, secrets = _normalize_payload(payload)
    await _ensure_unique_name(main_id, name)
    now = _now()
    doc_id = uuid.uuid4().hex
    doc = {
        "_id": doc_id,
        "main_id": main_id,
        "name": name,
        "name_normalized": name.casefold(),
        "provider": provider,
        "enabled": bool(payload.enabled),
        "config": {"values": values, "secrets": secrets},
        "created_at": now,
        "updated_at": now,
        "created_by": _actor(current_user),
        "updated_by": _actor(current_user),
    }
    await get_db()[COLLECTION].insert_one(doc)
    return _serialize(doc)


@router.put("/{data_source_id}")
async def update_data_source(
    data_source_id: str,
    payload: DataSourcePayload,
    current_user: dict[str, Any] = Depends(get_current_admin_user),
) -> dict[str, Any]:
    main_id = _main_id(current_user)
    collection = get_db()[COLLECTION]
    existing = await collection.find_one({"_id": data_source_id, "main_id": main_id})
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="数据源不存在")
    provider, name, values, secrets = _normalize_payload(payload, existing)
    await _ensure_unique_name(main_id, name, exclude_id=data_source_id)
    now = _now()
    update = {
        "name": name,
        "name_normalized": name.casefold(),
        "provider": provider,
        "enabled": bool(payload.enabled),
        "config": {"values": values, "secrets": secrets},
        "updated_at": now,
        "updated_by": _actor(current_user),
    }
    await collection.update_one({"_id": data_source_id, "main_id": main_id}, {"$set": update})
    updated = await collection.find_one({"_id": data_source_id, "main_id": main_id})
    return _serialize(updated or {**existing, **update})


@router.patch("/{data_source_id}/status")
async def update_data_source_status(
    data_source_id: str,
    payload: DataSourceStatusPayload,
    current_user: dict[str, Any] = Depends(get_current_admin_user),
) -> dict[str, Any]:
    main_id = _main_id(current_user)
    collection = get_db()[COLLECTION]
    result = await collection.update_one(
        {"_id": data_source_id, "main_id": main_id},
        {"$set": {"enabled": bool(payload.enabled), "updated_at": _now(), "updated_by": _actor(current_user)}},
    )
    if not result.matched_count:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="数据源不存在")
    doc = await collection.find_one({"_id": data_source_id, "main_id": main_id})
    return _serialize(doc or {})


@router.delete("/{data_source_id}")
async def delete_data_source(
    data_source_id: str,
    current_user: dict[str, Any] = Depends(get_current_admin_user),
) -> dict[str, str]:
    main_id = _main_id(current_user)
    result = await get_db()[COLLECTION].delete_one({"_id": data_source_id, "main_id": main_id})
    if not result.deleted_count:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="数据源不存在")
    return {"id": data_source_id}


async def ensure_indexes() -> None:
    db = get_db()
    await db[COLLECTION].create_index([("main_id", 1), ("name_normalized", 1)], unique=True)
    await db[COLLECTION].create_index([("main_id", 1), ("provider", 1)])
