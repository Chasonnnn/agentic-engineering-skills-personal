#!/usr/bin/env python3
"""Claude Code PreToolUse hook (matcher Bash).

Blocks a detached Codex launch. A run started with nohup, setsid, disown or a
trailing `&` leaves the harness, so no completion notice arrives.

Blocks a Codex launch whose model is not in models.json. Skill docs and memory
files kept old model IDs after a pin changed, and agents dispatched them.

Blocks a Codex launch that passes no model when the Codex config default is not
in models.json. The default moved to a new model on one machine and stayed on a
retired model on another, and no check reported either.
"""
import json
import os
from pathlib import Path
import re
import shlex
import sys

CODEX = re.compile(r'codex_run\.py|\bcodex\s+exec\b')
# A lone `&` that is not part of `&&`, `>&`, `&>` or `|&`.
DETACH = re.compile(r'\b(?:nohup|setsid|disown)\b|(?<![&>|])&(?![&>])')
PINS = Path(__file__).resolve().parents[2] / 'models.json'
CONFIG = Path(os.environ.get('CODEX_HOME') or Path.home() / '.codex') / 'config.toml'
DEFAULT = re.compile(r'^model\s*=\s*"([^"]+)"', re.M)
# What may precede the launch token in a segment that runs Codex: flags, assignments, wrappers, an interpreter.
RUNS = re.compile(r'-.*|\w+=.*|caffeinate|env|time|command|uv|run|python[\d.]*|codex')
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


def default_model():
    """The top-level model of the Codex config, which a launch with no --model runs."""
    try:
        top = CONFIG.read_text().split('\n[', 1)[0]
    except OSError:
        return None
    found = DEFAULT.search(top)
    return found.group(1) if found else None


def runs(before):
    """False when the segment only names the launcher, as in grep, git add or a unittest path."""
    return all(RUNS.fullmatch(token) or RUNS.fullmatch(token.rsplit('/', 1)[-1]) for token in before)


def launches(command):
    """Each Codex launch: the models it passes, and whether its segment runs Codex.

    A quoted search pattern is one token, so a grep for a model ID passes.
    """
    try:
        lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        tokens = list(lexer)
    except ValueError:
        tokens = command.split()
    found, models, start = [], None, 0
    for index, token in enumerate(tokens):
        if set(token) <= set(';|&'):
            models, start = None, index + 1
        elif token.endswith('codex_run.py') or (token == 'exec' and index and tokens[index - 1].endswith('codex')):
            models = []
            found.append((models, runs(tokens[start:index])))
        elif models is not None and token in ('--model', '-m') and index + 1 < len(tokens):
            models.append(tokens[index + 1])
        elif models is not None and token.startswith('--model='):
            models.append(token.split('=', 1)[1])
    return found


def unlisted_model(command):
    pins = lanes()
    if not pins:
        return None
    listed = {lane['model'] for lane in pins.values()}
    table = '; '.join(f'{name} = {lane["model"]} at {lane["effort"]}' for name, lane in pins.items())
    for models, running in launches(command):
        for model in models:
            if not model.startswith('$') and model not in listed:
                return (f'Blocked: Codex model "{model}" is not in {PINS}. Lanes: {table}. '
                        'Use a listed model. When the owner chooses a new model, change models.json first.')
        default = default_model() if running and not models else None
        if default and default not in listed:
            return (f'Blocked: this Codex launch passes no --model, so it runs the default "{default}" from {CONFIG}, '
                    f'which is not in {PINS}. Lanes: {table}. Pass a listed --model. '
                    'When the owner chose the new default, change models.json first.')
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
