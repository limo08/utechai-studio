from __future__ import annotations

from unittest import TestCase

from app.api.routes.health import _blocking_checks


class ReadinessPolicyTests(TestCase):
    def test_missing_docling_blocks_when_required(self) -> None:
        checks = {"mongo": True, "docling": False}
        self.assertEqual(["docling"], _blocking_checks(checks, set()))

    def test_missing_docling_is_optional_when_not_required(self) -> None:
        checks = {"mongo": True, "docling": False}
        self.assertEqual([], _blocking_checks(checks, {"docling"}))

    def test_other_failures_always_block(self) -> None:
        checks = {"mongo": False, "docling": False}
        self.assertEqual(["mongo"], _blocking_checks(checks, {"docling"}))

    def test_all_green_is_ready(self) -> None:
        checks = {"mongo": True, "docling": True}
        self.assertEqual([], _blocking_checks(checks, set()))
