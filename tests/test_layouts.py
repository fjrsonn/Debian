import json
import unittest
from pathlib import Path

from fjr.layouts import PACKAGE_LAYOUTS, LayoutError, validate
from fjr.ai import _trim


class LayoutValidationTests(unittest.TestCase):
    def test_all_distributed_layouts_are_valid(self):
        files = sorted(PACKAGE_LAYOUTS.glob("*.json"))
        self.assertGreaterEqual(len(files), 7)
        for path in files:
            with self.subTest(path=path.name):
                layout = validate(json.loads(path.read_text(encoding="utf-8")), path)
                self.assertTrue(layout["panes"])

    def test_rejects_shell_command_as_string(self):
        data = {"id": "safe", "name": "Safe", "description": "x", "system_prompt": "x",
                "panes": [{"title": "Shell", "command": "echo unsafe"}]}
        with self.assertRaises(LayoutError):
            validate(data)

    def test_rejects_invalid_identifier(self):
        data = {"id": "../bad", "name": "Bad", "description": "x", "system_prompt": "x", "panes": []}
        with self.assertRaises(LayoutError):
            validate(data)

    def test_rejects_excess_panes(self):
        data = {"id": "too-many", "name": "Many", "description": "x", "system_prompt": "x",
                "panes": [{"title": str(i)} for i in range(6)]}
        with self.assertRaises(LayoutError):
            validate(data)

    def test_kali_layout_has_two_shared_container_panes(self):
        path = PACKAGE_LAYOUTS / "kali.json"
        layout = validate(json.loads(path.read_text(encoding="utf-8")), path)
        self.assertEqual(len(layout["panes"]), 2)
        self.assertEqual([pane["command"] for pane in layout["panes"]], [
            ["fjr", "kali-shell"], ["fjr", "kali-shell"]
        ])

    def test_kali_wifi_layout_has_two_radio_access_panes(self):
        path = PACKAGE_LAYOUTS / "kali-wifi.json"
        layout = validate(json.loads(path.read_text(encoding="utf-8")), path)
        self.assertEqual(len(layout["panes"]), 2)
        self.assertEqual([pane["command"] for pane in layout["panes"]], [
            ["fjr", "kali-radio-shell"], ["fjr", "kali-radio-shell"]
        ])

    def test_context_trim_preserves_complete_starting_user_message(self):
        messages = [
            {"role": "user", "content": "one"},
            {"role": "assistant", "content": "two"},
            {"role": "user", "content": "three"},
            {"role": "assistant", "content": "four"},
        ]
        trimmed = _trim(messages, max_messages=3, max_context_tokens=256)
        self.assertEqual(trimmed[0]["role"], "user")
        self.assertLessEqual(len(trimmed), 3)


if __name__ == "__main__":
    unittest.main()
