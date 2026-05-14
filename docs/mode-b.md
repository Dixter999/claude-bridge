# Mode B - Subscription Bridge (stdin-pipe)

Mode B omits `--print` entirely. The prompt is piped to claude's stdin
and the raw interactive output is captured and cleaned.

## When to use

- You have a Claude subscription and want to maximize throughput
- Cost tracking per call is not required
- You're running high-frequency automated pipelines

## Command

```bash
claude \
  --dangerously-skip-permissions \
  --allowedTools "Edit Write Read Glob Grep Bash" \
  --max-turns 20 \
  < prompt.txt
```

## Output cleanup

Mode B returns interactive terminal output including ANSI escape sequences,
spinner animations, and Claude's UI chrome. Clean it before use:

```python
import re

_ANSI_RE = re.compile(r'\x1b\[[0-9;]*[a-zA-Z]|\x1b[()][AB012]|\x1b[=>]')
_BOX = set('─│╭╮╰╯┤├┬┴┼━┃┡┩┢┪')
_SPIN = set('⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏')

def clean(raw: str) -> str:
    text = _ANSI_RE.sub('', raw)
    lines = []
    for line in text.splitlines():
        s = line.strip()
        if not s: lines.append(line); continue
        if all(c in _BOX or c == ' ' for c in s): continue
        if all(c in _SPIN for c in s): continue
        if 'Welcome back' in s or 'Tips for getting started' in s: continue
        lines.append(line)
    return '\n'.join(lines).strip()
```

## Timeout

Mode B has ~10–30s startup overhead (welcome banner, initialization).
Use at least 2× your Mode A timeout:

```python
# Mode A: 300s per agent
# Mode B: 900s per agent (floor)
timeout = max(agent_yaml_timeout * 2, 900)
```

## No session resume

Mode B does not support `--resume`. Each call is stateless.

For multi-turn conversation context, inject previous exchanges into the prompt:

```python
history = []

def chat(user_message: str) -> str:
    history.append(f"User: {user_message}")
    prompt = "\n".join(history) + "\nAssistant:"
    response = invoke_mode_b(prompt)
    history.append(f"Assistant: {response}")
    return response
```

## What's in the output

After cleanup, Mode B returns the agent's final response text - the same
information you'd get from Mode A's `assistant` text blocks, concatenated.
Tool call results, intermediate reasoning, and turn structure are not
separately accessible.
