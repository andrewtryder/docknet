import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('codeql_changes', ROOT / 'scripts/codeql_changes.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class CodeQLSelectionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.old_cwd = os.getcwd()
        self.addCleanup(os.chdir, self.old_cwd)
        os.chdir(self.temp.name)
        self.git('init', '-q')
        self.git('config', 'user.email', 'test@example.invalid')
        self.git('config', 'user.name', 'Test')
        self.git('config', 'commit.gpgsign', 'false')
        self.git('config', 'core.hooksPath', os.devnull)
        for name in module.PATTERNS:
            self.write(name, (ROOT / name).read_text())
        self.write('README.md', 'old\n')
        self.write('DockNetTests/test.swift', 'test\n')
        self.git('add', '.')
        self.git('commit', '-qm', 'base')
        self.base = self.git('rev-parse', 'HEAD')

    def git(self, *args):
        return subprocess.check_output(['git', *args], stderr=subprocess.DEVNULL).decode().strip()

    def write(self, name, data='changed\n'):
        path = Path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(data)

    def commit(self):
        self.git('add', '-A')
        self.git('commit', '-qm', 'change')
        return module.classify('push', self.base)[0]

    def release(self):
        old = json.loads(Path('.release-please-manifest.json').read_text())['.']
        major, minor, patch = map(int, old.split('.'))
        new = f'{major}.{minor}.{patch + 1}'
        for name in module.PATTERNS:
            self.write(name, Path(name).read_text().replace(old, new))
        return new

    def test_version_only(self):
        self.release()
        self.write('CHANGELOG.md')
        self.assertEqual(self.commit(), set())

    def test_inconsistent_and_mixed_release(self):
        new = self.release()
        self.write('project.yml', Path('project.yml').read_text().replace(new, '99.99.99'))
        self.assertEqual(self.commit(), set(module.LANGUAGES))

    def test_mixed_production(self):
        self.release()
        self.write('DockNet/App/new.swift')
        self.assertEqual(self.commit(), set(module.LANGUAGES))

    def test_incomplete_metadata_and_unrelated_project_changes(self):
        self.release()
        self.git('checkout', '--', 'project.yml')
        self.assertEqual(self.commit(), set(module.LANGUAGES))
        self.git('reset', '--hard', self.base)
        self.release()
        project = Path('project.yml')
        project.write_text(project.read_text().replace('ARCHS: arm64', 'ARCHS: x86_64', 1))
        self.assertEqual(self.commit(), set(module.LANGUAGES))

    def test_release_metadata_mode_change(self):
        for name in ('project.yml', 'version.txt'):
            with self.subTest(path=name):
                self.git('reset', '--hard', self.base)
                self.release()
                Path(name).chmod(0o755)
                self.assertEqual(self.commit(), set(module.LANGUAGES))

    def test_version_file_must_match_exactly(self):
        self.release()
        Path('version.txt').write_text('99.99.99\n')
        self.assertEqual(self.commit(), set(module.LANGUAGES))
        self.git('reset', '--hard', self.base)
        self.release()
        with Path('version.txt').open('a') as version_file:
            version_file.write('unexpected\n')
        self.assertEqual(self.commit(), set(module.LANGUAGES))

    def test_downgrade_requires_full_analysis(self):
        old = json.loads(Path('.release-please-manifest.json').read_text())['.']
        for name in module.PATTERNS:
            self.write(name, Path(name).read_text().replace(old, '0.0.0'))
        self.assertEqual(self.commit(), set(module.LANGUAGES))

    def test_paths(self):
        cases = [('README.md', set()), ('DockNetTests/new.swift', set()),
                 ('DockNetUITests/new.swift', set()), ('scripts/release-ci-validation.py', {'python'}),
                 ('scripts/new.py', set(module.LANGUAGES)),
                 ('DockNet/new.swift', set(module.LANGUAGES)),
                 ('project-extra.yml', set(module.LANGUAGES)),
                 ('.github/workflows/new.yml', set(module.LANGUAGES)),
                 ('.github/codeql/new.ql', set(module.LANGUAGES)),
                 ('unknown', set(module.LANGUAGES))]
        for path, expected in cases:
            with self.subTest(path=path):
                self.git('reset', '--hard', self.base)
                self.git('clean', '-fdq')
                self.write(path)
                self.assertEqual(self.commit(), expected)

    def test_deleted_renamed_and_mode_changes(self):
        for mode in ('deleted', 'renamed', 'mode'):
            with self.subTest(mode=mode):
                self.git('reset', '--hard', self.base)
                self.git('clean', '-fdq')
                if mode == 'deleted':
                    Path('README.md').unlink()
                elif mode == 'renamed':
                    self.git('mv', 'README.md', 'renamed.md')
                else:
                    Path('README.md').chmod(0o755)
                self.assertEqual(self.commit(), set(module.LANGUAGES))

    def test_empty_missing_divergent_and_manual(self):
        self.assertEqual(module.classify('push', self.base)[0], set(module.LANGUAGES))
        self.assertEqual(module.classify('push', '0' * 40)[0], set(module.LANGUAGES))
        self.assertEqual(module.classify('workflow_dispatch', self.base)[0], set(module.LANGUAGES))
        self.write('README.md', 'branch one\n')
        self.commit()
        other = self.git('rev-parse', 'HEAD')
        self.git('reset', '--hard', self.base)
        self.write('README.md', 'branch two\n')
        self.commit()
        self.assertEqual(module.classify('push', other)[0], set(module.LANGUAGES))


if __name__ == '__main__':
    unittest.main()
