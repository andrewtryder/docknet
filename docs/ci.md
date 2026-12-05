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
that the tag still points to it before publishing. It verifies that the tag,
manifest, `version.txt`, XcodeGen input and generated project versions agree before packaging.
Existing package, signature,
architecture and checksum checks remain in the release script. GitHub Actions
runs and their job details must remain available for CI reuse; expired or partial
runs simply trigger the fallback.

The [advanced CodeQL workflow](../.github/workflows/codeql.yml) first classifies
actual ancestor diffs on Linux. Documentation and Swift test-only changes skip
production analysis; Known Python release tooling and regression tests select Python; unknown scripts select all. The app
scheme builds the `DockNet` target, while tests are built only for the test
action. Build, dependency, security, workflow and unknown changes select Swift,
Python and Actions; missing or divergent history, empty diffs, deletions and
mode changes select all. Manual and weekly scans select all languages. Runs do
not cancel one another, protecting pending production and scheduled scans.

Release metadata skips Swift only if the manifest, `version.txt`, `project.yml` and both
project version fields make the same exact version transition, have regular
file modes, and contain no other changes. This is independent of release CI
reuse: metadata-only CI is never proof of full validation. Python is development
infrastructure and is not an app runtime dependency. The production app scheme
intentionally excludes test targets; the extraction report counts those files
separately. The Swift job verifies every tracked production Swift file in the
source archive and in the semantic database, and checks per-file compiler errors.
The selection gate rejects missing, failed, canceled and unexpectedly skipped
selected jobs; an unset `CODEQL_ADVANCED_ENABLED` fails the classifier explicitly.
`CI / Build & Test` remains the required check; CodeQL is not a new branch rule.

The Swift build uses Xcode 16.4 on `macos-15`, arm64, a fresh derived-data
folder, disabled signing and disabled compiler caching. GitHub recommends these
tracing settings for Swift; review [GitHub's Swift guidance](https://docs.github.com/en/code-security/tutorials/customize-code-scanning/prepare-code-for-analysis)
when updating CodeQL or Xcode. The app remains macOS 13 compatible. If coverage
fails, inspect the database query, archive and instrumented build log before
changing production source lists. Retry failed runs after correcting the cause.

Previously, [run 47257807289](https://github.com/andrewtryder/docknet/actions/runs/47257807289)
took 12m 52s for Swift, including 11m 9s instrumented compilation, after about
21m waiting for a runner. This is one observation, not a controlled benchmark.
Skipping both release PR and merge scans could avoid about 25m 44s of macOS
execution per qualifying release based on that single run; actual savings and
queue times vary.

In the first hosted selective-workflow [PR run](https://github.com/andrewtryder/docknet/actions/runs/47461711657),
Swift took 17m 18s, including 15m 13s instrumented build and 1m 5s in the
analysis step; the job started about 10s after the workflow. The database
contained extracted code for all 29 production files and no production compiler
errors; all nine test files were intentionally excluded. The Swift compiler
targeted `arm64-apple-macos13.0`. These are single-run observations, not a
controlled speed comparison. Temporary hosted documentation and exact-version
PRs both skipped Swift; a Python-only PR ran Python and skipped Swift.

For rollback, restore the prior workflow and confirm all language analyses upload.
If reverting to default CodeQL instead, an administrator must configure it and
verify its uploads before disabling advanced setup; do not change security
settings or required checks as part of routine recovery. See [GitHub's advanced
setup instructions](https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/configure-code-scanning/configuring-advanced-setup-for-code-scanning).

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
