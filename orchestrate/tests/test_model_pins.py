"""models.json is the one source for lane models and efforts. Each copy in a doc or a runner must match it."""
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[2]
PINS = json.loads((ROOT / 'models.json').read_text())
GEMINI = f'{PINS["gemini"]["model"]}#{PINS["gemini"]["effort"]}'
CODEX_ID = re.compile(r'gpt-[\d.]+-[a-z]+')
AGY_ID = re.compile(r'(?<![\w.])gemini-[\d.]+-[a-z]+(?:-[a-z]+)*')
ROWS = {'build': 'Codex build lane', 'design': 'Codex design lane', 'gemini': 'Gemini second opinion'}
GEMINI_ID = re.compile(r'cornell/nto\.gemini-[\w.-]+(?:#\w+)?')
TEXT = {'.md', '.py', '.js', '.ts', '.tsx', '.json', '.toml', '.yml'}
SKIPPED = {'.git', 'node_modules', 'tests', '__pycache__'}


def read(path):
    return (ROOT / path).read_text()


def sources():
    for path in ROOT.rglob('*'):
        if path.is_file() and path.suffix in TEXT and not SKIPPED & set(path.relative_to(ROOT).parts):
            yield path


class ModelPinTests(unittest.TestCase):
    def test_every_model_id_in_the_repository_is_a_pin(self):
        codex = {PINS['build']['model'], PINS['design']['model']}
        gemini = {PINS['gemini']['model'], GEMINI}
        for path in sources():
            text = path.read_text(errors='replace')
            for found in CODEX_ID.findall(text):
                self.assertIn(found, codex, f'{path.relative_to(ROOT)} names {found}')
            for found in AGY_ID.findall(text):
                self.assertEqual(found, PINS['agy']['model'], f'{path.relative_to(ROOT)} names {found}')
            for found in GEMINI_ID.findall(text):
                self.assertIn(found.rstrip('.-'), gemini, f'{path.relative_to(ROOT)} names {found}')

    def test_opencode_runner_default(self):
        default = re.search(r"^DEFAULT_MODEL = '([^']+)'", read('opencode/scripts/opencode_run.py'), re.M)
        self.assertEqual(default.group(1), GEMINI)

    def test_agy_runner_default_and_docs(self):
        default = re.search(r"^DEFAULT_MODEL = '([^']+)'", read('agy/scripts/agy_run.py'), re.M)
        self.assertEqual(default.group(1), PINS['agy']['model'])
        for path in ('README.md', 'agy/references/execution.md'):
            with self.subTest(path=path):
                self.assertIn(f'`{PINS["agy"]["model"]}`', read(path).replace('--model ', ''))

    def test_docs_state_the_gemini_pin(self):
        for path in ('README.md', 'opencode/references/execution.md'):
            with self.subTest(path=path):
                self.assertTrue(GEMINI in read(path), f'{path} does not name {GEMINI}')

    def test_orchestrate_table_rows(self):
        rows = [line for line in read('orchestrate/SKILL.md').splitlines() if line.startswith('|')]
        for name, title in ROWS.items():
            lane = PINS[name]
            with self.subTest(lane=name):
                row = [line for line in rows if line.startswith(f'| {title} |')]
                self.assertEqual(len(row), 1)
                self.assertIn(f'| `{lane["model"]}`', row[0])
                self.assertIn(f'| `{lane["effort"]}`', row[0])

    def test_codex_recipes_flags(self):
        recipes = read('orchestrate/references/codex-recipes.md')
        for name in ('build', 'design'):
            with self.subTest(lane=name):
                self.assertIn(f'--model {PINS[name]["model"]} --effort {PINS[name]["effort"]}', recipes)


if __name__ == '__main__':
    unittest.main()
