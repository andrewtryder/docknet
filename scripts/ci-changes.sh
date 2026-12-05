#!/bin/bash
# Unknown paths deliberately run the full suite. Input is a NUL-delimited git diff.
set -euo pipefail
base="$1"
head="$2"
unit=false
ui=false
quality=false
workflows=false
if ! git cat-file -e "${base}^{commit}" 2>/dev/null || ! git cat-file -e "${head}^{commit}" 2>/dev/null || ! git merge-base --is-ancestor "$base" "$head"; then
    unit=true; ui=true; quality=true; workflows=true
else
    changes=$(mktemp)
    trap 'rm -f "$changes"' EXIT
    git diff --name-only --no-renames -z "$base" "$head" > "$changes"
    if [[ ! -s "$changes" ]]; then
        unit=true; ui=true; quality=true; workflows=true
    fi
    while IFS= read -r -d '' path; do
        case "$path" in
            README.md|AGENTS.md|CHANGELOG.md|LICENSE|docs/*|assets/*|.github/dependabot.yml) ;;
            .github/workflows/*|.github/codeql/*) unit=true; ui=true; quality=true; workflows=true ;;
            DockNetTests/*) unit=true; quality=true ;;
            DockNetUITests/*) ui=true; quality=true ;;
            *) unit=true; ui=true; quality=true ;;
        esac
    done < "$changes"
fi
printf 'unit=%s\nui=%s\nquality=%s\nworkflows=%s\n' "$unit" "$ui" "$quality" "$workflows" >> "$GITHUB_OUTPUT"
