"""Isolated DAG workflow control plane.

The package owns its own Mongo collections and does not import the existing
DSH workflow automation. Cross-cutting hooks are additive: the runtime profile
compiler merges the dynamic catalog, and the capability registry resolves the
``dagflow.`` prefix.
"""

from .catalog import DagWorkflowCatalog
from .capability import make_dagflow_handler
from .service import (
    DagWorkflowConflictError,
    DagWorkflowNotFoundError,
    DagWorkflowService,
    DagWorkflowValidationError,
)

__all__ = [
    "DagWorkflowCatalog",
    "DagWorkflowConflictError",
    "DagWorkflowNotFoundError",
    "DagWorkflowService",
    "DagWorkflowValidationError",
    "make_dagflow_handler",
]
