import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HOOK = Path(__file__).resolve().parents[1] / 'hooks' / 'codex_launch_guard.py'
PINS = json.loads((Path(__file__).resolve().parents[2] / 'models.json').read_text())


def run(command, tool='Bash', background=None, config=None):
    """Runs the hook with an empty Codex home, so the machine's own config does not decide a test."""
    tool_input = {'command': command}
    if background is not None:
        tool_input['run_in_background'] = background
    payload = json.dumps({'tool_name': tool, 'tool_input': tool_input})
    with tempfile.TemporaryDirectory() as home:
        if config:
            Path(home, 'config.toml').write_text(config)
        return subprocess.run([sys.executable, str(HOOK)], input=payload, capture_output=True, text=True,
                              env={**os.environ, 'CODEX_HOME': home})


class GuardTests(unittest.TestCase):
    def test_blocks_detached_launches(self):
        for command in [
            'nohup caffeinate -i -s python3 codex_run.py --out /tmp/r > log 2>&1 &',
            'python codex_run.py --out r &',
            'python codex_run.py --out r & echo $!',
            'setsid python codex_run.py --out r',
            'python codex_run.py --out r & disown',
            'nohup codex exec - < prompt.txt > out.jsonl &',
        ]:
            with self.subTest(command=command):
                result = run(command)
                self.assertEqual(result.returncode, 2)
                self.assertIn('run_in_background: true', result.stderr)

    def test_blocks_detach_even_with_background_flag(self):
        self.assertEqual(run('nohup python codex_run.py --out r &', background=True).returncode, 2)

    def test_allows_tracked_and_unrelated_commands(self):
        for command, background in [
            ('caffeinate -s python codex_run.py --out r 2>&1 | tail -5', True),
            ('python codex_run.py --out r && cat r/result.json', None),
            ('python codex_run.py --out r >/dev/null 2>&1', None),
            ('python codex_run.py --out r &> log', None),
            ('nohup make test &', None),
            ('grep -n codex_run.py README.md', None),
        ]:
            with self.subTest(command=command):
                self.assertEqual(run(command, background=background).returncode, 0)

    def test_blocks_model_missing_from_pin_file(self):
        for command in [
            'caffeinate -s python codex_run.py --model gpt-6-astra --effort xhigh --out r',
            'python codex_run.py --out r --model=gpt-6.2-sol',
            'cd repo && codex exec -m gpt-6-astra - < prompt.txt',
        ]:
            with self.subTest(command=command):
                result = run(command, background=True)
                self.assertEqual(result.returncode, 2)
                self.assertIn('models.json', result.stderr)
                for lane in PINS.values():
                    self.assertIn(f'{lane["model"]} at {lane["effort"]}', result.stderr)

    def test_allows_listed_models_and_model_ids_outside_a_launch(self):
        commands = [f'python codex_run.py --model {lane["model"]} --effort {lane["effort"]} --out r'
                    for lane in PINS.values()]
        commands += [
            'python codex_run.py --model "$MODEL" --out r',
            'grep -rn "codex_run.py --model gpt-6-astra" memory',
            'python codex_run.py --out r && git log --grep gpt-6-astra -m 1',
            'python codex_run.py --out r; opencode run --model gpt-6-astra',
        ]
        for command in commands:
            with self.subTest(command=command):
                self.assertEqual(run(command, background=True).returncode, 0)

    def test_blocks_launch_without_model_when_config_default_is_not_a_pin(self):
        config = 'model = "gpt-6.2-sol"\nmodel_reasoning_effort = "high"\n'
        for command in [
            'caffeinate -s python3 codex_run.py --repo . --prompt p.md --out r',
            'cd repo && codex exec - < prompt.txt',
            '/usr/bin/python3 ~/.claude/skills/codex/scripts/codex_run.py --out r --effort high',
        ]:
            with self.subTest(command=command):
                result = run(command, background=True, config=config)
                self.assertEqual(result.returncode, 2)
                self.assertIn('gpt-6.2-sol', result.stderr)
                self.assertIn('config.toml', result.stderr)

    def test_config_default_check_allows_pins_explicit_models_and_mentions(self):
        listed = PINS['build']['model']
        stale = 'model = "gpt-6.2-sol"\n'
        for command, config in [
            ('python codex_run.py --out r', f'model = "{listed}"\n'),
            ('python codex_run.py --out r', f'model = "{listed}"\n\n[profiles.old]\nmodel = "gpt-6.2-sol"\n'),
            ('python codex_run.py --out r', 'approval_policy = "never"\n'),
            (f'python codex_run.py --model {listed} --out r', stale),
            ('python codex_run.py --model "$MODEL" --out r', stale),
            ('grep -n codex_run.py README.md', stale),
            ('git add codex/scripts/codex_run.py', stale),
            ('python3 -m unittest codex/tests/test_codex_run.py', stale),
            ('echo codex exec', stale),
        ]:
            with self.subTest(command=command, config=config):
                self.assertEqual(run(command, background=True, config=config).returncode, 0)

    def test_ignores_other_tools_and_bad_input(self):
        self.assertEqual(run('nohup python codex_run.py &', tool='Write').returncode, 0)
        result = subprocess.run([sys.executable, str(HOOK)], input='not json', capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)


if __name__ == '__main__':
    unittest.main()
