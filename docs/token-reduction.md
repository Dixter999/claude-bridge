# Token Reduction

Fewer input tokens = faster responses. Three techniques that compose.

## 1. RTK - Filter Bash output

[RTK](https://github.com/rtk-ai/rtk) is a CLI proxy (47k GitHub stars) that intercepts
command output before it enters Claude's context window.

**The problem**: A 200-test pytest failure run produces ~15,000 tokens of output.
Only ~800 of those tokens are the actual failures and tracebacks you need.

**The fix**: Instruct your agents (via system prompt) to prefix heavy commands:

```
## Tool output compression
Use rtk to filter verbose command output:
  rtk pytest tests/ -v         → was: pytest tests/ -v
  rtk git diff main..HEAD       → was: git diff main..HEAD

RTK preserves failures and tracebacks. It removes passing test lines,
progress bars, and repeated boilerplate.
```

**Savings**: 60–90% token reduction on test output, 40–70% on git diff.

### Install RTK

```bash
npm i -g @rtk-ai/rtk
# or download binary: https://github.com/rtk-ai/rtk/releases
```

---

## 2. TOON - Compress structured data

[TOON](https://github.com/toon-format/toon) (Token-Oriented Object Notation) is a
structured data format that encodes the same information as JSON in ~40% fewer tokens.
Claude reads it natively - it's in its training data.

Apply TOON to structured data you send TO Claude in prompts: task lists,
metadata, configuration. Never apply it to data you expect Claude to emit back.

### Example

```python
import json

SAMPLE = [
    {"task": "Write authentication tests", "agent": "coder", "priority": "high", "max_turns": 20},
    {"task": "Update API docs", "agent": "documenter", "priority": "low", "max_turns": 10},
]

# JSON - verbose
json_str = json.dumps(SAMPLE)
# → 138 chars, ~42 tokens

# TOON - compact
toon_str = """tasks
  - task: Write authentication tests
    agent: coder
    priority: high
    max_turns: 20
  - task: Update API docs
    agent: documenter
    priority: low
    max_turns: 10"""
# → 125 chars, ~28 tokens  (~33% reduction)
```

### Simple TOON encoder

```python
def encode_toon(data, indent=0) -> str:
    pad = "  " * indent
    if isinstance(data, dict):
        lines = []
        for k, v in data.items():
            if isinstance(v, (dict, list)):
                lines.append(f"{pad}{k}")
                lines.append(encode_toon(v, indent + 1))
            else:
                lines.append(f"{pad}{k}: {v}")
        return "\n".join(lines)
    elif isinstance(data, list):
        lines = []
        for item in data:
            if isinstance(item, dict):
                first = True
                for k, v in item.items():
                    prefix = f"{pad}- " if first else f"{pad}  "
                    first = False
                    if isinstance(v, (dict, list)):
                        lines.append(f"{prefix}{k}")
                        lines.append(encode_toon(v, indent + 2))
                    else:
                        lines.append(f"{prefix}{k}: {v}")
            else:
                lines.append(f"{pad}- {item}")
        return "\n".join(lines)
    return str(data)
```

---

## 3. Context truncation

For agents that WRITE content (mockup, specify, cicd, dispatcher), they don't
need the full input context - they generate new content. Truncate their input:

```python
WRITERS = {"mockup", "specify", "cicd", "dispatcher", "finalize"}
BODY_LIMIT = 2500   # chars
CONTEXT_LIMIT = 1200  # chars for context.md / README

if agent_name in WRITERS:
    issue_body = issue_body[:BODY_LIMIT] + (
        "\n[...truncated for context efficiency]"
        if len(issue_body) > BODY_LIMIT else ""
    )
```

**Savings**: 5,000–25,000 tokens/run across 5 Phase 1 agents.

---

## Combined savings estimate

For a 13-agent pipeline on a typical medium-complexity issue:

| Technique | Tokens saved | Stage |
|---|---|---|
| RTK on pytest (tester) | ~14,000 | Phase 3 |
| RTK on git diff (code reviewer) | ~3,000 | Phase 2.5 |
| TOON on task_assignments | ~200 | All phases |
| Context truncation (5 agents) | ~10,000 | Phase 1 |
| **Total** | **~27,000** | - |

At ~$3/MTok (Sonnet 4.6 input), that's ~$0.08 saved per run - roughly 5% of total cost.
The bigger gain is speed: fewer tokens = faster first-token latency per turn.
