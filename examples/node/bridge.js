/**
 * Claude Bridge - Node.js implementation
 * Supports both Mode A (--print, metered) and Mode B (stdin-pipe, unlimited).
 */

const { spawn } = require('node:child_process');

const NESTING_GUARDS = [
  'CLAUDECODE', 'CLAUDE_CODE_ENTRYPOINT',
  'CLAUDE_CODE_SESSION', 'CLAUDE_CODE_PARENT_SESSION',
];

const ANSI_RE = /\x1b\[[0-9;]*[a-zA-Z]|\x1b[()][AB012]|\x1b[=>]/g;
const BOX_CHARS = new Set([...'─│╭╮╰╯┤├┬┴┼━┃┡┩┢┪']);
const SPINNER_CHARS = new Set([...'⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏']);

function buildEnv() {
  const env = { ...process.env };
  for (const key of NESTING_GUARDS) delete env[key];
  return env;
}

function cleanOutput(raw) {
  return raw
    .replace(ANSI_RE, '')
    .split('\n')
    .filter(line => {
      const s = line.trim();
      if (!s) return true;
      if ([...s].every(c => BOX_CHARS.has(c) || c === ' ')) return false;
      if ([...s].every(c => SPINNER_CHARS.has(c))) return false;
      if (s.includes('Welcome back') || s.includes('Tips for getting started')) return false;
      return true;
    })
    .join('\n')
    .trim();
}

function parseModeA(stdout) {
  let content = '', costUsd = 0, inputTokens = 0, outputTokens = 0;
  const texts = [];
  for (const line of stdout.split('\n')) {
    try {
      const event = JSON.parse(line);
      if (event.type === 'assistant') {
        for (const block of event.message?.content ?? []) {
          if (block.type === 'text' && block.text) texts.push(block.text);
        }
      } else if (event.type === 'result') {
        costUsd = event.total_cost_usd ?? 0;
        inputTokens = event.usage?.input_tokens ?? 0;
        outputTokens = event.usage?.output_tokens ?? 0;
      }
    } catch { /* skip non-JSON lines */ }
  }
  return { content: texts.join('\n\n').trim(), costUsd, inputTokens, outputTokens };
}

/**
 * Mode A - uses --print flag, returns structured result with cost data.
 * @param {string} prompt
 * @param {object} opts
 * @returns {Promise<{content: string, costUsd: number, inputTokens: number, outputTokens: number}>}
 */
function invokeModeA(prompt, { cwd = '.', allowedTools = ['Read', 'Glob', 'Grep'], maxTurns = 10, model = '', timeout = 300_000 } = {}) {
  return new Promise((resolve, reject) => {
    const args = [
      '--print', '-',
      '--output-format', 'stream-json',
      '--verbose',
      '--dangerously-skip-permissions',
      '--allowedTools', allowedTools.join(' '),
      '--max-turns', String(maxTurns),
    ];
    if (model) args.push('--model', model);

    const child = spawn('claude', args, { cwd, env: buildEnv(), stdio: ['pipe', 'pipe', 'pipe'] });
    child.stdin.write(prompt);
    child.stdin.end();

    let stdout = '', stderr = '';
    child.stdout.on('data', d => stdout += d);
    child.stderr.on('data', d => stderr += d);

    const timer = setTimeout(() => { child.kill(); reject(new Error('Timeout')); }, timeout);
    child.on('close', () => { clearTimeout(timer); resolve(parseModeA(stdout)); });
    child.on('error', err => { clearTimeout(timer); reject(err); });
  });
}

/**
 * Mode B - no --print flag, returns cleaned text. No cost tracking.
 * @param {string} prompt
 * @param {object} opts
 * @returns {Promise<string>}
 */
function invokeModeB(prompt, { cwd = '.', allowedTools = ['Read', 'Glob', 'Grep'], maxTurns = 10, timeout = 900_000 } = {}) {
  return new Promise((resolve, reject) => {
    const args = [
      '--dangerously-skip-permissions',
      '--allowedTools', allowedTools.join(' '),
      '--max-turns', String(maxTurns),
    ];

    const child = spawn('claude', args, { cwd, env: buildEnv(), stdio: ['pipe', 'pipe', 'pipe'] });
    child.stdin.write(prompt);
    child.stdin.end();

    let stdout = '', stderr = '';
    child.stdout.on('data', d => stdout += d);
    child.stderr.on('data', d => stderr += d);

    const timer = setTimeout(() => { child.kill(); reject(new Error('Timeout')); }, timeout);
    child.on('close', () => { clearTimeout(timer); resolve(cleanOutput(stdout + stderr)); });
    child.on('error', err => { clearTimeout(timer); reject(err); });
  });
}

module.exports = { invokeModeA, invokeModeB };

// Quick demo
if (require.main === module) {
  const prompt = 'List the files in the current directory.';
  invokeModeB(prompt, { allowedTools: ['Glob'], maxTurns: 3 })
    .then(r => console.log(r))
    .catch(console.error);
}
