import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "ci-changes.sh"


class ChangeSelectionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.git("init", "-q")
        self.git("config", "user.email", "ci@example.invalid")
        self.git("config", "user.name", "CI Test")
        self.git("config", "commit.gpgsign", "false")
        self.git("config", "core.hooksPath", os.devnull)
        self.write("README.md", "base\n")
        self.write("DockNetTests/old.swift", "shared content\n")
        self.git("add", ".")
        self.git("commit", "-qm", "base")
        self.base = self.git("rev-parse", "HEAD")

    def git(self, *args):
        result = subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True, text=True)
        return result.stdout.strip()

    def write(self, path, content="changed\n"):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "change")
        return self.git("rev-parse", "HEAD")

    def selection(self, base, head):
        output = self.root / ".selection-output"
        output.write_text("")
        env = dict(os.environ, GITHUB_OUTPUT=str(output))
        subprocess.run([str(SCRIPT), base, head], cwd=self.root, env=env, check=True)
        return dict(line.split("=", 1) for line in output.read_text().splitlines())

    def assert_selection(self, changes, expected):
        for path in changes:
            self.write(path)
        actual = self.selection(self.base, self.commit())
        self.assertEqual(actual, dict(zip(("unit", "ui", "quality", "workflows"), expected)))

    def test_documentation_only_skips_macos(self):
        self.assert_selection(["README.md", "AGENTS.md", "docs/notes.md", "assets/image.png"],
                              ("false", "false", "false", "false"))

    def test_unit_and_ui_changes_select_their_suites(self):
        cases = [(["DockNetTests/new.swift"], ("true", "false", "true", "false")),
                 (["DockNetUITests/new.swift"], ("false", "true", "true", "false")),
                 (["DockNetTests/new.swift", "DockNetUITests/new.swift"], ("true", "true", "true", "false"))]
        for paths, expected in cases:
            with self.subTest(paths=paths):
                self.git("reset", "--hard", self.base)
                self.git("clean", "-fdq")
                self.assert_selection(paths, expected)

    def test_application_unknown_and_workflow_paths_default_safely(self):
        cases = [("DockNet/new.swift", ("true", "true", "true", "false")),
                 ("unknown\nfile", ("true", "true", "true", "false")),
                 (".github/workflows/new.yml", ("true", "true", "true", "true")),
                 (".github/codeql/advanced-workflow.yml", ("true", "true", "true", "true"))]
        for path, expected in cases:
            with self.subTest(path=path):
                self.git("reset", "--hard", self.base)
                self.git("clean", "-fdq")
                self.assert_selection([path], expected)

    def test_renamed_unit_test_to_documentation_still_runs_unit_tests(self):
        (self.root / "docs").mkdir()
        self.git("mv", "DockNetTests/old.swift", "docs/old.swift")
        selected = self.selection(self.base, self.commit())
        self.assertEqual(selected, {"unit": "true", "ui": "false", "quality": "true", "workflows": "false"})

    def test_missing_base_or_head_runs_everything(self):
        expected = {"unit": "true", "ui": "true", "quality": "true", "workflows": "true"}
        self.assertEqual(self.selection("0" * 40, self.base), expected)
        self.assertEqual(self.selection(self.base, "0" * 40), expected)

    def test_empty_and_divergent_histories_run_everything(self):
        expected = {"unit": "true", "ui": "true", "quality": "true", "workflows": "true"}
        self.assertEqual(self.selection(self.base, self.base), expected)
        self.write("README.md", "first\n")
        other = self.commit()
        self.git("reset", "--hard", self.base)
        self.write("README.md", "second\n")
        self.assertEqual(self.selection(other, self.commit()), expected)


if __name__ == "__main__":
    unittest.main()
