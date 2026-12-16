"""Build isolated, reproducible tmux sessions from JSON layout definitions."""
from __future__ import annotations

import os
import shutil
import shlex
import subprocess
from pathlib import Path

from . import config


class TmuxError(RuntimeError):
    pass


def _tmux(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    result = subprocess.run(["tmux", *args], text=True, capture_output=True)
    if check and result.returncode:
        raise TmuxError(result.stderr.strip() or "Falha ao executar tmux")
    return result


def _session_name(layout: dict) -> str:
    return f"fjr-{layout['id']}"


def open_layout(layout: dict, attach: bool = True) -> str:
    if not shutil.which("tmux"):
        raise TmuxError("tmux nao encontrado. Instale com: sudo apt install tmux")
    name = _session_name(layout)
    exists = _tmux("has-session", "-t", name, check=False).returncode == 0
    if not exists:
        panes = layout["panes"]
        ai_argv = ["fjr", "ai", "--layout", layout["id"]]
        first_command = panes[0].get("command", ["bash"]) if panes else ["bash"]
        _tmux("new-session", "-d", "-s", name, "-n", "Laboratorio", "-c", str(Path.cwd()), shlex.join(first_command))
        first_id = _tmux("display-message", "-p", "-t", f"{name}:0.0", "#{pane_id}").stdout.strip()
        pane_ids = [first_id]
        _tmux("split-window", "-d", "-v", "-p", "30", "-t", first_id, "-c", str(Path.cwd()), shlex.join(ai_argv))
        # The AI pane spans the full bottom row; tool panes divide the top row.
        for pane in panes[1:]:
            created = _tmux("split-window", "-d", "-P", "-F", "#{pane_id}", "-h", "-t", first_id,
                            "-c", str(Path.cwd()), shlex.join(pane.get("command", ["bash"]))).stdout.strip()
            pane_ids.append(created)
        for pane_id, pane in zip(pane_ids, panes):
            _tmux("select-pane", "-t", pane_id, "-T", pane["title"], check=False)
        _tmux("select-pane", "-t", f"{name}:0.0")
        _tmux("set-option", "-t", f"{name}:0", "-w", "pane-border-status", "top")
        _tmux("set-option", "-t", f"{name}:0", "-w", "pane-border-format", " #{pane_index}: #{pane_title} ")
        _tmux("set-option", "-t", name, "mouse", "on")
    if attach:
        if os.environ.get("TMUX"):
            _tmux("switch-client", "-t", name)
        else:
            os.execvp("tmux", ["tmux", "attach-session", "-t", name])
    return name
