"""
Claude Bridge - Mode A (Metered / API-style)
Uses --print flag with stream-json output.
Returns cost_usd, token counts, and structured events per call.
"""
from __future__ import annotations

import json
import os
import subprocess


_NESTING_GUARDS = [
    "CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT",
    "CLAUDE_CODE_SESSION", "CLAUDE_CODE_PARENT_SESSION",
]


def _build_env() -> dict[str, str]:
    env = os.environ.copy()
    for key in _NESTING_GUARDS:
        env.pop(key, None)
    return env


def _parse(stdout: str) -> dict:
    texts, cost_usd, input_tokens, output_tokens = [], 0.0, 0, 0
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        t = event.get("type", "")
        if t == "assistant":
            for block in event.get("message", {}).get("content", []):
                if block.get("type") == "text" and block.get("text"):
                    texts.append(block["text"])
        elif t == "result":
            cost_usd = event.get("total_cost_usd", 0.0) or 0.0
            usage = event.get("usage", {})
            input_tokens = usage.get("input_tokens", 0)
            output_tokens = usage.get("output_tokens", 0)
    return {
        "content": "\n\n".join(texts).strip(),
        "cost_usd": cost_usd,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
    }


def invoke(
    prompt: str,
    *,
    cwd: str = ".",
    allowed_tools: list[str] | None = None,
    max_turns: int = 10,
    model: str = "",
    timeout: int = 300,
) -> dict:
    """
    Call Claude via --print mode. Returns content + cost/token metadata.

    Args:
        prompt: The full prompt (system + user combined).
        cwd: Working directory for the claude process.
        allowed_tools: Tools Claude may use. Defaults to safe read-only set.
        max_turns: Maximum agent turns.
        model: Optional model pin (e.g. "claude-sonnet-4-6").
        timeout: Subprocess timeout in seconds.

    Returns:
        dict with keys: content, cost_usd, input_tokens, output_tokens
    """
    tools = allowed_tools or ["Read", "Glob", "Grep"]
    args = [
        "claude",
        "--print", "-",
        "--output-format", "stream-json",
        "--verbose",
        "--dangerously-skip-permissions",
        "--allowedTools", " ".join(tools),
        "--max-turns", str(max_turns),
    ]
    if model:
        args.extend(["--model", model])

    result = subprocess.run(
        args,
        input=prompt,
        capture_output=True,
        text=True,
        cwd=cwd,
        env=_build_env(),
        timeout=timeout,
    )
    return _parse(result.stdout)


if __name__ == "__main__":
    response = invoke(
        "List the top 3 files in the current directory and explain what they do.",
        allowed_tools=["Read", "Glob"],
        max_turns=5,
    )
    print(response["content"])
    print(f"\n--- cost: ${response['cost_usd']:.4f} | tokens: {response['input_tokens']}in/{response['output_tokens']}out")
