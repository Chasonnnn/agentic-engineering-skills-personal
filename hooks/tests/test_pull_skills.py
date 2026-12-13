"""pull_skills.sh keeps a checkout at origin and reports a pull that failed."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import unittest

HOOK = Path(__file__).resolve().parents[1] / 'pull_skills.sh'
ENV = {**os.environ, 'GIT_AUTHOR_NAME': 't', 'GIT_AUTHOR_EMAIL': 't@example.com',
       'GIT_COMMITTER_NAME': 't', 'GIT_COMMITTER_EMAIL': 't@example.com', 'GIT_CONFIG_GLOBAL': os.devnull}


def git(cwd, *args):
    done = subprocess.run(['git', '-C', str(cwd), *args], check=True, capture_output=True, text=True, env=ENV)
    return done.stdout.strip()


def hook(checkout, *args):
    command = ['sh', str(checkout / 'hooks' / 'pull_skills.sh'), *args]
    return subprocess.run(command, capture_output=True, text=True, env=ENV)


class PullSkillsTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        origin = self.root / 'origin.git'
        git(self.root, 'init', '-q', '--bare', '-b', 'main', str(origin))
        self.writer, self.checkout = self.root / 'writer', self.root / 'checkout'
        git(self.root, 'clone', '-q', str(origin), str(self.writer))
        (self.writer / 'hooks').mkdir()
        shutil.copy(HOOK, self.writer / 'hooks' / 'pull_skills.sh')
        self.push('first')
        git(self.root, 'clone', '-q', str(origin), str(self.checkout))
        self.state = self.checkout / '.git'

    def push(self, name):
        (self.writer / name).write_text(name)
        git(self.writer, 'checkout', '-q', '-B', 'main')
        git(self.writer, 'add', '-A')
        git(self.writer, 'commit', '-q', '-m', name)
        git(self.writer, 'push', '-q', 'origin', 'main')

    def at_origin(self):
        return git(self.checkout, 'rev-parse', 'HEAD') == git(self.writer, 'rev-parse', 'HEAD')

    def test_pull_brings_the_checkout_to_origin(self):
        self.push('second')
        self.assertEqual(hook(self.checkout, '--pull').returncode, 0)
        self.assertTrue(self.at_origin())
        self.assertFalse((self.state / 'skills-pull.failed').exists())

    def test_failed_pull_is_reported_at_each_start_until_a_pull_succeeds(self):
        (self.checkout / 'local').write_text('local')
        git(self.checkout, 'add', '-A')
        git(self.checkout, 'commit', '-q', '-m', 'local')
        self.push('second')
        hook(self.checkout, '--pull')
        self.assertFalse(self.at_origin())
        self.assertTrue((self.state / 'skills-pull.failed').read_text().strip())
        (self.state / 'skills-pull.stamp').touch()  # Inside the 10-minute window, so this start only reports.
        started = hook(self.checkout)
        self.assertEqual(started.returncode, 0)
        self.assertIn('pull failed', started.stdout)
        git(self.checkout, 'reset', '-q', '--hard', 'origin/main')
        hook(self.checkout, '--pull')
        self.assertFalse((self.state / 'skills-pull.failed').exists())
        self.assertEqual(hook(self.checkout).stdout, '')

    def test_start_pulls_in_the_background(self):
        self.push('second')
        started = hook(self.checkout)
        self.assertEqual((started.returncode, started.stdout), (0, ''))
        self.assertTrue((self.state / 'skills-pull.stamp').exists())
        deadline = time.time() + 20
        while not self.at_origin() and time.time() < deadline:
            time.sleep(0.2)
        self.assertTrue(self.at_origin())


if __name__ == '__main__':
    unittest.main()
