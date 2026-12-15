from __future__ import annotations

from fastapi import HTTPException

from app.api.routes import data_sources as module


def test_available_data_sources_cover_all_providers() -> None:
    assert len(module.PROVIDER_CATALOG) == 61
    keys = [item["key"] for item in module.PROVIDER_CATALOG]
    assert keys[:20] == [
        "confluence",
        "notion",
        "google_drive",
        "gmail",
        "google_cloud_storage",
        "oracle_storage",
        "s3",
        "r2",
        "jira",
        "box",
        "dropbox",
        "bitbucket",
        "gitlab",
        "github",
        "moodle",
        "discord",
        "zendesk",
        "webdav",
        "airtable",
        "asana",
    ]
    for key in ("imap", "lark", "dingtalk_ai_table", "seafile", "mysql", "postgresql", "bigquery", "rest_api", "rss", "onedrive", "outlook", "salesforce", "azure_blob_storage", "microsoft_teams", "slack", "sharepoint"):
        assert key in keys
    for key in ("oracle_db", "sql_server", "mongodb", "redis", "mariadb", "clickhouse", "snowflake", "elasticsearch", "dameng", "oceanbase", "sqlite", "oss", "tencent_cos", "huawei_obs", "baidu_bos", "qiniu_kodo", "volcengine_tos", "jdcloud_oss", "ks3", "ucloud_us3", "minio", "ibm_cos", "backblaze_b2", "digitalocean_spaces", "wasabi"):
        assert key in keys


def test_secret_fields_are_encrypted_and_preserved_on_update() -> None:
    payload = module.DataSourcePayload(
        name="  Corp S3  ",
        provider="s3",
        config={
            "bucket": "docs",
            "region": "us-east-1",
            "accessKeyId": "AKIA",
            "secretAccessKey": "super-secret",
        },
    )
    provider, name, values, secrets = module._normalize_payload(payload)
    assert (provider, name) == ("s3", "Corp S3")
    assert values == {"bucket": "docs", "region": "us-east-1", "accessKeyId": "AKIA"}
    assert secrets["secretAccessKey"]["encrypted"] != "super-secret"
    assert secrets["secretAccessKey"]["masked"]

    existing = {"config": {"values": values, "secrets": secrets}}
    updated = module.DataSourcePayload(
        name="Corp S3",
        provider="s3",
        config={
            "bucket": "docs-2",
            "region": "us-east-1",
            "accessKeyId": "AKIA",
            "secretAccessKey": "",
        },
    )
    _, _, values_after, secrets_after = module._normalize_payload(updated, existing)
    assert values_after["bucket"] == "docs-2"
    assert secrets_after == secrets


def test_required_fields_and_defaults_are_applied() -> None:
    payload = module.DataSourcePayload(
        name="GitLab",
        provider="gitlab",
        config={"accessToken": "token"},
    )
    _, _, values, _ = module._normalize_payload(payload)
    assert values["baseUrl"] == "https://gitlab.com"

    try:
        module._normalize_payload(module.DataSourcePayload(name="Broken", provider="s3", config={}))
    except HTTPException as exc:
        assert exc.status_code == 400
        assert "bucket" in exc.detail
    else:
        raise AssertionError("expected required fields to be validated")

    try:
        module._normalize_payload(module.DataSourcePayload(name="Broken", provider="unknown", config={}))
    except HTTPException as exc:
        assert exc.status_code == 400
    else:
        raise AssertionError("expected unknown providers to be rejected")


def test_azure_blob_storage_requires_one_auth_credential() -> None:
    base = {"accountName": "acct", "container": "docs"}
    try:
        module._normalize_payload(module.DataSourcePayload(name="Azure", provider="azure_blob_storage", config=base))
    except HTTPException as exc:
        assert exc.status_code == 400
        assert "connectionString" in exc.detail
    else:
        raise AssertionError("expected one auth credential to be required")

    _, _, values, secrets = module._normalize_payload(module.DataSourcePayload(
        name="Azure",
        provider="azure_blob_storage",
        config={**base, "accountKey": "azure-secret"},
    ))
    assert values["container"] == "docs"
    assert "accountKey" in secrets


def test_resolve_test_config_reuses_saved_secret() -> None:
    secret = "s3-secret-value"
    encrypted = module.encrypt_secret(secret)
    existing = {
        "config": {
            "values": {"bucket": "docs", "region": "us-east-1", "accessKeyId": "AKIA"},
            "secrets": {"secretAccessKey": {"encrypted": encrypted, "masked": module.mask_secret(secret)}},
        }
    }
    resolved = module._resolve_test_config(
        "s3",
        {"bucket": "docs", "region": "us-east-1", "accessKeyId": "AKIA", "secretAccessKey": ""},
        existing,
    )
    assert resolved["secretAccessKey"] == secret


def test_connection_probe_and_endpoint(monkeypatch) -> None:
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.services import data_source_connectivity

    calls = []

    def fake_probe(provider, config):
        calls.append((provider, config))
        return True, "连接成功"

    monkeypatch.setattr(data_source_connectivity, "probe_provider", fake_probe)
    app = FastAPI()
    app.include_router(module.router, prefix="/settings/data-sources")
    app.dependency_overrides[module.get_current_admin_user] = lambda: {"main_id": "tenant-a", "username": "admin"}
    client = TestClient(app)

    response = client.post(
        "/settings/data-sources/test",
        json={
            "provider": "mysql",
            "config": {
                "host": "db.internal",
                "port": "3306",
                "database": "docs",
                "username": "reader",
                "password": "secret",
            },
        },
    )
    assert response.status_code == 200
    assert response.json() == {"ok": True, "message": "连接成功", "provider": "mysql"}
    assert calls and calls[0][0] == "mysql"
    assert calls[0][1]["host"] == "db.internal"

    missing = client.post("/settings/data-sources/test", json={"provider": "mysql", "config": {"host": "db.internal"}})
    assert missing.status_code == 400


def test_sqlite_probe_checks_file(tmp_path) -> None:
    from app.services import data_source_connectivity

    db_file = tmp_path / "knowledge.sqlite3"
    db_file.write_bytes(b"SQLite format 3\x00")
    ok, _ = data_source_connectivity.probe_provider("sqlite", {"filePath": str(db_file)})
    assert ok is True
    ok, message = data_source_connectivity.probe_provider("sqlite", {"filePath": str(tmp_path / "missing.db")})
    assert ok is False
    assert "不存在" in message


def _sqlite_file(tmp_path):
    import sqlite3

    db_file = tmp_path / "store.sqlite3"
    connection = sqlite3.connect(db_file)
    connection.execute("CREATE TABLE customers (id INTEGER PRIMARY KEY, name TEXT)")
    connection.execute("CREATE VIEW active_customers AS SELECT * FROM customers")
    connection.commit()
    connection.close()
    return db_file


def test_resource_kind_classification_and_bucket_listing() -> None:
    from app.services import data_source_resources

    assert data_source_resources.resource_kind("mysql") == "table"
    assert data_source_resources.resource_kind("sqlite") == "table"
    assert data_source_resources.resource_kind("s3") == "bucket"
    assert data_source_resources.resource_kind("google_cloud_storage") == "bucket"
    assert data_source_resources.resource_kind("github") == ""

    buckets = data_source_resources.list_resources("s3", {"bucket": "docs", "region": "us-east-1"})
    assert buckets == [{"id": "docs", "name": "docs", "description": "us-east-1"}]

    azure = data_source_resources.list_resources("azure_blob_storage", {"container": "reports"})
    assert azure == [{"id": "reports", "name": "reports", "description": "azure_blob_storage"}]


def test_sqlite_resource_listing_returns_tables_and_views(tmp_path) -> None:
    from app.services import data_source_resources

    db_file = _sqlite_file(tmp_path)
    items = data_source_resources.list_resources("sqlite", {"filePath": str(db_file)})
    assert [item["name"] for item in items] == ["active_customers", "customers"]


def test_data_source_resources_endpoint_lists_enabled_source(monkeypatch, tmp_path) -> None:
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    db_file = _sqlite_file(tmp_path)
    document = {
        "_id": "source-1",
        "main_id": "tenant-a",
        "name": "Local DB",
        "provider": "sqlite",
        "enabled": True,
        "config": {"values": {"filePath": str(db_file)}, "secrets": {}},
    }

    class FakeCollection:
        def __init__(self, doc):
            self.doc = doc

        async def find_one(self, query, projection=None):
            if self.doc is None:
                return None
            if query.get("_id") != self.doc["_id"] or query.get("main_id") != self.doc["main_id"]:
                return None
            return self.doc

    class FakeDatabase:
        def __init__(self, doc):
            self.collection = FakeCollection(doc)

        def __getitem__(self, name):
            return self.collection

    state = {"doc": document}
    monkeypatch.setattr(module, "get_db", lambda: FakeDatabase(state["doc"]))
    app = FastAPI()
    app.include_router(module.router, prefix="/settings/data-sources")
    app.dependency_overrides[module.get_current_admin_user] = lambda: {"main_id": "tenant-a", "username": "admin"}
    client = TestClient(app)

    response = client.get("/settings/data-sources/source-1/resources")
    assert response.status_code == 200
    payload = response.json()
    assert payload["kind"] == "table"
    assert [item["name"] for item in payload["items"]] == ["active_customers", "customers"]

    state["doc"] = {**document, "enabled": False}
    disabled = client.get("/settings/data-sources/source-1/resources")
    assert disabled.status_code == 400

    state["doc"] = None
    missing = client.get("/settings/data-sources/source-1/resources")
    assert missing.status_code == 404


def test_mongodb_listing_without_database_enumerates_user_collections(monkeypatch) -> None:
    from app.services import data_source_resources

    collections_by_database = {
        "admin": ["system.users"],
        "app": ["orders", "users", "system.profile"],
        "empty": [],
    }

    class FakeCollection:
        def __init__(self, names):
            self.names = names

        def list_collection_names(self):
            return list(self.names)

    class FakeClient:
        def __init__(self, uri, **kwargs):
            self.uri = uri

        def list_database_names(self):
            return ["admin", "local", "app", "empty"]

        def __getitem__(self, name):
            return FakeCollection(collections_by_database.get(name, []))

        def close(self):
            pass

    class FakeDriver:
        MongoClient = FakeClient

    monkeypatch.setattr(
        data_source_resources,
        "_import_optional",
        lambda name: FakeDriver if name == "pymongo" else None,
    )

    items = data_source_resources.list_resources("mongodb", {"uri": "mongodb://db:27017"})
    assert items == [
        {"id": "app.orders", "name": "orders", "description": "app"},
        {"id": "app.users", "name": "users", "description": "app"},
    ]

    explicit = data_source_resources.list_resources("mongodb", {"uri": "mongodb://db:27017", "database": "app"})
    assert [item["id"] for item in explicit] == ["orders", "users"]
    assert [item["description"] for item in explicit] == ["app", "app"]
