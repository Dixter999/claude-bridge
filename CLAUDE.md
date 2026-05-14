# Claude Bridge - Skill Instructions

You are equipped with the Claude Bridge skill. When asked to integrate Claude as a backend agent in any project, use the patterns below.

## Core concept

The Claude Bridge runs the `claude` CLI as a subprocess, sending prompts via stdin and capturing the response. No API key needed when using a Claude subscription.

## Two modes

**Mode A - Metered** (`--print -`): Returns stream-json with `total_cost_usd`, `input_tokens`, `output_tokens`. Use when cost tracking matters.

**Mode B - Subscription** (no `--print`): Stdin-pipe to the interactive claude binary. Returns raw text (strip ANSI). Use when you want unlimited calls on a subscription plan.

## Always do

1. Strip nesting guard env vars before spawning: `CLAUDECODE`, `CLAUDE_CODE_SESSION`, `CLAUDE_CODE_ENTRYPOINT`, `CLAUDE_CODE_PARENT_SESSION`
2. Pass `--dangerously-skip-permissions` to skip interactive prompts
3. Pass `--allowedTools` to restrict the tool surface to what the agent actually needs
4. Pass `--max-turns` to prevent infinite agent loops
5. Set `cwd` to the target project directory so tools (Edit, Write, Bash) affect the right files
6. For Mode B: apply 2× timeout multiplier (startup overhead)

## Tool surfaces by agent role

| Role | `--allowedTools` |
|------|-----------------|
| Read-only analysis | `Read Glob Grep` |
| Code writer | `Edit Write Read Glob Grep Bash MultiEdit` |
| Test runner | `Bash Read` |
| Full agent | `Edit Write Read Glob Grep Bash MultiEdit WebFetch` |

## Token reduction (apply to both modes)

- **RTK**: Instruct agents to prefix heavy Bash commands with `rtk` (filters pytest/git output 60–90%)
- **TOON**: Encode structured JSON data sent to Claude in TOON format (40% smaller, lossless)
- **Truncation**: For read-only agents, trim context to 2500 chars - they don't need the full body

## Quick copy-paste (Python, Mode B)

```python
import os, re, subprocess

def invoke(prompt, cwd=".", tools=None, max_turns=10, timeout=900):
    for k in ["CLAUDECODE","CLAUDE_CODE_SESSION","CLAUDE_CODE_ENTRYPOINT","CLAUDE_CODE_PARENT_SESSION"]:
        os.environ.pop(k, None)
    r = subprocess.run(
        ["claude","--dangerously-skip-permissions","--allowedTools",
         " ".join(tools or ["Read","Glob","Grep"]),"--max-turns",str(max_turns)],
        input=prompt, capture_output=True, text=True, cwd=cwd, timeout=timeout,
    )
    return re.sub(r'\x1b\[[0-9;]*[a-zA-Z]', '', r.stdout + r.stderr).strip()
```
