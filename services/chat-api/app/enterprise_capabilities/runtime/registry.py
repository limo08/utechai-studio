from __future__ import annotations

from typing import Any, Awaitable, Callable

from .contracts import CapabilityExecutionContext


CapabilityHandler = Callable[[dict[str, Any], CapabilityExecutionContext], Awaitable[dict[str, Any]]]
CapabilityHandlerFactory = Callable[[str], CapabilityHandler]


class CapabilityHandlerRegistry:
    """One execution registry for all UTECH-owned DSH capability adapters."""

    def __init__(self) -> None:
        self._handlers: dict[str, CapabilityHandler] = {}
        self._prefix_handlers: dict[str, CapabilityHandlerFactory] = {}

    def register(self, capability_ref: str, handler: CapabilityHandler) -> None:
        if capability_ref in self._handlers:
            raise ValueError(f"duplicate capability handler: {capability_ref}")
        self._handlers[capability_ref] = handler

    def register_prefix(self, prefix: str, factory: CapabilityHandlerFactory) -> None:
        """Bind a dynamic capability namespace, e.g. ``dagflow.``.

        Exact registrations always win. A prefix factory receives the requested
        reference and returns the handler for that instance, which keeps
        per-tenant dynamic tools out of the process-global static registry.
        """
        if not prefix or not prefix.endswith("."):
            raise ValueError("capability prefix must end with '.'")
        if prefix in self._prefix_handlers:
            raise ValueError(f"duplicate capability prefix: {prefix}")
        self._prefix_handlers[prefix] = factory

    def require(self, capability_ref: str) -> CapabilityHandler:
        handler = self._handlers.get(capability_ref)
        if handler is not None:
            return handler
        for prefix in sorted(self._prefix_handlers, key=len, reverse=True):
            if capability_ref.startswith(prefix):
                return self._prefix_handlers[prefix](capability_ref)
        raise LookupError(f"capability handler is unavailable: {capability_ref}")

    def refs(self) -> tuple[str, ...]:
        return tuple(sorted(self._handlers))
