#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Re-extract XT2575-4 vendor files from a LineageOS device, dump or target-files ZIP."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
from zipfile import ZipFile


DEVICE = Path('device/lenovo/sycamore_row_5G')
VENDOR = Path('vendor/lenovo/sycamore_row_5G')
EXPECTED = '48a718640fdedfd2738e2758269f742e1048af27e83cae9e08d2cac39e8532a6'


def vendor_paths():
    # Only materialize the installed paths declared by the pinned device tree.
    paths = (DEVICE / 'proprietary-files.txt').read_text().splitlines()
    for line in paths:
        if not line.strip() or line.startswith('#'):
            continue
        path = Path(line.split(';', 1)[0].split(':')[-1])
        if not path.is_relative_to('vendor') or '..' in path.parts:
            raise ValueError(f'Unexpected vendor path: {path}')
        yield path


def unpack_vendor(archive, dump):
    for path in vendor_paths():
        source = 'VENDOR/' + path.relative_to('vendor').as_posix()
        dest = dump / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        with archive.open(source) as src, dest.open('xb') as output:
            shutil.copyfileobj(src, output)


def read_device(serial, dump):
    paths = set(vendor_paths())
    manifest = ''.join(f'{path}\n' for path in sorted(paths)).encode()
    command = ['adb', '-s', serial, 'shell', '-T',
               "su -c 'tar -cf - -C / --no-recursion -T -'"]
    archive = dump.parent / 'vendor.tar'
    with archive.open('xb') as stream:
        subprocess.run(command, input=manifest, stdout=stream, check=True)
    with tarfile.open(archive, 'r:') as tar:
        for entry in tar:
            path = Path(entry.name)
            if not entry.isfile() or path not in paths:
                raise ValueError(f'Unexpected vendor entry: {entry.name}')
            paths.remove(path)
            dest = dump / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            with tar.extractfile(entry) as src, dest.open('xb') as output:
                shutil.copyfileobj(src, output)
    if paths:
        raise ValueError(f'Missing vendor files: {len(paths)}')
    archive.unlink()


def verify(root):
    digest = sha256()
    for path in sorted(root.rglob('*')):
        if path.is_symlink():
            raise ValueError(f'Unexpected symlink: {path}')
        if not path.is_file():
            continue
        digest.update(path.relative_to(root).as_posix().encode() + b'\0')
        if path.suffix != '.apk':
            digest.update(sha256(path.read_bytes()).digest())
            continue
        # The build re-signs four resource-only overlays. Reject any extra payload.
        resources = ['AndroidManifest.xml', 'resources.arsc']
        signatures = ['META-INF/CERT.SF', 'META-INF/CERT.RSA', 'META-INF/MANIFEST.MF']
        with ZipFile(path) as apk:
            entries = sorted(apk.namelist())
            if entries not in (sorted(resources), sorted(resources + signatures)):
                raise ValueError(f'Unexpected overlay entries: {path.name}')
            for name in resources:
                digest.update(sha256(apk.read(name)).digest())
    if digest.hexdigest() != EXPECTED:
        raise ValueError('Vendor tree differs from the XT2575-4 reference')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', help='adb, adb-su, dump directory containing vendor/, or target-files ZIP')
    parser.add_argument('--serial', help='USB serial for adb-su')
    parser.add_argument('output', type=Path, help='New directory for the verified vendor tree')
    args = parser.parse_args()
    if (args.source == 'adb-su') != bool(args.serial):
        parser.error('Use --serial only and always with adb-su')
    if args.output.exists() or args.output.is_symlink():
        parser.error('Choose a new output directory')
    with TemporaryDirectory(dir=args.output.parent) as temp:
        work = Path(temp).resolve()
        tree = work / DEVICE
        tree.mkdir(parents=True)
        for name in ('extract-files.py', 'proprietary-files.txt'):
            shutil.copyfile(DEVICE / name, tree / name)
        tools = work / 'tools/extract-utils'
        shutil.copytree('tools/extract-utils/extract_utils', tools / 'extract_utils')
        (work / 'prebuilts').symlink_to(Path('prebuilts').resolve())
        source = args.source
        if source == 'adb-su':
            source = work / 'dump'
            read_device(args.serial, source)
        elif source != 'adb':
            source = Path(source).resolve(strict=True)
            if source.is_file():
                with ZipFile(source) as archive:
                    source = work / 'dump'
                    unpack_vendor(archive, source)
        subprocess.run([sys.executable, tree / 'extract-files.py', source], cwd=work,
                       env=dict(os.environ, PYTHONPATH=str(tools)), check=True)
        verify(work / VENDOR)
        (work / VENDOR).rename(args.output)
    print('XT2575-4 vendor extraction verified:', args.output)


if __name__ == '__main__':
    main()
