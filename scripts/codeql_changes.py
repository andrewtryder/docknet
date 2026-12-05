#!/usr/bin/env python3
"""Conservatively select CodeQL languages from an actual ancestor diff."""
import json
import os
import re
import subprocess
from pathlib import Path

LANGUAGES = ('swift', 'python', 'actions')
VERSION = r'\d+\.\d+\.\d+'
PATTERNS = {
    '.release-please-manifest.json': (rf'(?m)^(  "\.": ")({VERSION})("\s*)$', 1),
    'version.txt': (rf'\A()({VERSION})(\n)\Z', 1),
    'project.yml': (rf'(?m)^(        MARKETING_VERSION: )({VERSION})(\s*)$', 1),
    'DockNet.xcodeproj/project.pbxproj': (rf'(?m)^(\s*MARKETING_VERSION = )({VERSION})(; /\* x-release-please-version \*/)$', 2),
}


def git(*args):
    return subprocess.check_output(['git', *args], stderr=subprocess.DEVNULL)


def transition(path, base, head):
    try:
        contents = []
        for rev in (base, head):
            entry = git('ls-tree', rev, '--', path).split(b'\t', 1)[0].split()
            if entry[:2] != [b'100644', b'blob']:
                return None
            contents.append(git('show', f'{rev}:{path}').decode('utf-8'))
        pattern, expected = PATTERNS[path]
        if path == '.release-please-manifest.json':
            if any(set(json.loads(content)) != {'.'} for content in contents):
                return None
        normal = []
        versions = []
        for content in contents:
            found = re.findall(pattern, content)
            if len(found) != expected or len({v[1] for v in found}) != 1:
                return None
            versions.append(found[0][1])
            normal.append(re.sub(pattern, r'\g<1>VERSION\g<3>', content))
        if normal[0] != normal[1] or versions[0] == versions[1]:
            return None
        return tuple(versions)
    except (OSError, subprocess.CalledProcessError, UnicodeError, ValueError, TypeError):
        return None


def classify(event, base, head='HEAD'):
    all_languages = set(LANGUAGES)
    if event not in {'push', 'pull_request'} or not re.fullmatch(r'[0-9a-fA-F]{40}', base) or set(base) == {'0'}:
        return all_languages, 'manual or ambiguous comparison'
    try:
        git('merge-base', '--is-ancestor', base, head)
        raw = git('diff', '--no-renames', '--name-only', '-z', base, head, '--')
        paths = [os.fsdecode(p) for p in raw.split(b'\0') if p]
        if not paths:
            return all_languages, 'empty comparison'
        version_paths = set(paths) & PATTERNS.keys()
        if version_paths:
            if version_paths != PATTERNS.keys():
                return all_languages, 'incomplete release metadata'
            versions = [transition(p, base, head) for p in PATTERNS]
            if None in versions or len(set(versions)) != 1:
                return all_languages, 'invalid or inconsistent release metadata'
            old, new = versions[0]
            if tuple(map(int, new.split('.'))) <= tuple(map(int, old.split('.'))):
                return all_languages, 'release version did not increase'
        selected = set()
        for path in paths:
            if path in PATTERNS:
                continue
            # Mode changes and deleted files are ambiguous, including documentation.
            before = git('ls-tree', base, '--', path).split(b'\t', 1)[0].split()
            after = git('ls-tree', head, '--', path).split(b'\t', 1)[0].split()
            if not after or after[0] not in (b'100644', b'100755') or (before and before[0] != after[0]):
                return all_languages, 'deletion or mode change'
            if path in {'LICENSE', 'CHANGELOG.md'} or (path.endswith('.md') and ('/' not in path or path.startswith('docs/'))) or path.startswith('assets/'):
                continue
            if path.startswith(('DockNetTests/', 'DockNetUITests/')) and path.endswith('.swift'):
                continue
            if (path == 'scripts/release-ci-validation.py' or
                    (path.startswith('scripts/tests/') and path.endswith('.py') and 'codeql' not in path)):
                selected.add('python')
                continue
            return all_languages, f'build, security, or unknown change: {path}'
        return selected, f'{len(paths)} changed file(s)'
    except (OSError, subprocess.CalledProcessError):
        return all_languages, 'unavailable or divergent comparison'


def main():
    selected, reason = classify(os.environ.get('EVENT_NAME', ''), os.environ.get('BASE_SHA', ''))
    swift = str('swift' in selected).lower()
    interpreted = [language for language in LANGUAGES[1:] if language in selected]
    print(f'CodeQL: swift={swift} interpreted={interpreted} ({reason})')
    if os.environ.get('GITHUB_OUTPUT'):
        with Path(os.environ['GITHUB_OUTPUT']).open('a', encoding='utf-8') as out:
            print(f'swift={swift}\ninterpreted={json.dumps(interpreted, separators=(",", ":"))}', file=out)


if __name__ == '__main__':
    main()
