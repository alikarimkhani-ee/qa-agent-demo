"""
Unit tests for the mechanics layer.

The whole argument in one file: this deterministic code can be pinned down
with exact assertions. A prompt can only be *eval'd* statistically - you can
never write `assertEqual` against a model's free-form output and trust it.
Run:  python -m unittest -v
"""
import unittest

from mechanics import (
    fetch_page, parse_confluence, parse_jira, find_contradictions,
    build_qtest_payload,
)


class TestParsing(unittest.TestCase):
    def setUp(self):
        self.conf = parse_confluence(fetch_page("confluence_login_spec.html"))
        self.jira = parse_jira(fetch_page("jira_PROJ-101.json"))

    def test_strikethrough_is_flagged_removed(self):
        phone = [r for r in self.conf if "phone number" in r.text.lower()][0]
        self.assertFalse(phone.active, "struck-through requirement must be inactive")

    def test_active_requirements_stay_active(self):
        pwd = [r for r in self.conf if "at least 8" in r.text.lower()][0]
        self.assertTrue(pwd.active)

    def test_constraint_extraction(self):
        pwd = [r for r in self.conf if "8 characters" in r.text.lower()][0]
        self.assertEqual(pwd.constraints.get("password_min_length"), 8)

    def test_contradiction_detected(self):
        issues = find_contradictions(self.jira, self.conf)
        self.assertEqual(len(issues), 1)
        self.assertIn("password_min_length", issues[0])

    def test_payload_is_structural_not_retyped(self):
        payload = build_qtest_payload([
            {"title": "T", "requirement": "R",
             "action": "a", "expected": "e"}
        ])
        self.assertEqual(payload[0]["id"], "TC-001")
        self.assertEqual(len(payload[0]["steps"]), 2)


if __name__ == "__main__":
    unittest.main()
