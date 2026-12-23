#!/usr/bin/env python3
"""Check a private target-files archive before testing on hardware."""
import argparse
import hashlib
from pathlib import Path
import re
import subprocess
import tempfile
from xml.etree import ElementTree as ET
from zipfile import ZipFile


def certificate(archive, member, directory, apksigner):
    apk = directory / Path(member).name
    apk.write_bytes(archive.read(member))
    result = subprocess.check_output([apksigner, 'verify', '--print-certs', apk], text=True)
    certs = set(re.findall(r'certificate SHA-256 digest: ([a-fA-F0-9]{64})', result))
    if len(certs) != 1:
        raise SystemExit(f'Expected a single signer for {member}')
    return certs.pop()


def verify_service(archive):
    service = 'vendor.dolby.hardware.dms@2.0-service'
    if not archive.read('VENDOR/bin/hw/' + service).startswith(b'\x7fELF'):
        raise ValueError('Missing DMS executable')
    rc = archive.read(f'VENDOR/etc/init/{service}.rc').decode().splitlines()
    commands = [line.split() for line in rc]
    for command in (f'service dms-hal-2-0 /vendor/bin/hw/{service}',
                    'mkdir /data/vendor/dolby 0770 media media'):
        if command.split() not in commands:
            raise ValueError(f'Missing init command {command}')
    manifest = ET.fromstring(archive.read('VENDOR/etc/vintf/manifest/vendor.dolby.hardware.dms.xml'))
    hal = manifest.find("hal[@format='hidl'][name='vendor.dolby.hardware.dms']")
    if (hal is None or hal.findtext('transport') != 'hwbinder' or hal.findtext('version') != '2.0'
            or hal.find("interface[name='IDms'][instance='default']") is None):
        raise ValueError('Expected DMS 2.0 on HwBinder')
    effects = ET.fromstring(archive.read('VENDOR/etc/audio_effects.xml'))
    libraries = {node.get('name'): node.get('path') for node in effects.iterfind('.//{*}library')}
    for name, library in [('dap', 'swdap'), ('dvl', 'dlbvol'), ('spatializer', 'swspatializer'),
                          ('gamedap', 'swgamedap')]:
        if libraries.get(name) != f'lib{library}.so':
            raise ValueError(f'Unexpected effect library for {name}')


def verify(archive, directory, apksigner):
    verify_service(archive)
    manifest = Path(__file__).with_name('stock.sha256')
    for row in manifest.read_text().splitlines():
        digest, path = row.split()
        partition, name = path.split('/', 1)
        # The platform signer changes the APK. Its certificate is checked below.
        if name.endswith('.apk'):
            continue
        content = archive.read(f'{partition.upper()}/{name}')
        if hashlib.sha256(content).hexdigest() != digest:
            raise SystemExit(f'Stock input mismatch: {name}')
    platform = certificate(archive, 'SYSTEM/framework/framework-res.apk', directory, apksigner)
    for apk in ('priv-app/daxService/daxService.apk', 'app/SycamoreAtmos/SycamoreAtmos.apk'):
        if certificate(archive, 'SYSTEM_EXT/' + apk, directory, apksigner) != platform:
            raise SystemExit(f'Platform certificate mismatch: {apk}')
    for name, tokens in {
        'vendor_file_contexts': ['hal_dms_default_exec', 'vendor_dolby_data_file'],
        'vendor_hwservice_contexts': ['vendor.dolby.hardware.dms::IDms'],
        'vendor_sepolicy.cil': ['(typetransition init_202604 hal_dms_default_exec process hal_dms_default)',
                                '(allow hal_dms_client hal_dms_hwservice (hwservice_manager (find)))'],
    }.items():
        policy = archive.read('VENDOR/etc/selinux/' + name).decode()
        if name == 'vendor_sepolicy.cil':
            clients = re.findall(r'[(]typeattributeset hal_dms_client [(]([^)]*)[)]', policy)
            if not any('platform_app_36_202604' in group.split() for group in clients):
                raise ValueError('DAX target SDK 36 client missing from DMS policy')
        for token in tokens:
            if token not in policy:
                raise SystemExit(f'Missing {token} in {name}')
    print('Stock libraries, permissions, platform signatures and DMS policy entries verified')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target', type=Path)
    parser.add_argument('--apksigner', default='apksigner')
    args = parser.parse_args()
    with ZipFile(args.target) as archive, tempfile.TemporaryDirectory() as directory:
        verify(archive, Path(directory), args.apksigner)
