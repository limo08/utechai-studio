"""Lightweight connectivity checks for configured data sources.

The admin control plane does not host the sync workers, so connection tests
verify the endpoint and credentials reachable from the service network using
short-lived HTTP/TCP probes. Provider-specific probes cover the common APIs;
other connectors fall back to endpoint reachability checks.
"""

from __future__ import annotations

import json
import re
import socket
import urllib.parse
from pathlib import Path
from typing import Any

import httpx

DEFAULT_TIMEOUT = 6.0

_TCP_PROVIDERS: dict[str, str] = {
    "imap": "993",
    "mysql": "3306",
    "postgresql": "5432",
    "oracle_db": "1521",
    "sql_server": "1433",
    "mariadb": "3306",
    "clickhouse": "8123",
    "dameng": "5236",
    "oceanbase": "2881",
    "redis": "6379",
}

_OBJECT_STORAGE_PROVIDERS = {
    "oracle_storage",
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
}


def _normalize_url(url: str) -> str:
    value = str(url or "").strip()
    if not value:
        raise ValueError("缺少服务地址")
    if "://" not in value:
        value = f"https://{value}"
    parsed = urllib.parse.urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("服务地址格式无效")
    return value


def _error_detail(response: httpx.Response) -> str:
    try:
        payload = response.json()
    except ValueError:
        text = (response.text or "").strip()
        return text[:160]
    if isinstance(payload, dict):
        for key in ("error_description", "error", "message", "msg", "detail"):
            value = payload.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()[:160]
    return ""


def _http_request(
    method: str,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    auth: tuple[str, str] | None = None,
    data: dict[str, Any] | None = None,
    json_body: dict[str, Any] | None = None,
    params: dict[str, Any] | None = None,
) -> tuple[httpx.Response | None, str]:
    try:
        target = _normalize_url(url)
    except ValueError as exc:
        return None, str(exc)
    try:
        with httpx.Client(timeout=DEFAULT_TIMEOUT, follow_redirects=True, trust_env=False) as client:
            response = client.request(
                method,
                target,
                headers=headers or {},
                auth=auth,
                data=data,
                json=json_body,
                params=params,
            )
            return response, ""
    except (httpx.HTTPError, ValueError) as exc:
        return None, f"无法连接服务地址：{exc}"


def _check_response(response: httpx.Response, *, success_statuses: tuple[int, ...] | None = None) -> tuple[bool, str]:
    status = response.status_code
    if success_statuses is not None:
        if status in success_statuses:
            return True, "连接成功"
    elif 200 <= status < 400:
        return True, "连接成功"
    if status in (401, 403):
        return False, f"认证失败（HTTP {status}）"
    detail = _error_detail(response)
    suffix = f"：{detail}" if detail else ""
    return False, f"服务返回错误状态（HTTP {status}）{suffix}"


def _probe_http(method: str, url: str, **kwargs: Any) -> tuple[bool, str]:
    response, error = _http_request(method, url, **kwargs)
    if response is None:
        return False, error
    return _check_response(response)


def _probe_token_endpoint(url: str, data: dict[str, Any]) -> tuple[bool, str]:
    response, error = _http_request("POST", url, data=data)
    if response is None:
        return False, error
    if response.status_code == 200:
        return True, "连接成功"
    if response.status_code in (400, 401, 403):
        detail = _error_detail(response)
        suffix = f"：{detail}" if detail else ""
        return False, f"认证失败（HTTP {response.status_code}）{suffix}"
    return _check_response(response)


def _probe_tcp(host: str, port: str | int) -> tuple[bool, str]:
    host_value = str(host or "").strip()
    if not host_value:
        return False, "缺少主机地址"
    try:
        port_value = int(str(port).strip())
    except (TypeError, ValueError):
        return False, "端口格式无效"
    if not 1 <= port_value <= 65535:
        return False, "端口范围无效"
    try:
        with socket.create_connection((host_value, port_value), timeout=DEFAULT_TIMEOUT):
            return True, f"连接成功（{host_value}:{port_value}）"
    except OSError as exc:
        return False, f"无法连接到 {host_value}:{port_value}：{exc}"


def _probe_mongodb(uri: str) -> tuple[bool, str]:
    value = str(uri or "").strip()
    if not value:
        return False, "缺少连接 URI"
    if "://" not in value:
        value = f"mongodb://{value}"
    try:
        parsed = urllib.parse.urlparse(value)
        host = parsed.hostname
        port = parsed.port or 27017
    except ValueError as exc:
        return False, f"MongoDB 连接 URI 无效：{exc}"
    if not host:
        return False, "MongoDB 连接 URI 无效"
    return _probe_tcp(host, port)


def _probe_reachable(url: str) -> tuple[bool, str]:
    response, error = _http_request("GET", url)
    if response is None:
        return False, error
    if response.status_code < 500:
        return True, f"连接成功（HTTP {response.status_code}）"
    return False, f"服务端点返回错误状态（HTTP {response.status_code}）"


def _object_storage_url(provider: str, config: dict[str, str]) -> str:
    endpoint = (config.get("endpoint") or config.get("serverUrl") or config.get("domain") or "").strip()
    if provider == "azure_blob_storage" and not endpoint:
        connection_string = config.get("connectionString") or ""
        match = re.search(r"BlobEndpoint=([^;]+)", connection_string)
        if match:
            endpoint = match.group(1).strip()
        elif config.get("accountName"):
            endpoint = f"https://{config['accountName'].strip()}.blob.core.windows.net"
    if endpoint:
        return endpoint
    region = (config.get("region") or "").strip()
    if provider == "s3":
        return f"https://s3.{region}.amazonaws.com" if region else "https://s3.amazonaws.com"
    if provider == "r2" and config.get("accountId"):
        return f"https://{config['accountId'].strip()}.r2.cloudflarestorage.com"
    if provider == "oracle_storage" and region:
        return f"https://objectstorage.{region}.oraclecloud.com"
    if provider == "tencent_cos" and region:
        return f"https://cos.{region}.myqcloud.com"
    if provider == "digitalocean_spaces" and region:
        return f"https://{region}.digitaloceanspaces.com"
    if provider == "wasabi" and region:
        return f"https://s3.{region}.wasabisys.com"
    if provider == "huawei_obs" and region:
        return f"https://obs.{region}.myhuaweicloud.com"
    if provider == "baidu_bos" and region:
        return f"https://s3.{region}.bcebos.com"
    if provider == "oss" and region:
        return f"https://oss-{region}.aliyuncs.com"
    return ""


def _probe_google_credentials(config: dict[str, str], probe_url: str) -> tuple[bool, str]:
    raw = (config.get("credentialsJson") or "").strip()
    try:
        credentials = json.loads(raw)
    except ValueError:
        return False, "凭据 JSON 格式无效"
    if not isinstance(credentials, dict) or not credentials.get("type"):
        return False, "凭据 JSON 缺少 type 字段"
    if credentials.get("type") == "service_account" and not (credentials.get("client_email") and credentials.get("private_key")):
        return False, "服务账号凭据缺少 client_email 或 private_key"
    return _probe_reachable(probe_url)


def _probe_rest_api(config: dict[str, str]) -> tuple[bool, str]:
    headers: dict[str, str] = {}
    raw_headers = (config.get("headers") or "").strip()
    if raw_headers:
        try:
            parsed_headers = json.loads(raw_headers)
        except ValueError:
            return False, "请求头必须是有效的 JSON 对象"
        if not isinstance(parsed_headers, dict):
            return False, "请求头必须是有效的 JSON 对象"
        headers.update({str(key): str(value) for key, value in parsed_headers.items()})
    params: dict[str, Any] | None = None
    raw_params = (config.get("params") or "").strip()
    if raw_params:
        try:
            parsed_params = json.loads(raw_params)
        except ValueError:
            return False, "查询参数必须是有效的 JSON 对象"
        if not isinstance(parsed_params, dict):
            return False, "查询参数必须是有效的 JSON 对象"
        params = parsed_params
    token = (config.get("authToken") or "").strip()
    if token:
        header_name = (config.get("authHeader") or "Authorization").strip() or "Authorization"
        headers[header_name] = f"Bearer {token}" if header_name.lower() == "authorization" else token
    return _probe_http("GET", config.get("baseUrl", ""), headers=headers, params=params)


def probe_provider(provider: str, config: dict[str, str]) -> tuple[bool, str]:
    """Return (ok, message) for a provider configuration with decrypted secrets."""
    if provider == "sqlite":
        path = Path((config.get("filePath") or "").strip()).expanduser()
        if not path.exists():
            return False, f"数据库文件不存在：{path}"
        if not path.is_file():
            return False, "数据库路径不是文件"
        try:
            with path.open("rb") as handle:
                handle.read(16)
        except OSError as exc:
            return False, f"无法读取数据库文件：{exc}"
        return True, "连接成功"

    if provider in _TCP_PROVIDERS:
        return _probe_tcp(config.get("host", ""), config.get("port") or _TCP_PROVIDERS[provider])

    if provider == "mongodb":
        return _probe_mongodb(config.get("uri", ""))

    if provider == "confluence":
        base = (config.get("baseUrl") or "").rstrip("/")
        return _probe_http(
            "GET",
            f"{base}/rest/api/space?limit=1",
            auth=(config.get("username", ""), config.get("apiToken", "")),
        )
    if provider == "jira":
        base = (config.get("baseUrl") or "").rstrip("/")
        return _probe_http(
            "GET",
            f"{base}/rest/api/2/myself",
            auth=(config.get("email", ""), config.get("apiToken", "")),
        )
    if provider == "notion":
        return _probe_http(
            "GET",
            "https://api.notion.com/v1/users/me",
            headers={
                "Authorization": f"Bearer {config.get('integrationToken', '')}",
                "Notion-Version": "2022-06-28",
            },
        )
    if provider in {"google_drive", "gmail"}:
        return _probe_token_endpoint(
            "https://oauth2.googleapis.com/token",
            {
                "client_id": config.get("clientId", ""),
                "client_secret": config.get("clientSecret", ""),
                "refresh_token": config.get("refreshToken", ""),
                "grant_type": "refresh_token",
            },
        )
    if provider == "google_cloud_storage":
        return _probe_google_credentials(config, "https://storage.googleapis.com/")
    if provider == "bigquery":
        return _probe_google_credentials(config, "https://bigquery.googleapis.com/")
    if provider == "box":
        return _probe_http(
            "GET",
            "https://api.box.com/2.0/users/me",
            headers={"Authorization": f"Bearer {config.get('accessToken', '')}"},
        )
    if provider == "dropbox":
        return _probe_http(
            "POST",
            "https://api.dropboxapi.com/2/users/get_current_account",
            headers={"Authorization": f"Bearer {config.get('accessToken', '')}"},
        )
    if provider == "bitbucket":
        return _probe_http(
            "GET",
            "https://api.bitbucket.org/2.0/user",
            auth=(config.get("username", ""), config.get("appPassword", "")),
        )
    if provider == "gitlab":
        base = (config.get("baseUrl") or "").rstrip("/")
        return _probe_http(
            "GET",
            f"{base}/api/v4/user",
            headers={"PRIVATE-TOKEN": config.get("accessToken", "")},
        )
    if provider == "github":
        base = (config.get("baseUrl") or "https://api.github.com").rstrip("/")
        return _probe_http(
            "GET",
            f"{base}/user",
            headers={
                "Authorization": f"Bearer {config.get('accessToken', '')}",
                "Accept": "application/vnd.github+json",
            },
        )
    if provider == "moodle":
        base = (config.get("baseUrl") or "").rstrip("/")
        response, error = _http_request(
            "GET",
            f"{base}/webservice/rest/server.php",
            params={
                "wstoken": config.get("token", ""),
                "wsfunction": "core_webservice_get_site_info",
                "moodlewsrestformat": "json",
            },
        )
        if response is None:
            return False, error
        if response.status_code in (401, 403):
            return False, f"认证失败（HTTP {response.status_code}）"
        if response.status_code >= 400:
            return _check_response(response)
        try:
            payload = response.json()
        except ValueError:
            return False, "服务返回的内容不是有效 JSON"
        if isinstance(payload, dict) and (payload.get("exception") or payload.get("error")):
            return False, str(payload.get("message") or payload.get("error") or payload.get("exception"))[:160]
        return True, "连接成功"
    if provider == "discord":
        return _probe_http(
            "GET",
            "https://discord.com/api/v10/users/@me",
            headers={"Authorization": f"Bot {config.get('botToken', '')}"},
        )
    if provider == "zendesk":
        subdomain = (config.get("subdomain") or "").strip()
        return _probe_http(
            "GET",
            f"https://{subdomain}.zendesk.com/api/v2/users/me.json",
            auth=(f"{config.get('email', '')}/token", config.get("apiToken", "")),
        )
    if provider == "webdav":
        auth = None
        if config.get("username") or config.get("password"):
            auth = (config.get("username", ""), config.get("password", ""))
        return _probe_http("GET", config.get("baseUrl", ""), auth=auth)
    if provider == "airtable":
        return _probe_http(
            "GET",
            "https://api.airtable.com/v0/meta/bases",
            headers={"Authorization": f"Bearer {config.get('apiKey', '')}"},
        )
    if provider == "asana":
        return _probe_http(
            "GET",
            "https://app.asana.com/api/1.0/users/me",
            headers={"Authorization": f"Bearer {config.get('accessToken', '')}"},
        )
    if provider == "lark":
        response, error = _http_request(
            "POST",
            "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal",
            json_body={"app_id": config.get("appId", ""), "app_secret": config.get("appSecret", "")},
        )
        if response is None:
            return False, error
        if response.status_code >= 400:
            return _check_response(response)
        try:
            payload = response.json()
        except ValueError:
            return False, "服务返回的内容不是有效 JSON"
        if isinstance(payload, dict) and payload.get("code") not in (0, None):
            return False, str(payload.get("msg") or "认证失败")[:160]
        return True, "连接成功"
    if provider == "dingtalk_ai_table":
        return _probe_http(
            "POST",
            "https://api.dingtalk.com/v1.0/oauth2/accessToken",
            json_body={"appKey": config.get("appKey", ""), "appSecret": config.get("appSecret", "")},
        )
    if provider == "seafile":
        base = (config.get("serverUrl") or "").rstrip("/")
        return _probe_http(
            "POST",
            f"{base}/api2/auth-token/",
            data={"username": config.get("username", ""), "password": config.get("password", "")},
        )
    if provider == "rest_api":
        return _probe_rest_api(config)
    if provider == "rss":
        return _probe_http("GET", config.get("feedUrl", ""))
    if provider == "salesforce":
        base = (config.get("instanceUrl") or "").rstrip("/")
        return _probe_token_endpoint(
            f"{base}/services/oauth2/token",
            {
                "grant_type": "refresh_token",
                "client_id": config.get("clientId", ""),
                "client_secret": config.get("clientSecret", ""),
                "refresh_token": config.get("refreshToken", ""),
            },
        )
    if provider in {"onedrive", "outlook"}:
        return _probe_token_endpoint(
            "https://login.microsoftonline.com/common/oauth2/v2.0/token",
            {
                "grant_type": "refresh_token",
                "client_id": config.get("clientId", ""),
                "client_secret": config.get("clientSecret", ""),
                "refresh_token": config.get("refreshToken", ""),
                "scope": "https://graph.microsoft.com/.default",
            },
        )
    if provider in {"microsoft_teams", "sharepoint"}:
        tenant = (config.get("tenantId") or "common").strip() or "common"
        return _probe_token_endpoint(
            f"https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token",
            {
                "grant_type": "client_credentials",
                "client_id": config.get("clientId", ""),
                "client_secret": config.get("clientSecret", ""),
                "scope": "https://graph.microsoft.com/.default",
            },
        )
    if provider == "slack":
        response, error = _http_request(
            "POST",
            "https://slack.com/api/auth.test",
            headers={"Authorization": f"Bearer {config.get('botToken', '')}"},
        )
        if response is None:
            return False, error
        if response.status_code != 200:
            return _check_response(response)
        try:
            payload = response.json()
        except ValueError:
            return False, "服务返回的内容不是有效 JSON"
        if isinstance(payload, dict) and payload.get("ok"):
            return True, "连接成功"
        return False, f"认证失败：{payload.get('error') if isinstance(payload, dict) else '未知错误'}"
    if provider == "elasticsearch":
        headers: dict[str, str] = {}
        auth = None
        if config.get("apiKey"):
            headers["Authorization"] = f"ApiKey {config['apiKey']}"
        elif config.get("username") or config.get("password"):
            auth = (config.get("username", ""), config.get("password", ""))
        return _probe_http("GET", config.get("baseUrl", ""), headers=headers, auth=auth)
    if provider == "snowflake":
        account = (config.get("account") or "").strip()
        if account.startswith(("http://", "https://")):
            url = account
        elif account.endswith("snowflakecomputing.com"):
            url = f"https://{account}"
        else:
            url = f"https://{account}.snowflakecomputing.com"
        return _probe_reachable(url)
    if provider == "azure_blob_storage":
        target = _object_storage_url(provider, config)
        return _probe_reachable(target) if target else (False, "缺少存储账户名称或连接字符串")
    if provider in _OBJECT_STORAGE_PROVIDERS:
        target = _object_storage_url(provider, config)
        if not target:
            return False, "缺少服务地址"
        return _probe_reachable(target)

    # Fallback for any future connector: prefer an explicit URL then host/port.
    for key in ("baseUrl", "serverUrl", "endpoint", "feedUrl"):
        if config.get(key):
            return _probe_http("GET", config[key])
    if config.get("host"):
        return _probe_tcp(config.get("host", ""), config.get("port") or "443")
    return False, "暂不支持测试该数据源类型"
