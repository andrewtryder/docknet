#!/usr/bin/env python3
"""Find completed, full CI validation of a release commit.

A missing, partial, or unavailable run is not an error: the release job must
then run validation itself. Only a full successful run allows test reuse.
"""
import argparse
import json
import subprocess
import sys
import time


def full_validation(jobs):
    for job in jobs:
        if job.get("conclusion") != "success":
            continue
        # This job name is assigned only when CI selects and runs both suites.
        # It remains available even when GitHub omits individual step details.
        if job.get("name") == "Full test validation":
            return True
        if job.get("name") not in ("macOS validation", "Build & Test"):
            continue
        steps = {step.get("name"): step.get("conclusion") for step in job.get("steps", [])}
        quality = all(steps.get(name) == "success" for name in ("Check formatting", "Lint Swift"))
        combined = steps.get("Run unit and deterministic UI tests") == "success"
        separate = all(steps.get(name) == "success" for name in ("Run unit tests", "Run deterministic UI tests"))
        if quality and (combined or separate):
            return True
    return False


def gh_json(args):
    result = subprocess.run(["gh", *args], capture_output=True, text=True, check=True, timeout=30)
    return json.loads(result.stdout)


def find_full_validation(repo, sha, wait_seconds=600, no_run_wait_seconds=30, interval=20):
    start = time.monotonic()
    while True:
        runs = gh_json([
            "run", "list", "--repo", repo, "--workflow", "build.yml", "--branch", "main",
            "--commit", sha, "--event", "push", "--limit", "100", "--json",
            "databaseId,attempt,status,conclusion,headSha,headBranch,event",
        ])
        pending = False
        for run in runs:
            if run.get("headSha") != sha or run.get("headBranch") != "main" or run.get("event") != "push":
                continue
            if run.get("status") != "completed":
                pending = True
                continue
            if run.get("conclusion") != "success":
                continue
            details = gh_json([
                "run", "view", str(run["databaseId"]), "--repo", repo,
                "--attempt", str(run["attempt"]), "--json", "jobs",
            ])
            if full_validation(details.get("jobs", [])):
                return str(run["databaseId"])
        elapsed = time.monotonic() - start
        limit = wait_seconds if pending else (no_run_wait_seconds if not runs else 0)
        if elapsed >= limit:
            return None
        time.sleep(min(interval, limit - elapsed))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", required=True)
    parser.add_argument("--sha", required=True)
    args = parser.parse_args()
    try:
        run_id = find_full_validation(args.repo, args.sha)
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print(f"CI lookup unavailable; full release validation is required: {exc}", file=sys.stderr)
        run_id = None
    if run_id:
        print(f"Full CI validation found for {args.sha}: run {run_id}", file=sys.stderr)
    else:
        print(f"No reusable full CI validation for {args.sha}; release validation is required.", file=sys.stderr)
    print("true" if run_id else "false")


if __name__ == "__main__":
    main()

# Temporary selection validation.
