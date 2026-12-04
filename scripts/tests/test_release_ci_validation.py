import importlib.util
import io
import subprocess
import pathlib
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    "release_ci_validation", pathlib.Path(__file__).resolve().parents[1] / "release-ci-validation.py"
)
validation = importlib.util.module_from_spec(spec)
spec.loader.exec_module(validation)


def job(*steps, name="macOS validation", conclusion="success"):
    return {"name": name, "conclusion": conclusion,
            "steps": [{"name": step, "conclusion": "success"} for step in steps]}


class ReleaseCIValidationTests(unittest.TestCase):
    quality = ("Check formatting", "Lint Swift")
    combined = "Run unit and deterministic UI tests"
    separate = ("Run unit tests", "Run deterministic UI tests")
    sha = "a" * 40

    def test_accepts_combined_and_legacy_separate_suites(self):
        self.assertTrue(validation.full_validation([job(*self.quality, self.combined)]))
        self.assertTrue(validation.full_validation([job(*self.quality, *self.separate, name="Build & Test")]))

    def test_full_validation_job_proves_both_suites_without_step_metadata(self):
        self.assertTrue(validation.full_validation([job(name="Full test validation")]))
        self.assertFalse(validation.full_validation([job(name="Full test validation", conclusion="skipped")]))
        self.assertFalse(validation.full_validation([job(name="Full test validation", conclusion="failure")]))

    def test_rejects_partial_skipped_failed_or_wrong_jobs(self):
        self.assertFalse(validation.full_validation([job(*self.quality, self.separate[0])]))
        self.assertFalse(validation.full_validation([job(*self.quality, self.combined, conclusion="failure")]))
        self.assertFalse(validation.full_validation([job(*self.quality, self.combined, name="Other")]))
        self.assertFalse(validation.full_validation([job(self.combined)]))
        skipped = job(*self.quality, self.combined)
        skipped["steps"][-1]["conclusion"] = "skipped"
        self.assertFalse(validation.full_validation([skipped]))

    def test_accepts_only_matching_push_and_successful_run(self):
        good = {"headSha": self.sha, "headBranch": "main", "event": "push", "status": "completed",
                "conclusion": "success", "databaseId": 12, "attempt": 2}
        details = {"jobs": [job(*self.quality, self.combined)]}
        with patch.object(validation, "gh_json", side_effect=[[good], details]) as gh:
            self.assertEqual(validation.find_full_validation("owner/repo", self.sha), "12")
            self.assertIn("2", gh.call_args.args[0])
        for key, value in (("headSha", "b" * 40), ("headBranch", "other"), ("event", "pull_request"),
                           ("conclusion", "failure")):
            run = dict(good, **{key: value})
            with self.subTest(key=key), patch.object(validation, "gh_json", return_value=[run]):
                self.assertIsNone(validation.find_full_validation("owner/repo", self.sha, no_run_wait_seconds=0))

    def test_lookup_timeout_falls_back_to_full_validation(self):
        error = subprocess.TimeoutExpired("gh", 30)
        with patch.object(validation, "find_full_validation", side_effect=error), \
             patch("sys.argv", ["release-ci-validation.py", "--repo", "owner/repo", "--sha", self.sha]), \
             patch("sys.stdout", new_callable=io.StringIO) as stdout, \
             patch("sys.stderr", new_callable=io.StringIO):
            validation.main()
        self.assertEqual(stdout.getvalue(), "false\n")

    def test_pending_run_can_finish_and_be_reused(self):
        run = {"headSha": self.sha, "headBranch": "main", "event": "push", "status": "completed",
               "conclusion": "success", "databaseId": 12, "attempt": 1}
        details = {"jobs": [job(*self.quality, self.combined)]}
        with patch.object(validation, "gh_json", side_effect=[[dict(run, status="in_progress")], [run], details]), \
             patch.object(validation.time, "sleep"):
            self.assertEqual(validation.find_full_validation("owner/repo", self.sha), "12")

    def test_no_full_run_and_pending_timeout_require_local_validation(self):
        run = {"headSha": self.sha, "headBranch": "main", "event": "push", "status": "completed",
               "conclusion": "success", "databaseId": 12, "attempt": 1}
        with patch.object(validation, "gh_json", side_effect=[[run], {"jobs": [job(*self.quality)]}]):
            self.assertIsNone(validation.find_full_validation("owner/repo", self.sha))
        with patch.object(validation, "gh_json", return_value=[dict(run, status="in_progress")]):
            self.assertIsNone(validation.find_full_validation("owner/repo", self.sha, wait_seconds=0))
        with patch.object(validation, "gh_json", return_value=[]):
            self.assertIsNone(validation.find_full_validation("owner/repo", self.sha, no_run_wait_seconds=0))


if __name__ == "__main__":
    unittest.main()
