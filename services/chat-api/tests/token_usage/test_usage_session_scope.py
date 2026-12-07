"""Usage list must include DSH turns, whose logs carry the kernel session id.

DSH calls the model gateway with ``request.sessionId`` (the kernel session),
while the legacy path logged ``chat_sessions._id``. The visible-session
resolution therefore has to map conversation ids through their kernel
bindings, otherwise every DSH-only account sees an empty usage list.
"""

from __future__ import annotations

from datetime import datetime

from bson import ObjectId

from app.services.token_usage_service import TokenUsageService

TENANT = "tenant-usage"
USER = "user-usage"


def _seed_session(harness, *, session_id: ObjectId, user_id: str = USER) -> None:
    async def seed():
        await harness.db.chat_sessions.insert_one({
            "_id": session_id,
            "user_id": user_id,
            "main_id": TENANT,
            "title": "chat",
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
        })

    harness.run(seed())


def _seed_binding(harness, *, conversation_id: str, kernel_session_id: str, current: bool) -> None:
    async def seed():
        await harness.db.agent_kernel_bindings.insert_one({
            "tenant_id": TENANT,
            "user_id": USER,
            "conversation_id": conversation_id,
            "kernel_session_id": kernel_session_id,
            "current": current,
        })

    harness.run(seed())


def _seed_usage(harness, *, session_id: str, request_id: str, user_id: str = USER, main_id: str = TENANT) -> None:
    async def seed():
        await harness.db.token_usage_logs.insert_one({
            "request_id": request_id,
            "user_request_id": "",
            "main_id": main_id,
            "user_id": user_id,
            "session_id": session_id,
            "stage": "dsh_agent_turn",
            "status": "completed",
            "model_name": "deepseek-flash",
            "prompt": "hello",
            "total_tokens": 10,
            "prompt_tokens": 6,
            "completion_tokens": 4,
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
        })

    harness.run(seed())


def test_list_logs_maps_kernel_bindings_to_usage_sessions(real_mongo_db, monkeypatch):
    harness = real_mongo_db
    conversation_id = ObjectId()
    other_conversation_id = ObjectId()
    _seed_session(harness, session_id=conversation_id)
    _seed_session(harness, session_id=other_conversation_id)
    # A rotated binding: old usage rows must stay visible after a replacement.
    _seed_binding(harness, conversation_id=str(conversation_id), kernel_session_id="dsh-current", current=True)
    _seed_binding(harness, conversation_id=str(conversation_id), kernel_session_id="dsh-replaced", current=False)
    _seed_usage(harness, session_id="dsh-current", request_id="llm-current")
    _seed_usage(harness, session_id="dsh-replaced", request_id="llm-replaced")
    _seed_usage(harness, session_id=str(conversation_id), request_id="llm-legacy")
    # Another conversation's kernel session must not leak into the page.
    _seed_usage(harness, session_id="dsh-other", request_id="llm-other")

    monkeypatch.setattr(
        "app.services.token_usage_service.get_db", lambda: harness.db,
    )

    data = harness.run(TokenUsageService().list_logs(user_id=USER, main_id=TENANT, limit=10))

    assert data["total"] == 3
    assert {item["request_id"] for item in data["items"]} == {
        "llm-current", "llm-replaced", "llm-legacy",
    }
    assert data["summary"]["total_tokens"] == 30
