#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare the Android checkout with the pinned XT2575-4 project revisions."""
import argparse
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parent


def projects(filename):
    result = {}
    for project in ET.parse(ROOT / filename).findall('project'):
        name = project.attrib['name']
        path = project.get('path', name)
        revision = project.attrib['revision']
        if path in result or Path(path).is_absolute() or '..' in Path(path).parts:
            raise ValueError(f'Invalid or duplicate project path: {path}')
        if not re.fullmatch('[0-9a-f]{40}', revision):
            raise ValueError(f'Unpinned revision for {path}')
        result[path] = (name, revision)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifests-only', action='store_true', help='Skip local Git checkouts')
    args = parser.parse_args()
    locked = projects('manifest.xml')
    for path, source in projects('xt2575-4.xml').items():
        if locked.get(path) != source:
            parser.error(f'Device manifest disagrees with manifest.xml for {path}')
    print(f'{len(locked)} pinned projects')
    if args.manifests_only:
        return
    if not Path('.repo').is_dir():
        parser.error('Run from the Android checkout root after repo sync')
    errors = 0
    for path, (_, revision) in locked.items():
        if not (Path(path) / '.git').exists():
            print(f'Missing project: {path}')
            errors += 1
            continue
        head = subprocess.check_output(['git', '-C', path, 'rev-parse', 'HEAD'], text=True).strip()
        if head != revision:
            print(f'{path} expected {revision}, found {head}')
            errors += 1
    if errors:
        raise SystemExit(f'{errors} mismatched or missing projects')
    print('All project HEAD revisions match the snapshot')


if __name__ == '__main__':
    main()
