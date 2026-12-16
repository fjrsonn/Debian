import subprocess
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fjr import tmux_engine


class TmuxEngineTests(unittest.TestCase):
    @patch("fjr.tmux_engine.shutil.which", return_value="/usr/bin/tmux")
    @patch("fjr.tmux_engine._tmux")
    def test_builds_full_width_ai_row_before_tool_columns(self, tmux, _which):
        def response(*args, **kwargs):
            if args[0] == "has-session":
                return subprocess.CompletedProcess(args, 1, stdout="", stderr="")
            if args[:2] == ("display-message", "-p"):
                return subprocess.CompletedProcess(args, 0, stdout="%1\n", stderr="")
            if args[0] == "split-window" and "-P" in args:
                return subprocess.CompletedProcess(args, 0, stdout="%3\n", stderr="")
            return subprocess.CompletedProcess(args, 0, stdout="", stderr="")

        tmux.side_effect = response
        layout = {"id": "rede", "panes": [
            {"title": "Interfaces", "command": ["bash"]},
            {"title": "Sockets", "command": ["bash"]},
        ]}
        name = tmux_engine.open_layout(layout, attach=False)
        self.assertEqual(name, "fjr-rede")
        calls = [call.args for call in tmux.call_args_list]
        splits = [call for call in calls if call[0] == "split-window"]
        self.assertEqual(len(splits), 2)
        self.assertIn("-v", splits[0])
        self.assertIn("fjr ai --layout rede", splits[0][-1])
        self.assertIn("-h", splits[1])

    @unittest.skipUnless(shutil.which("tmux"), "tmux nao instalado")
    def test_real_tmux_creates_expected_panes_on_isolated_socket(self):
        with tempfile.TemporaryDirectory(prefix="fjr-tmux-test-") as temporary:
            temp = Path(temporary)
            socket = temp / "tmux.sock"
            wrapper = temp / "tmux"
            wrapper.write_text(f"#!/bin/sh\nexec {shutil.which('tmux')} -S {socket} \"$@\"\n", encoding="utf-8")
            wrapper.chmod(0o755)
            fake_fjr = temp / "fjr"
            fake_fjr.write_text("#!/bin/sh\nsleep 60\n", encoding="utf-8")
            fake_fjr.chmod(0o755)
            env = os.environ.copy()
            env["PATH"] = f"{temp}:{env['PATH']}"
            env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")
            layout = {
                "id": "integration", "panes": [
                    {"title": "Ferramenta 1", "command": ["bash"]},
                    {"title": "Ferramenta 2", "command": ["bash"]},
                ]
            }
            try:
                created = subprocess.run([
                    sys.executable, "-c",
                    "from fjr.tmux_engine import open_layout; open_layout(" + repr(layout) + ", attach=False)",
                ], env=env, capture_output=True, text=True)
                self.assertEqual(created.returncode, 0, created.stderr)
                result = subprocess.run([
                    str(wrapper), "list-panes", "-t", "fjr-integration", "-F", "#{pane_title}"
                ], env=env, check=True, capture_output=True, text=True)
                self.assertEqual(len(result.stdout.splitlines()), 3)
                self.assertIn("Ferramenta 1", result.stdout)
                self.assertIn("Ferramenta 2", result.stdout)
            finally:
                subprocess.run([str(wrapper), "kill-server"], env=env, capture_output=True, check=False)


if __name__ == "__main__":
    unittest.main()
