"""Administrator-facing listing and control of native DSH subagents."""

from __future__ import annotations

from typing import Any

from app.core.config import get_settings
from app.dsh_runtime.bindings import KernelBindingRepository
from app.dsh_runtime.gateway import DshAgentKernelGateway
from app.dsh_runtime.runtime_coordinator import RuntimeCoordinator

from .workflow_service import WorkflowNotFoundError, WorkflowValidationError


class DshSubagentService:
    def __init__(
        self,
        *,
        bindings: KernelBindingRepository,
        coordinator: RuntimeCoordinator,
        gateway: DshAgentKernelGateway,
        settings: Any | None = None,
    ) -> None:
        self._bindings = bindings
        self._coordinator = coordinator
        self._gateway = gateway
        self._settings = settings

    def _config(self) -> Any:
        return self._settings or get_settings()

    async def list(self, conversation_id: str, main_id: str) -> dict[str, Any]:
        binding = await self._require_binding(conversation_id, main_id)
        await self._coordinator.restore(binding)
        response = await self._gateway.list_subagents(str(binding["kernel_session_id"]))
        return {
            "subagents": response.get("subagents") or [],
            "diagnostics": response.get("diagnostics") or [],
        }

    async def prompt(
        self,
        conversation_id: str,
        child_id: str,
        *,
        text: str,
        delivery: str,
        main_id: str,
    ) -> dict[str, Any]:
        value = str(text or "")
        if not value.strip():
            raise WorkflowValidationError("subagent_prompt_required")
        if len(value) > int(self._config().DSH_SUBAGENT_MAX_PROMPT_CHARS):
            raise WorkflowValidationError("subagent_prompt_too_large")
        if delivery not in {"queue", "steer"}:
            raise WorkflowValidationError("subagent_delivery_invalid")
        binding = await self._require_binding(conversation_id, main_id)
        await self._coordinator.restore(binding)
        return await self._gateway.prompt_subagent(
            str(binding["kernel_session_id"]), child_id, value, delivery,
        )

    async def interrupt(
        self, conversation_id: str, child_id: str, *, main_id: str,
    ) -> dict[str, Any]:
        binding = await self._require_binding(conversation_id, main_id)
        await self._coordinator.restore(binding)
        return await self._gateway.interrupt_subagent(
            str(binding["kernel_session_id"]), child_id,
        )

    async def _require_binding(self, conversation_id: str, main_id: str) -> dict[str, Any]:
        binding = await self._bindings.current(
            conversation_id, tenant_id=main_id, user_id="",
        )
        if binding is None:
            raise WorkflowNotFoundError("conversation_binding_not_found")
        if str(binding.get("preset_id") or "") == "code":
            raise WorkflowValidationError("code_preset_not_supported")
        if str(binding.get("execution_location") or "") not in {"server", "remote_sandbox"}:
            raise WorkflowValidationError("subagents_require_server_execution")
        return binding
