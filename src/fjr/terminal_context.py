"""Read bounded, redacted output from a layout's tmux tool panes."""
from __future__ import annotations

import re
import subprocess


class TerminalContextError(RuntimeError):
    pass


_PRIVATE_KEY = re.compile(
    r"-----BEGIN [^-]*PRIVATE KEY-----.*?-----END [^-]*PRIVATE KEY-----",
    re.DOTALL,
)
_SECRET_LINE = re.compile(
    r"(?im)^([^\n]*(?:api[_ -]?key|access[_ -]?token|auth(?:orization)?|"
    r"password|passwd|secret|passphrase|wpa[_ -]?psk|\bpsk\b)[^\n]*?[:=]\s*)[^\n]+$"
)
_BEARER = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]+")
_KEY_VALUE = re.compile(
    r"(?<![A-Za-z0-9])(?:gsk_[A-Za-z0-9_-]{16,}|xai-[A-Za-z0-9_-]{16,}|"
    r"sk-[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9]{20,})"
)

PANE_LINES = 70
PANE_CHAR_LIMIT = 2200
TOTAL_CHAR_LIMIT = 6000


def redact(text: str) -> str:
    text = _PRIVATE_KEY.sub("[PRIVATE KEY REDACTED]", text)
    text = _SECRET_LINE.sub(r"\1[REDACTED]", text)
    text = _BEARER.sub("Bearer [REDACTED]", text)
    return _KEY_VALUE.sub("[KEY REDACTED]", text)


def capture_layout_context(layout_id: str) -> str:
    """Capture recent output from tool panes, excluding the bottom AI pane."""
    session = f"fjr-{layout_id}"
    listed = subprocess.run(
        ["tmux", "list-panes", "-t", session, "-F",
         "#{pane_id}\t#{pane_top}\t#{pane_title}\t#{pane_current_command}"],
        text=True, capture_output=True,
    )
    if listed.returncode:
        detail = listed.stderr.strip() or f"sessao tmux ausente: {session}"
        raise TerminalContextError(detail)

    panes: list[tuple[str, int, str, str]] = []
    for line in listed.stdout.splitlines():
        fields = line.split("\t", 3)
        if len(fields) != 4:
            continue
        pane_id, top, title, command = fields
        try:
            panes.append((pane_id, int(top), title, command))
        except ValueError:
            continue
    if len(panes) < 2:
        raise TerminalContextError(f"nao encontrei panes de ferramentas na sessao {session}")

    # The layout engine puts the AI/Codex pane in the bottom row. This also
    # works with existing sessions created before pane-role metadata existed.
    ai_top = max(pane[1] for pane in panes)
    tool_panes = [pane for pane in panes if pane[1] < ai_top]
    if not tool_panes:
        raise TerminalContextError(f"nao encontrei panes de ferramentas na sessao {session}")

    sections: list[str] = []
    for index, (pane_id, _top, title, command) in enumerate(tool_panes, 1):
        captured = subprocess.run(
            ["tmux", "capture-pane", "-p", "-t", pane_id, "-S", f"-{PANE_LINES}"],
            text=True, capture_output=True,
        )
        output = captured.stdout if captured.returncode == 0 else "[captura indisponivel]"
        output = redact(output).strip()[-PANE_CHAR_LIMIT:]
        heading = title.strip() or f"Pane {index}"
        sections.append(f"### {heading} (comando: {command})\n{output or '[sem saida]'}")

    result = "\n\n".join(sections)
    if len(result) > TOTAL_CHAR_LIMIT:
        result = result[-TOTAL_CHAR_LIMIT:]
    return result
