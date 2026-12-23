#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check XT2575-4 hardware integration in target-files."""
import argparse
from io import BytesIO
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import ZipFile


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def verify(archive, aapt2):
    layout = archive.read('VENDOR/usr/keylayout/hall_irq.kl').decode()
    keys = [line.split() for line in layout.splitlines() if line.strip() and not line.startswith('#')]
    require(keys == [['key', '750', 'SLEEP'], ['key', '751', 'WAKEUP']], 'Unexpected cover keys')
    voice = ET.fromstring(archive.read('VENDOR/etc/permissions/com.mediatek.hardware.vow_dsp.xml'))
    require(voice.find("feature[@name='com.mediatek.hardware.vow_dsp.riscv']") is not None,
            'Missing MediaTek VOW DSP capability')
    removed = ('battery', 'display', 'misc', 'performance', 'touchscreen', 'usb')
    prefixes = tuple(f'vendor.lenovo.hardware.{kind}' for kind in removed)
    for name in archive.namelist():
        if name.startswith('VENDOR/') and name.rsplit('/', 1)[-1].startswith(prefixes):
            raise SystemExit(f'Obsolete vendor component installed: {name}')
    require('VENDOR/lib64/hw/mtkgeofence.default.so' not in archive.namelist(),
            'Geofence plugin installed without /dev/aol_geofence')
    rc = archive.read('VENDOR/etc/init/hw/init.mt8755.rc').decode()
    require('ro.boot.fingerprint' not in rc and 'min_free_kbytes' not in rc,
            'Stock fingerprint or memory reserve override present')
    touch = archive.read('VENDOR/etc/init/touch.rc').decode().splitlines()
    for node in ('gesture_control', 'panel_direction', 'support_pen'):
        require(f'    chown system system /proc/{node}' in touch, f'Missing owner for {node}')
    policy = archive.read('VENDOR/etc/selinux/vendor_sepolicy.cil').decode()
    for rule in (r'\(allow system_server(?:_\d+)? securityfs(?:_\d+)? \(file \([^)]*\bwrite\b',
                 r'\(allow fuelgauged_nvram block_device(?:_\d+)? \(dir \([^)]*\bsearch\b'):
        require(re.search(rule, policy), f'Missing cleanup rule {rule}')
    require('(allow thermal_core vendor_sysfs_thermal_calibration (file (read getattr open)))' in policy,
            'Missing read-only thermal calibration access')
    for kind, interface, version in [('health', 'IChargingControl', '2'), ('touch', 'IStylusMode', '1')]:
        name = f'vendor.lineage.{kind}'
        service = f'{name}-service.sycamore'
        binary = f'bin/hw/{service}'
        require(archive.read(f'VENDOR/{binary}').startswith(bytes.fromhex('7f454c46')), service)
        rc = archive.read(f'VENDOR/etc/init/{kind}.rc').decode()
        require(f'service vendor.sycamore_{kind} /vendor/{binary}' in rc, service)
        require(f'interface aidl {name}.{interface}/default' in rc, interface)
        manifest = ET.fromstring(archive.read(f'VENDOR/etc/vintf/manifest/{kind}.xml'))
        hal = manifest.find('hal')
        require(hal is not None and hal.get('format') == 'aidl' and hal.findtext('name') == name
                and hal.findtext('version', '1') == version and hal.findtext('fqname') == f'{interface}/default',
                f'Unexpected VINTF declaration for {name}')
    for node, label in [('battery/protection_setting', 'vendor_sysfs_mm8013_limit'),
                        ('battery/protection_setting_eu', 'sysfs_batteryinfo'),
                        ('11c10000.efuse/mtk-devinfo0/nvmem', 'vendor_sysfs_thermal_calibration'),
                        ('/support_pen', 'vendor_proc_himax_pen'),
                        ('/panel_direction', 'vendor_proc_himax_direction'),
                        ('/gesture_control', 'vendor_proc_himax_wake')]:
        require(any('genfscon' in line and f'{node}"' in line and f' {label} ' in line
                    for line in policy.splitlines()),
                f'Missing driver label for {node}')
    with ZipFile(BytesIO(archive.read('SYSTEM/framework/sycamore-panel.jar'))) as jar:
        require(b'Lorg/lineageos/sycamore/PanelService;' in jar.read('classes.dex'),
                'Panel service missing')
    classpath = archive.read('SYSTEM/etc/classpaths/systemserverclasspath.pb')
    require(b'/system/framework/sycamore-panel.jar' in classpath, 'Panel classpath entry missing')
    with TemporaryDirectory() as directory:
        apk = Path(directory) / 'FrameworksResOverlaySycamore.apk'
        apk.write_bytes(archive.read('VENDOR/overlay/' + apk.name))
        resources = subprocess.check_output([aapt2, 'dump', 'resources', apk], text=True)
        for entry in ('config_supportDoubleTapWake', 'config_deviceSpecificSystemServices',
                      'org.lineageos.sycamore.PanelService'):
            require(entry in resources, f'Missing overlay entry {entry}')
    print('Charging, stylus, init, VINTF entries, driver labels, panel service and overlay verified')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target')
    parser.add_argument('--aapt2', default='aapt2')
    args = parser.parse_args()
    with ZipFile(args.target) as target:
        verify(target, args.aapt2)
