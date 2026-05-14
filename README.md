# claude-bridge

> Run Claude as a headless AI backend from any language. No API key needed.

![Claude Bridge Architecture](assets/diagram.svg)

---

## What is this?

**Claude Bridge** is a pattern for calling the Claude Code CLI as a subprocess from any program, without a human at the terminal.

Instead of dealing with API keys, HTTP clients, and rate limit headers, you spawn `claude` as a child process, send your prompt via stdin, and read the response. Claude handles authentication, model selection, tool execution, and multi-turn reasoning.

```bash
echo "Analyze this codebase and list the top 3 improvement areas." | claude \
  --dangerously-skip-permissions \
  --allowedTools "Read Glob Grep" \
  --max-turns 10
```

---

## Two modes

| | Mode A - Metered | Mode B - Subscription |
|---|---|---|
| **Flag** | `--print -` | (omit --print) |
| **Output** | JSON-Lines stream | Raw text (ANSI cleanup needed) |
| **Cost data** | cost_usd per call | Not tracked |
| **Token counts** | Per call | Not tracked |
| **Session resume** | `--resume <id>` | Not available |
| **Best for** | Teams needing cost attribution | High-volume automated pipelines |

---

## Quick start

### Python - Mode B (subscription)

```python
import os, re, subprocess

def claude_invoke(prompt, cwd=".", tools=None, max_turns=10, timeout=900):
    env = {k: v for k, v in os.environ.items()
           if k not in {"CLAUDECODE", "CLAUDE_CODE_SESSION",
                        "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_PARENT_SESSION"}}
    result = subprocess.run(
        ["claude", "--dangerously-skip-permissions",
         "--allowedTools", " ".join(tools or ["Read", "Glob", "Grep"]),
         "--max-turns", str(max_turns)],
        input=prompt, capture_output=True, text=True,
        cwd=cwd, env=env, timeout=timeout,
    )
    raw = result.stdout + result.stderr
    return re.sub(r'\x1b\[[0-9;]*[a-zA-Z]', '', raw).strip()

response = claude_invoke("Summarize the main purpose of this project.")
print(response)
```

### Python - Mode A (metered, with cost tracking)

```python
import json, os, subprocess

def claude_invoke_metered(prompt, cwd=".", tools=None, max_turns=10):
    env = {k: v for k, v in os.environ.items()
           if k not in {"CLAUDECODE", "CLAUDE_CODE_SESSION",
                        "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_PARENT_SESSION"}}
    result = subprocess.run(
        ["claude", "--print", "-", "--output-format", "stream-json", "--verbose",
         "--dangerously-skip-permissions",
         "--allowedTools", " ".join(tools or ["Read", "Glob", "Grep"]),
         "--max-turns", str(max_turns)],
        input=prompt, capture_output=True, text=True,
        cwd=cwd, env=env, timeout=300,
    )
    texts, cost = [], 0.0
    for line in result.stdout.splitlines():
        try:
            e = json.loads(line)
            if e.get("type") == "assistant":
                for b in e.get("message", {}).get("content", []):
                    if b.get("type") == "text": texts.append(b["text"])
            elif e.get("type") == "result":
                cost = e.get("total_cost_usd", 0.0)
        except json.JSONDecodeError:
            pass
    return {"content": "\n\n".join(texts), "cost_usd": cost}
```

### Node.js

```js
const { invokeModeA, invokeModeB } = require('./examples/node/bridge.js');

// Mode B - subscription
const text = await invokeModeB('Explain what this file does.', {
  allowedTools: ['Read'],
  maxTurns: 5,
});

// Mode A - metered with cost
const { content, costUsd } = await invokeModeA('Write unit tests for auth.py', {
  allowedTools: ['Read', 'Glob', 'Edit', 'Write', 'Bash'],
  maxTurns: 20,
});
```

### Bash

```bash
./examples/bash/bridge.sh "List all Python files and their purpose"
./examples/bash/bridge.sh "Generate a test suite for this module" --mode-a
```

---

## Key rules

### 1. Strip nesting guards

When your program runs inside a Claude session, environment variables like `CLAUDECODE` are set. Strip them before spawning:

```python
GUARDS = ["CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT",
          "CLAUDE_CODE_SESSION", "CLAUDE_CODE_PARENT_SESSION"]
env = {k: v for k, v in os.environ.items() if k not in GUARDS}
```

### 2. Restrict tool surfaces with `--allowedTools`

Never give an agent more power than it needs:

```
Read-only analysis:    Read Glob Grep
Code writer:           Edit Write Read Glob Grep Bash MultiEdit
Test runner:           Bash Read
```

### 3. Always set `--max-turns`

Prevents runaway agent loops. Rule of thumb: 5-10 for simple tasks, 20-40 for complex multi-file work.

### 4. Set `cwd` to the project root

So `Edit`, `Write`, and `Bash` tools affect the right files:

```python
subprocess.run([...], cwd="/path/to/target-project", ...)
```

### 5. Use a higher timeout for Mode B

Mode B has 10-30s of startup overhead. Use at least 2x your Mode A timeout:

```python
# Mode A: timeout=300
# Mode B: timeout=900
```

---

## Token reduction

Fewer tokens = faster responses and lower cost. Three techniques that compose:

### RTK - filter Bash output

[RTK](https://github.com/rtk-ai/rtk) intercepts command output before it enters Claude's context. A 200-test pytest failure run produces around 15,000 tokens raw. RTK trims it to around 800.

Add to agent system prompt:
```
Use rtk to filter verbose output:
  rtk pytest tests/ -v
  rtk git diff main..HEAD
```

### TOON - compress structured data

[TOON](https://github.com/toon-format/toon) encodes JSON 40% smaller, losslessly. Claude reads it natively.

```
# JSON (55 tokens)
[{"task": "Write tests", "agent": "coder", "priority": "high"}]

# TOON (~33 tokens)
tasks
  - task: Write tests
    agent: coder
    priority: high
```

### Context truncation

For read-only agents, trim context to the first 2500 chars. They write output, they don't need the full input body.

---

## CLAUDE.md integration

Add `CLAUDE.md` to your project root. Both Mode A and Mode B load it automatically before reading the prompt:

```markdown
# MyProject

This is a FastAPI service. Test command: `uv run pytest tests/`.
Database: PostgreSQL at localhost:5432. Never commit .env files.
```

---

## Use as a Claude Code skill

Add to your project's `CLAUDE.md` to make Claude aware of the bridge pattern:

```markdown
## Agent backend
Use the Claude Bridge pattern from github.com/Dixter999/claude-bridge
when implementing any headless AI agent. See CLAUDE.md in that repo.
```

---

## Requirements

- `claude` CLI installed and authenticated (`claude --version`)
- `--dangerously-skip-permissions` available on your account/machine
- Python 3.8+ / Node.js 18+ / Bash 4+

---

## Files

```
claude-bridge/
├── examples/
│   ├── python/
│   │   ├── bridge_mode_a.py   # Metered - stream-json output
│   │   └── bridge_mode_b.py   # Subscription - stdin-pipe
│   ├── node/
│   │   └── bridge.js          # Node.js - both modes
│   └── bash/
│       └── bridge.sh          # Bash wrapper
├── docs/
│   ├── mode-a.md              # Mode A deep dive
│   ├── mode-b.md              # Mode B deep dive
│   └── token-reduction.md     # RTK, TOON, truncation
└── CLAUDE.md                  # Skill instructions for Claude Code
```

---

## License

MIT
