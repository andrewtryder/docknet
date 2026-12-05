#!/usr/bin/env python3
"""Require the release tag and all committed marketing versions to agree."""
import json
import re
import sys
from pathlib import Path


def verify(version):
    if not re.fullmatch(r'\d+\.\d+\.\d+', version):
        raise ValueError('invalid release version')
    manifest = json.loads(Path('.release-please-manifest.json').read_text())
    version_file = Path('version.txt').read_text()
    project = Path('project.yml').read_text()
    generated = Path('DockNet.xcodeproj/project.pbxproj').read_text()
    yaml_versions = re.findall(r'(?m)^        MARKETING_VERSION: (\d+\.\d+\.\d+)\s*$', project)
    xcode_versions = re.findall(r'(?m)^\s*MARKETING_VERSION = (\d+\.\d+\.\d+); /\* x-release-please-version \*/$', generated)
    if (manifest != {'.': version} or version_file != version + '\n' or
            yaml_versions != [version] or xcode_versions != [version, version]):
        raise ValueError('tag, manifest, version.txt, project.yml, and generated project versions must agree')


if __name__ == '__main__':
    try:
        verify(sys.argv[1])
        print(f'Release metadata agrees on {sys.argv[1]}')
    except (OSError, ValueError, IndexError) as exc:
        print(f'Invalid release metadata: {exc}', file=sys.stderr)
        sys.exit(1)
