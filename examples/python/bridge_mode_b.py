"""
Claude Bridge - Mode B (Subscription / Unlimited)
Omits --print flag; pipes prompt via stdin.
No per-call cost data - draws from subscription budget.
"""
from __future__ import annotations

import os
import re
import subprocess


_NESTING_GUARDS = [
    "CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT",
    "CLAUDE_CODE_SESSION", "CLAUDE_CODE_PARENT_SESSION",
]

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*[a-zA-Z]|\x1b[()][AB012]|\x1b[=>]")
_BOX_CHARS = set("─│╭╮╰╯┤├┬┴┼━┃┡┩┢┪")
_SPINNER_CHARS = set("⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏")


def _build_env() -> dict[str, str]:
    env = os.environ.copy()
    for key in _NESTING_GUARDS:
        env.pop(key, None)
    return env


def _clean(raw: str) -> str:
    """Strip ANSI codes and Claude terminal UI chrome from output."""
    text = _ANSI_RE.sub("", raw)
    lines = []
    for line in text.splitlines():
        s = line.strip()
        if not s:
            lines.append(line)
            continue
        if all(c in _BOX_CHARS or c == " " for c in s):
            continue
        if all(c in _SPINNER_CHARS for c in s):
            continue
        if "Welcome back" in s or "Tips for getting started" in s:
            continue
        lines.append(line)
    return "\n".join(lines).strip()


def invoke(
    prompt: str,
    *,
    cwd: str = ".",
    allowed_tools: list[str] | None = None,
    max_turns: int = 10,
    timeout: int = 900,
) -> str:
    """
    Call Claude via stdin-pipe (no --print). Returns cleaned text response.

    No cost/token tracking - subscription budget is not metered per-call.
    Timeout is higher than Mode A to account for startup overhead.

    Args:
        prompt: The full prompt (system + user combined).
        cwd: Working directory for the claude process.
        allowed_tools: Tools Claude may use. Defaults to safe read-only set.
        max_turns: Maximum agent turns.
        timeout: Subprocess timeout in seconds (recommend 2x Mode A value).

    Returns:
        str - cleaned response text
    """
    tools = allowed_tools or ["Read", "Glob", "Grep"]
    args = [
        "claude",
        "--dangerously-skip-permissions",
        "--allowedTools", " ".join(tools),
        "--max-turns", str(max_turns),
    ]

    result = subprocess.run(
        args,
        input=prompt,
        capture_output=True,
        text=True,
        cwd=cwd,
        env=_build_env(),
        timeout=timeout,
    )
    return _clean(result.stdout + result.stderr)


if __name__ == "__main__":
    response = invoke(
        "List the top 3 files in the current directory and explain what they do.",
        allowed_tools=["Read", "Glob"],
        max_turns=5,
    )
    print(response)
