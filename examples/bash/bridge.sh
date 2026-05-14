#!/usr/bin/env bash
# Claude Bridge - Bash implementation
# Usage:
#   ./bridge.sh "Your prompt here"                  # Mode B (default)
#   ./bridge.sh "Your prompt here" --mode-a          # Mode A (stream-json)

set -euo pipefail

PROMPT="${1:-}"
MODE="${2:-}"
MAX_TURNS="${MAX_TURNS:-10}"
ALLOWED_TOOLS="${ALLOWED_TOOLS:-Read Glob Grep}"
CWD="${CWD:-.}"

if [[ -z "$PROMPT" ]]; then
  echo "Usage: $0 <prompt> [--mode-a]" >&2
  exit 1
fi

# Strip nesting guard env vars
unset CLAUDECODE CLAUDE_CODE_ENTRYPOINT CLAUDE_CODE_SESSION CLAUDE_CODE_PARENT_SESSION 2>/dev/null || true

if [[ "$MODE" == "--mode-a" ]]; then
  # Mode A - stream-json, cost tracking
  echo "$PROMPT" | claude \
    --print - \
    --output-format stream-json \
    --verbose \
    --dangerously-skip-permissions \
    --allowedTools "$ALLOWED_TOOLS" \
    --max-turns "$MAX_TURNS" \
    | python3 -c "
import sys, json
for line in sys.stdin:
    try:
        e = json.loads(line)
        if e.get('type') == 'assistant':
            for b in e.get('message', {}).get('content', []):
                if b.get('type') == 'text': print(b['text'], end='')
        elif e.get('type') == 'result':
            print(f\"\n\n[cost: \${e.get('total_cost_usd', 0):.4f}]\", file=sys.stderr)
    except: pass
"
else
  # Mode B - stdin-pipe, subscription budget
  echo "$PROMPT" | claude \
    --dangerously-skip-permissions \
    --allowedTools "$ALLOWED_TOOLS" \
    --max-turns "$MAX_TURNS" \
    | sed 's/\x1b\[[0-9;]*[mGKHF]//g'  # strip basic ANSI
fi
