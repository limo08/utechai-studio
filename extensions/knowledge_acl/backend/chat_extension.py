"""chat-api product extension entrypoint."""

from __future__ import annotations


def create_product_extension():
    from app.product.extensions import ProductExtension

    from .async_policy import AsyncKnowledgeAccessPolicy

    return ProductExtension(
        extension_id="utech.knowledge_acl",
        edition="enterprise",
        features={
            "knowledgeAcl": True,
            "knowledgeFieldMasking": True,
        },
        organization_defaults={
            "edition": "enterprise",
            "tier": "enterprise",
            "billing_enabled": False,
            "user_limit": None,
            "total_points": None,
            "used_points": 0,
            "is_own_model": True,
        },
        knowledge_access_policy=AsyncKnowledgeAccessPolicy(admin_mode=False),
    )
