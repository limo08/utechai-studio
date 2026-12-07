from __future__ import annotations

import asyncio
from collections.abc import Mapping
from typing import Any

from app.dsh_runtime.contracts import CreateRuntimeRequest, CreateSessionRequest, SessionSpec
from app.dsh_runtime.gateway import DshAgentKernelGateway


class FakeDelegationTransport:
    def __init__(self) -> None:
        self.requests: list[dict[str, Any]] = []

    async def request(
        self,
        method: str,
        path: str,
        *,
        json: Mapping[str, Any] | None = None,
        params: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        self.requests.append({"method": method, "path": path, "json": json, "params": params})
        if method == "POST" and path == "/v1/runtimes":
            return {
                "runtimeId": "runtime-delegation",
                "kernelVersion": "0.2.2-rc.2",
                "profileVersion": json["profileVersion"],
                "isolationKey": json["isolationKey"],
            }
        if method == "POST" and path.endswith("/sessions"):
            return {
                "sessionId": json["sessionId"],
                "status": "idle",
                "presetId": json.get("presetId", "askai-enterprise"),
                "workspaceId": json.get("workspaceId"),
            }
        if path.endswith("/workflow-runs") and method == "POST":
            return {"run": {"runId": "run-1", "status": "running"}}
        if path.endswith("/workflow-runs"):
            return {"runs": [{"runId": "run-1", "status": "running"}]}
        if path.endswith("/workflow-runs/run-1") and method == "GET":
            return {"run": {"runId": "run-1", "status": "running"}}
        if path.endswith("/workflow-runs/run-1/cancel"):
            return {"run": {"runId": "run-1", "status": "cancelled"}}
        if path.endswith("/subagents") and method == "GET":
            return {"subagents": [{"id": "child-1"}], "diagnostics": []}
        if path.endswith("/messages"):
            return {"messageId": "message-1"}
        if path.endswith("/interrupt"):
            return {"accepted": True}
        raise AssertionError((method, path, json, params))


def test_gateway_forwards_native_workflow_and_subagent_calls() -> None:
    async def run() -> None:
        transport = FakeDelegationTransport()
        gateway = DshAgentKernelGateway(transport)
        runtime = await gateway.create_runtime(CreateRuntimeRequest(
            tenant_id="tenant-a", profile_version="profile-1", isolation_key="tenant-a:profile-1",
        ))
        session = await gateway.create_session(CreateSessionRequest(
            runtime_id=runtime.runtime_id,
            session_spec=SessionSpec(
                conversation_id="conversation-1", tenant_id="tenant-a", user_id="user-a",
                profile_version="profile-1",
            ),
        ))
        session_id = session.session_id
        base = f"/v1/runtimes/{runtime.runtime_id}/sessions/{session_id}"

        started = await gateway.start_workflow(
            session_id,
            "phase('one')\nreturn 1",
            {"name": "admission", "description": "gateway forwarding"},
            {"topic": "x"},
        )
        assert started["run"]["runId"] == "run-1"
        assert transport.requests[-1] == {
            "method": "POST",
            "path": f"{base}/workflow-runs",
            "json": {
                "script": "phase('one')\nreturn 1",
                "meta": {"name": "admission", "description": "gateway forwarding"},
                "args": {"topic": "x"},
            },
            "params": None,
        }

        listed = await gateway.list_workflow_runs(session_id)
        assert listed["runs"][0]["runId"] == "run-1"
        current = await gateway.workflow_run(session_id, "run-1")
        assert current["run"]["status"] == "running"
        cancelled = await gateway.cancel_workflow_run(session_id, "run-1", "admin")
        assert cancelled["run"]["status"] == "cancelled"
        assert transport.requests[-1]["json"] == {"reason": "admin"}

        subagents = await gateway.list_subagents(session_id)
        assert subagents["subagents"][0]["id"] == "child-1"
        prompted = await gateway.prompt_subagent(
            session_id, "child-1", "continue", "steer", request_id="request-1",
        )
        assert prompted["messageId"] == "message-1"
        assert transport.requests[-1] == {
            "method": "POST",
            "path": f"{base}/subagents/child-1/messages",
            "json": {
                "requestId": "request-1",
                "delivery": "steer",
                "content": [{"type": "text", "text": "continue"}],
            },
            "params": None,
        }
        interrupted = await gateway.interrupt_subagent(session_id, "child-1")
        assert interrupted["accepted"] is True
        assert transport.requests[-1]["path"] == f"{base}/subagents/child-1/interrupt"

    asyncio.run(run())
