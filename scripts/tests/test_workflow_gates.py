"""Exercise the actual shell bodies used by CI and CodeQL selection gates."""
import os
from pathlib import Path
import subprocess
import textwrap
import unittest

ROOT = Path(__file__).resolve().parents[2]


def body(path, marker):
    text = (ROOT / path).read_text().split(marker, 1)[1]
    lines = text.splitlines()[1:]
    script = []
    for line in lines:
        if line and not line.startswith('          '):
            break
        script.append(line)
    return textwrap.dedent('\n'.join(script))


class WorkflowGateTests(unittest.TestCase):
    def test_codeql_gate(self):
        script = body('.github/workflows/codeql.yml', 'name: Verify selected analyses completed\n        run: |')
        cases = [
            (('success', 'true', '["python","actions"]', 'success', 'success'), True),
            (('success', 'false', '[]', 'skipped', 'skipped'), True),
            (('success', 'true', '[]', 'failure', 'skipped'), False),
            (('success', 'true', '[]', 'cancelled', 'skipped'), False),
            (('success', 'true', '[]', 'skipped', 'skipped'), False),
            (('success', 'false', '["python"]', 'skipped', 'skipped'), False),
            (('success', 'false', 'bad', 'skipped', 'success'), False),
            (('failure', 'false', '[]', 'skipped', 'skipped'), False),
        ]
        for values, expected in cases:
            env = dict(os.environ, **dict(zip(('CHANGES', 'SWIFT_REQUIRED', 'INTERPRETED_REQUIRED', 'SWIFT_RESULT', 'INTERPRETED_RESULT'), values)))
            with self.subTest(values=values):
                self.assertEqual(subprocess.run(['bash', '-c', script], env=env).returncode == 0, expected)

    def test_ci_gate(self):
        # The run block follows an env mapping in this job.
        workflow = (ROOT / '.github/workflows/build.yml').read_text()
        script = textwrap.dedent(workflow.rsplit('        run: |\n', 1)[1])
        cases = [
            (('success', 'success', 'true', 'true', 'true', 'true'), True),
            (('success', 'skipped', 'false', 'false', 'false', 'false'), True),
            (('success', 'skipped', '', 'false', 'false', 'false'), False),
            (('success', 'skipped', 'false', 'true', 'false', 'false'), False),
            (('success', 'skipped', 'true', 'true', 'true', 'false'), False),
            (('failure', 'skipped', 'false', 'false', 'false', 'false'), False),
        ]
        for values, expected in cases:
            env = dict(os.environ, **dict(zip(('CHANGES_RESULT', 'MACOS_RESULT', 'QUALITY', 'UNIT', 'UI', 'WORKFLOWS'), values)))
            with self.subTest(values=values):
                self.assertEqual(subprocess.run(['bash', '-c', script], env=env).returncode == 0, expected)


if __name__ == '__main__':
    unittest.main()
