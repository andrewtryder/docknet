# CI and local validation

CI cancels superseded runs on the same branch or pull request. A Linux job checks
changed-file whitespace, validates workflow changes with pinned actionlint, and
selects validation; `Build & Test` is the stable required check. Configure branch protection to require **CI / Build & Test**
(the displayed name can vary with GitHub ruleset UI). Existing required checks
must be updated when introducing the gate.

Documentation, license, changelog, repository assets and Dependabot-only
changes skip macOS. Changes confined to `DockNetTests/` run unit tests; changes
confined to `DockNetUITests/` run deterministic UI tests. Other paths, including
application code, build configuration and workflows, run both suites. Renames
are treated as deletion plus addition; unknown paths default to full validation.
If the base commit is unavailable, full validation runs. Formatting and linting
run for every macOS validation. Full validation runs both suites in one test
operation, excluding the observational live-network UI test. Failed test result
bundles and available screenshots are uploaded for diagnosis. macOS jobs check
that they run on Apple Silicon, and Xcode 16.4 on macOS 15 is selected
explicitly; review this pin when updating runner images. The app and test
targets build arm64 only, and release packaging rejects Intel slices.

Run `make check-fast` for formatting, lint and CI/release selection script tests,
`make check` to add unit tests, and `make ci` for full local validation. `make build-tests` compiles both test
targets; `make test-unit-fast` and `make test-ui-fast` reuse those products.
Rebuild after any source, test or configuration change: the fast commands do
not detect stale compiled products. `make clean-tools` removes downloaded tools.
`make benchmark` reports local incremental build and test timings. `make release-check` runs full validation and
the release packaging checks, overwriting matching version artifacts in `dist/`.
The shared `DockNet`, `DockNetUnitTests`, and `DockNetUITests` schemes are
regenerated from `project.yml` with `make regenerate-project`.

Release resolves the tag to a commit before requesting a macOS runner. It reuses
CI only when a successful `main` push run for that exact SHA has a successful
`Full test validation` job (assigned only when formatting, linting, and both
suites run), or an older job with all four successful steps. This job-level
proof is usable even if GitHub omits step details. A pending run gets
up to 10 minutes to finish; if no qualifying result is available, the release
job runs all four checks on the tagged commit itself. A lookup failure also falls
back to full validation. The release job checks out the resolved SHA and checks
that the tag still points to it before publishing. Existing package, signature,
architecture and checksum checks remain in the release script. GitHub Actions
runs and their job details must remain available for CI reuse; expired or partial
runs simply trigger the fallback.

GitHub's default CodeQL setup currently scans Swift and Actions. The
[advanced workflow](../.github/workflows/codeql.yml) is present but its jobs
stay skipped until the repository variable `CODEQL_ADVANCED_ENABLED` is set to
`true`. Once activated, it scans Actions on Linux and builds the app explicitly
for Swift on macOS. Relevant source/configuration changes, weekly schedules,
and manual dispatch trigger it. The paths are conservative, so test-only
changes also trigger Swift analysis.

To switch without silently losing security coverage:

1. Merge the workflow with its activation variable unset, and confirm default
   CodeQL continues to scan. GitHub default setup blocks advanced uploads and
   can disable advanced workflows.
2. In repository settings, switch from default to advanced setup; enable the
   workflow if GitHub disabled it. Set `CODEQL_ADVANCED_ENABLED` to `true`,
   then immediately dispatch the workflow on the default branch.
3. Confirm both language jobs complete and their analyses appear in code scanning.
   Compare the Swift build and total execution times with previous default scans.
   If either fails, restore default setup and unset the variable until the
   advanced configuration works.

The setting change and hosted validation have not been performed. See [GitHub's
advanced setup instructions](https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/configure-code-scanning/configuring-advanced-setup-for-code-scanning).

A portable core is a separate architectural change. `NetworkInterfaceInfo`,
`WiredInterfaceState`, `EthernetHealthState`, `PhysicalTransport`, and
`NetworkSnapshot` currently import Foundation only. `NetworkStateMachine` also
imports Apple's `os` logging module, so extracting it needs a portable logging
boundary. System configuration, link speed detection, application lifecycle,
notifications and AppKit should remain in the macOS layer. The existing
`NetworkStateMachineTests` and `NetworkPhysicalTransportTests` are promising
first candidates for portable tests; `NetworkEdgeCaseTests` mixes core behavior
with notifications, link-speed detection and AppKit. Preserve test parity while
moving the pure cases and keep those integration cases on macOS. Linux
`swift test` becomes useful only after that boundary exists. No package or Linux
coverage is claimed by the current CI.

Quality-tool caching has not been enabled. On one local December 2026 run, the
checksum-verified cold download and install took 2.07 seconds, a warm version
check took 0.72 seconds, and the installed binaries occupied 41.1 MiB. These
are not hosted-runner cache timings; measure upload and restore costs there
before adding a cache, and preserve the installer checksum guarantees.

A single local clean-build comparison on December 3, 2026 used Xcode 27.2 on
this Mac. The original two test invocations took 130.14 seconds including
screenshot export; `make test-all` took 130.93 seconds including export. Both
passed. This one sequential comparison shows no measurable speedup; it is not a
hosted-runner benchmark, and the combined run followed the baseline with warmer
OS caches. The combined command still avoids a second test invocation. Recheck
hosted timings before attributing a performance gain to consolidation.
