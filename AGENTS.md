# Working on DockNet

- Read `docs/ci.md` for the CI gate, test selection, and release safeguards.
- Run `make check-fast` for formatting, lint, and CI/release selection script tests. Use `make test-unit` or
  `make test-ui` for focused changes, and `make ci` for full validation when
  application, build, or shared code changes. UI tests drive the local desktop.
- The `*-fast` test targets use previously compiled products; run
  `make build-tests` again after changing sources, tests, or build configuration.
- `project.yml` is the source of truth for XcodeGen. After editing it, run
  `make regenerate-project` and include the generated project and scheme changes.
- Keep the release script's architecture, signature, DMG, and checksum checks.
  Release can reuse only full CI for the exact tagged commit; preserve its full
  validation fallback when CI is unavailable or partial.
- Unknown changed paths must continue to request full CI validation. Keep the
  required `Build & Test` gate present even for documentation-only changes.

- CodeQL selects languages from Git diffs; ambiguous changes must scan all languages.
  Preserve version consistency checks, semantic Swift extraction verification, the
  selection gate, and the scheduled and manual full scans. Python is CI tooling only.
