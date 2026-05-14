# Mode A - Metered Bridge (`--print`)

Mode A is the structured, observable way to call Claude as a subprocess.
Every call returns a cost in USD and token counts alongside the response.

## When to use

- You need to track spend per agent or per pipeline run
- You're building a multi-tenant service and need per-request attribution
- You want structured JSON events (tool calls, assistant turns) not just text

## Command

```bash
claude \
  --print - \
  --output-format stream-json \
  --verbose \
  --dangerously-skip-permissions \
  --allowedTools "Edit Write Read Glob Grep Bash" \
  --max-turns 20 \
  --model claude-sonnet-4-6
```

## Output - JSON-Lines stream

Every line is a complete JSON object:

```jsonl
{"type":"system","subtype":"init","session_id":"abc123","model":"claude-sonnet-4-6"}
{"type":"assistant","message":{"content":[{"type":"text","text":"Let me read the file..."}]}}
{"type":"tool_use","name":"Read","input":{"file_path":"src/main.py"}}
{"type":"tool_result","content":"# main.py\nimport fastapi..."}
{"type":"assistant","message":{"content":[{"type":"text","text":"The main entry point is..."}]}}
{"type":"result","subtype":"success","total_cost_usd":0.0142,"num_turns":3,"is_error":false,"usage":{"input_tokens":1240,"output_tokens":380}}
```

## Result subtypes

| `subtype` | Meaning |
|---|---|
| `"success"` | Completed normally |
| `"error_max_turns"` | Hit `--max-turns` limit |
| `"error"` | Generic error |

## Session resume

Mode A supports multi-turn conversation continuity:

```python
# First call - claude creates a session
result = subprocess.run(["claude", "--print", "-", ...], ...)
session_id = extract_session_id(result.stdout)

# Second call - continue the conversation
args = ["claude", "--print", "-", "--resume", session_id, ...]
```

## Extracting the session ID

```python
import json

def get_session_id(stdout: str) -> str:
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
            if sid := event.get("session_id"):
                return sid
        except json.JSONDecodeError:
            pass
    return ""
```

## Cost monitoring

```python
def get_cost(stdout: str) -> float:
    for line in reversed(stdout.splitlines()):
        try:
            event = json.loads(line)
            if event.get("type") == "result":
                return event.get("total_cost_usd", 0.0) or 0.0
        except json.JSONDecodeError:
            pass
    return 0.0
```
