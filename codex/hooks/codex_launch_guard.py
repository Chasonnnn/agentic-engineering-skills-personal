#!/usr/bin/env python3
"""Claude Code PreToolUse hook (matcher Bash).

Blocks a detached Codex launch. A run started with nohup, setsid, disown or a
trailing `&` leaves the harness, so no completion notice arrives.

Blocks a Codex launch whose model is not in models.json. Skill docs and memory
files kept old model IDs after a pin changed, and agents dispatched them.
"""
import json
from pathlib import Path
import re
import shlex
import sys

CODEX = re.compile(r'codex_run\.py|\bcodex\s+exec\b')
# A lone `&` that is not part of `&&`, `>&`, `&>` or `|&`.
DETACH = re.compile(r'\b(?:nohup|setsid|disown)\b|(?<![&>|])&(?![&>])')
PINS = Path(__file__).resolve().parents[2] / 'models.json'
MESSAGE = (
    'Blocked: detached Codex launch. A detached run sends no completion notice. '
    'Call Bash with run_in_background: true and no nohup, setsid, disown or "&". '
    'Prefix the command with "caffeinate -s" on macOS. '
    'Confirm the start with Monitor: '
    '`until [ -s <out>/events.jsonl ] || [ -s <out>/stderr.txt ]; do sleep 2; done`. '
    'Never run sleep followed by a read.'
)


def blocked(command):
    return bool(CODEX.search(command) and DETACH.search(command))


def lanes():
    """A copy of this hook without the repository has no pin file; it then allows every model."""
    try:
        return json.loads(PINS.read_text())
    except (OSError, ValueError):
        return {}


def launch_models(command):
    """Models passed to a Codex launch. A quoted search pattern is one token, so a grep for a model ID passes."""
    try:
        lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        tokens = list(lexer)
    except ValueError:
        tokens = command.split()
    models, launching = [], False
    for index, token in enumerate(tokens):
        if set(token) <= set(';|&'):
            launching = False
        elif token.endswith('codex_run.py') or (token == 'exec' and index and tokens[index - 1].endswith('codex')):
            launching = True
        elif launching and token in ('--model', '-m') and index + 1 < len(tokens):
            models.append(tokens[index + 1])
        elif launching and token.startswith('--model='):
            models.append(token.split('=', 1)[1])
    return [model for model in models if not model.startswith('$')]


def unlisted_model(command):
    pins = lanes()
    listed = {lane['model'] for lane in pins.values()}
    for model in launch_models(command) if pins else []:
        if model not in listed:
            table = '; '.join(f'{name} = {lane["model"]} at {lane["effort"]}' for name, lane in pins.items())
            return (f'Blocked: Codex model "{model}" is not in {PINS}. Lanes: {table}. '
                    'Use a listed model. When the owner chooses a new model, change models.json first.')
    return None


def main():
    try:
        payload = json.load(sys.stdin)
    except ValueError:
        return 0
    command = (payload.get('tool_input') or {}).get('command') or ''
    if payload.get('tool_name') != 'Bash':
        return 0
    message = MESSAGE if blocked(command) else unlisted_model(command)
    if message:
        print(message, file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
