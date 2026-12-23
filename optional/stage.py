#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Stage a separate XT2575-4 device tree with optional hardware components."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent


def edit(tree, name, settings):
    config = tree / name
    if config.resolve() != config or not config.is_file():
        raise SystemExit(f'Expected a regular {name}')
    with config.open('a') as stream:
        print('', *settings, sep=chr(10), file=stream)


def add_hardware(tree):
    # Support checkouts prepared before the controls became standard.
    if (tree / 'controls').exists():
        raise SystemExit('Hardware controls already prepared. Omit --hardware.')
    subprocess.run(['git', 'apply', ROOT.parent / 'controls.patch'], cwd=tree, check=True)
    shutil.copytree(ROOT.parent / 'hardware', tree / 'controls')


def add_dolby(tree, vendor, system_ext):
    partitions = {'vendor': vendor, 'system_ext': system_ext}
    addon = tree / 'atmos'
    shutil.copytree(ROOT / 'dolby/addon', addon)
    for row in (ROOT / 'dolby/stock.sha256').read_text().splitlines():
        digest, name = row.split()
        part, relative = name.split('/', 1)
        data = (partitions[part] / relative).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise SystemExit(f'Unexpected XT2575-4 input: {name}')
        target = addon / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    edit(tree, 'BoardConfig.mk', ['BOARD_VENDOR_SEPOLICY_DIRS += $(DEVICE_PATH)/atmos/sepolicy'])
    edit(tree, 'device.mk', [
        'PRODUCT_SOONG_NAMESPACES += device/lenovo/sycamore_row_5G/atmos',
        'PRODUCT_PACKAGES += daxService SycamoreAtmos libspatializerparamstorage32',
        'PRODUCT_PACKAGES += libswdap libswgamedap libswspatializer libdlbvol',
    ])


def stage(device, output, hardware, dolby):
    if output.exists() or output.is_symlink() or output.resolve().is_relative_to(device.resolve()):
        raise SystemExit('Choose a new directory outside the source device tree')
    with tempfile.TemporaryDirectory(dir=output.resolve().parent) as work:
        tree = Path(work) / 'device'
        shutil.copytree(device, tree, symlinks=True, ignore=shutil.ignore_patterns('.git'))
        if hardware:
            add_hardware(tree)
        if dolby:
            add_dolby(tree, *dolby)
        tree.rename(output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('device', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--hardware', action='store_true')
    parser.add_argument('--dolby', type=Path, nargs=2, metavar=('VENDOR', 'SYSTEM_EXT'))
    args = parser.parse_args()
    if not (args.hardware or args.dolby):
        parser.error('Select --hardware or --dolby or both')
    stage(**vars(args))
