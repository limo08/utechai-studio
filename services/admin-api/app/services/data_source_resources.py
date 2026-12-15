"""Discovery of data tables and buckets for configured data sources."""

from __future__ import annotations

import importlib
import sqlite3
import urllib.parse
from typing import Any

import httpx

DEFAULT_TIMEOUT = 6.0

TABLE_PROVIDERS = {
    "mysql",
    "mariadb",
    "postgresql",
    "sqlite",
    "oracle_db",
    "sql_server",
    "mongodb",
    "clickhouse",
    "snowflake",
    "dameng",
    "oceanbase",
    "bigquery",
    "redis",
    "elasticsearch",
    "airtable",
    "dingtalk_ai_table",
}

BUCKET_PROVIDERS = {
    "s3",
    "r2",
    "oss",
    "tencent_cos",
    "huawei_obs",
    "baidu_bos",
    "qiniu_kodo",
    "volcengine_tos",
    "jdcloud_oss",
    "ks3",
    "ucloud_us3",
    "minio",
    "ibm_cos",
    "backblaze_b2",
    "digitalocean_spaces",
    "wasabi",
    "azure_blob_storage",
    "google_cloud_storage",
    "oracle_storage",
}


class DataSourceResourceError(Exception):
    """Raised when a data source resource list cannot be loaded."""


def resource_kind(provider: str) -> str:
    if provider in TABLE_PROVIDERS:
        return "table"
    if provider in BUCKET_PROVIDERS:
        return "bucket"
    return ""


def _item(name: str, description: str = "") -> dict[str, str]:
    return {"id": name, "name": name, "description": description}


def _text(config: dict[str, Any], key: str, default: str = "") -> str:
    value = config.get(key, default)
    if value is None:
        return default
    return str(value).strip()


def _import_optional(module_name: str):
    try:
        return importlib.import_module(module_name)
    except ImportError:
        return None


def _query_rows(connection: Any, sql: str, params: tuple[Any, ...] = ()) -> list[str]:
    cursor = connection.cursor()
    try:
        cursor.execute(sql, params)
        rows = cursor.fetchall()
    finally:
        cursor.close()
    names: list[str] = []
    for row in rows:
        if not row:
            continue
        value = row[0]
        name = str(value).strip()
        if name and name not in names:
            names.append(name)
    return names


def _list_sqlite(config: dict[str, Any]) -> list[dict[str, str]]:
    path = _text(config, "filePath")
    if not path:
        raise DataSourceResourceError("缺少数据库文件路径")
    try:
        connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=DEFAULT_TIMEOUT)
    except sqlite3.Error as exc:
        raise DataSourceResourceError(f"无法打开数据库文件：{exc}") from exc
    try:
        names = _query_rows(
            connection,
            "SELECT name FROM sqlite_master WHERE type IN ('table', 'view') AND name NOT LIKE 'sqlite_%' ORDER BY name",
        )
    except sqlite3.Error as exc:
        raise DataSourceResourceError(f"无法读取数据表：{exc}") from exc
    finally:
        connection.close()
    return [_item(name) for name in names]


def _list_mysql(provider: str, config: dict[str, Any]) -> list[dict[str, str]]:
    driver = _import_optional("pymysql")
    if driver is None:
        raise DataSourceResourceError(f"{provider} 数据源缺少可用的数据库驱动，无法读取数据表")
    try:
        connection = driver.connect(
            host=_text(config, "host"),
            port=int(_text(config, "port", "3306") or 3306),
            user=_text(config, "username"),
            password=_text(config, "password"),
            database=_text(config, "database") or None,
            connect_timeout=int(DEFAULT_TIMEOUT),
            read_timeout=int(DEFAULT_TIMEOUT),
            charset="utf8mb4",
        )
    except Exception as exc:  # pragma: no cover - driver specific exception hierarchy
        raise DataSourceResourceError(f"连接数据库失败：{exc}") from exc
    try:
        names = _query_rows(connection, "SHOW TABLES")
    except Exception as exc:  # pragma: no cover - driver specific
        raise DataSourceResourceError(f"无法读取数据表：{exc}") from exc
    finally:
        try:
            connection.close()
        except Exception:  # pragma: no cover - best effort close
            pass
    return [_item(name) for name in names]


def _list_postgresql(config: dict[str, Any]) -> list[dict[str, str]]:
    driver = _import_optional("psycopg") or _import_optional("psycopg2")
    if driver is None:
        raise DataSourceResourceError("PostgreSQL 数据源缺少可用的数据库驱动，无法读取数据表")
    try:
        connection = driver.connect(
            host=_text(config, "host"),
            port=int(_text(config, "port", "5432") or 5432),
            user=_text(config, "username"),
            password=_text(config, "password"),
            dbname=_text(config, "database") or None,
            connect_timeout=int(DEFAULT_TIMEOUT),
        )
    except Exception as exc:  # pragma: no cover - driver specific
        raise DataSourceResourceError(f"连接数据库失败：{exc}") from exc
    try:
        names = _query_rows(
            connection,
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema NOT IN ('pg_catalog', 'information_schema') ORDER BY table_name",
        )
    except Exception as exc:  # pragma: no cover - driver specific
        raise DataSourceResourceError(f"无法读取数据表：{exc}") from exc
    finally:
        try:
            connection.close()
        except Exception:  # pragma: no cover - best effort close
            pass
    return [_item(name) for name in names]


_MONGODB_SYSTEM_DATABASES = {"admin", "config", "local"}


def _mongo_collections(client: Any, database_name: str) -> list[str]:
    return sorted(
        name
        for name in client[database_name].list_collection_names()
        if not str(name).startswith("system.")
    )


def _list_mongodb(config: dict[str, Any]) -> list[dict[str, str]]:
    driver = _import_optional("pymongo")
    if driver is None:
        raise DataSourceResourceError("MongoDB 数据源缺少可用的数据库驱动，无法读取集合列表")
    uri = _text(config, "uri")
    if not uri:
        raise DataSourceResourceError("缺少 MongoDB 连接 URI")
    parsed = urllib.parse.urlparse(uri if "://" in uri else f"mongodb://{uri}")
    database_name = _text(config, "database") or parsed.path.lstrip("/")
    try:
        client = driver.MongoClient(uri, serverSelectionTimeoutMS=int(DEFAULT_TIMEOUT * 1000))
        try:
            if database_name:
                names = _mongo_collections(client, database_name)
                return [_item(name, database_name) for name in names]

            items: list[dict[str, str]] = []
            try:
                database_names = client.list_database_names()
            except Exception:
                database_names = []
            for name in sorted(database_names):
                if name in _MONGODB_SYSTEM_DATABASES or name.startswith("system."):
                    continue
                try:
                    collections = _mongo_collections(client, name)
                except Exception:
                    continue
                for collection in collections:
                    items.append({
                        "id": f"{name}.{collection}",
                        "name": collection,
                        "description": name,
                    })
            if not items:
                configured_collection = _text(config, "collection")
                if configured_collection:
                    items.append(_item(configured_collection))
            return items
        finally:
            client.close()
    except Exception as exc:  # pragma: no cover - driver specific
        raise DataSourceResourceError(f"无法读取集合列表：{exc}") from exc


def _list_clickhouse(config: dict[str, Any]) -> list[dict[str, str]]:
    host = _text(config, "host")
    if not host:
        raise DataSourceResourceError("缺少 ClickHouse 主机地址")
    port = _text(config, "port", "8123") or "8123"
    scheme = "https" if _text(config, "secure").lower() in {"1", "true", "yes"} else "http"
    database = _text(config, "database") or "default"
    escaped = database.replace("\\", "\\\\").replace("'", "\\'")
    sql = f"SELECT name FROM system.tables WHERE database = '{escaped}' ORDER BY name FORMAT TabSeparated"
    try:
        with httpx.Client(timeout=DEFAULT_TIMEOUT, trust_env=False) as client:
            response = client.post(
                f"{scheme}://{host}:{port}/",
                params={"query": sql},
                auth=(_text(config, "username"), _text(config, "password")),
            )
    except httpx.HTTPError as exc:
        raise DataSourceResourceError(f"无法连接 ClickHouse：{exc}") from exc
    if response.status_code >= 400:
        raise DataSourceResourceError(f"ClickHouse 返回错误状态（HTTP {response.status_code}）")
    names = [line.strip() for line in response.text.splitlines() if line.strip()]
    return [_item(name) for name in names]


def _list_elasticsearch(config: dict[str, Any]) -> list[dict[str, str]]:
    base_url = _text(config, "baseUrl").rstrip("/")
    if not base_url:
        raise DataSourceResourceError("缺少 Elasticsearch 服务地址")
    headers: dict[str, str] = {}
    auth: tuple[str, str] | None = None
    api_key = _text(config, "apiKey")
    if api_key:
        headers["Authorization"] = f"ApiKey {api_key}"
    elif _text(config, "username") or _text(config, "password"):
        auth = (_text(config, "username"), _text(config, "password"))
    try:
        with httpx.Client(timeout=DEFAULT_TIMEOUT, trust_env=False) as client:
            response = client.get(f"{base_url}/_cat/indices", params={"format": "json", "h": "index"}, headers=headers, auth=auth)
    except httpx.HTTPError as exc:
        raise DataSourceResourceError(f"无法连接 Elasticsearch：{exc}") from exc
    if response.status_code >= 400:
        raise DataSourceResourceError(f"Elasticsearch 返回错误状态（HTTP {response.status_code}）")
    try:
        payload = response.json()
    except ValueError as exc:
        raise DataSourceResourceError("Elasticsearch 返回的内容不是有效 JSON") from exc
    names: list[str] = []
    if isinstance(payload, list):
        for entry in payload:
            if isinstance(entry, dict) and entry.get("index"):
                name = str(entry["index"])
                if name not in names:
                    names.append(name)
    return [_item(name) for name in sorted(names)]


def _list_airtable(config: dict[str, Any]) -> list[dict[str, str]]:
    api_key = _text(config, "apiKey")
    base_id = _text(config, "baseId")
    if not api_key or not base_id:
        table_name = _text(config, "tableName")
        return [_item(table_name)] if table_name else []
    quoted = urllib.parse.quote(base_id, safe="")
    try:
        with httpx.Client(timeout=DEFAULT_TIMEOUT, trust_env=False) as client:
            response = client.get(
                f"https://api.airtable.com/v0/meta/bases/{quoted}/tables",
                headers={"Authorization": f"Bearer {api_key}"},
            )
    except httpx.HTTPError as exc:
        raise DataSourceResourceError(f"无法连接 Airtable：{exc}") from exc
    if response.status_code >= 400:
        raise DataSourceResourceError(f"Airtable 返回错误状态（HTTP {response.status_code}）")
    try:
        payload = response.json()
    except ValueError as exc:
        raise DataSourceResourceError("Airtable 返回的内容不是有效 JSON") from exc
    names: list[str] = []
    tables = payload.get("tables") if isinstance(payload, dict) else None
    if isinstance(tables, list):
        for table in tables:
            if isinstance(table, dict) and table.get("name"):
                names.append(str(table["name"]))
    return [_item(name) for name in names]


def _list_optional_sql(provider: str, config: dict[str, Any]) -> list[dict[str, str]]:
    if provider == "sqlite":
        return _list_sqlite(config)
    if provider in {"mysql", "mariadb", "oceanbase"}:
        return _list_mysql(provider, config)
    if provider == "postgresql":
        return _list_postgresql(config)
    if provider == "mongodb":
        return _list_mongodb(config)
    if provider == "clickhouse":
        return _list_clickhouse(config)
    if provider == "elasticsearch":
        return _list_elasticsearch(config)
    if provider == "airtable":
        return _list_airtable(config)
    if provider == "dingtalk_ai_table":
        table_id = _text(config, "tableId")
        return [_item(table_id)] if table_id else []
    if provider == "redis":
        pattern = _text(config, "keyPattern")
        return [_item(pattern)] if pattern else []
    # Remaining SQL warehouses require optional client libraries; report a clear
    # error instead of presenting a misleading table list.
    raise DataSourceResourceError(f"当前环境不支持读取 {provider} 的数据表")


def _list_buckets(provider: str, config: dict[str, Any]) -> list[dict[str, str]]:
    names: list[str] = []
    for key in ("bucket", "container"):
        value = _text(config, key)
        if value and value not in names:
            names.append(value)
    endpoint = _text(config, "endpoint") or _text(config, "region")
    description = endpoint or provider
    return [_item(name, description) for name in names]


def list_resources(provider: str, config: dict[str, str]) -> list[dict[str, str]]:
    """Return the tables or buckets exposed by a configured data source."""
    kind = resource_kind(provider)
    if kind == "bucket":
        return _list_buckets(provider, config)
    if kind == "table":
        return _list_optional_sql(provider, config)
    return []
