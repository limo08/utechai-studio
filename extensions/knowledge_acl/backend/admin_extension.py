"""admin-api product extension entrypoint."""

from __future__ import annotations


def create_admin_product_extension():
    from app.product.extensions import AdminProductExtension

    from .admin_api.routes import router
    from .admin_service import ensure_indexes
    from .async_policy import AsyncKnowledgeAccessPolicy

    return AdminProductExtension(
        extension_id="utech.knowledge_acl",
        edition="enterprise",
        organization_defaults={
            "edition": "enterprise",
            "tier": "enterprise",
            "billing_enabled": False,
            "user_limit": None,
            "total_points": 0,
            "used_points": 0,
            "is_own_model": True,
        },
        routers=(router,),
        startup=(ensure_indexes,),
        knowledge_access_policy=AsyncKnowledgeAccessPolicy(admin_mode=True),
    )
