from __future__ import annotations

from knowledge_acl.backend.masking import (
    redact_candidate,
    redact_text,
    subject_may_see,
)
from knowledge_acl.backend.subjects import build_subject


POLICY = {
    "patterns": [{"name": "订单金额", "regex": r"订单金额[:：]\s*[0-9,]+"}],
    "replacement": "[已脱敏]",
    "visible_to": [{"subject_type": "role", "subject_id": "boss"}],
}


def test_redact_text_replaces_protected_field() -> None:
    assert redact_text("订单金额：12,345 元", POLICY) == "[已脱敏] 元"


def test_redact_candidate_masks_text_context_and_metadata() -> None:
    item = {
        "text": "订单金额：100",
        "contextualText": "订单金额：100",
        "titlePath": ["订单金额：100"],
        "metadata": {"备注": "订单金额：100", "other": 1},
    }
    masked = redact_candidate(item, POLICY)
    assert masked["text"] == "[已脱敏]"
    assert masked["metadata"]["备注"] == "[已脱敏]"
    assert masked["metadata"]["other"] == 1


def test_subject_visibility_matches_role_department_and_admin_role() -> None:
    boss = build_subject(
        main_id="tenant", user_id="boss", role_ids={"boss"}, settings={},
    )
    assert subject_may_see(POLICY, boss) is True

    employee = build_subject(
        main_id="tenant", user_id="employee", role_ids={"staff"}, settings={},
    )
    assert subject_may_see(POLICY, employee) is False
