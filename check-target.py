#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Validate the device-specific invariants of an XT2575-4 target-files package."""
import argparse
import re
import shutil
import ssl
import stat
import subprocess
import xml.etree.ElementTree as ET
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile


LOGICAL = {'odm_dlkm', 'product', 'system', 'system_dlkm', 'system_ext', 'vendor', 'vendor_dlkm'}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def privileged_manifest(archive, aapt2, name):
    path = f'SYSTEM_EXT/priv-app/{name}/{name}.apk'
    require(path in archive.namelist(), f'Missing privileged {name} package')
    with TemporaryDirectory() as directory:
        apk = Path(directory) / Path(path).name
        apk.write_bytes(archive.read(path))
        return subprocess.check_output(
            [aapt2, 'dump', 'xmltree', apk, '--file', 'AndroidManifest.xml'], text=True)


def check_privileged_permission(archive, package, permission):
    xml = f'SYSTEM_EXT/etc/permissions/{package}.xml'
    require(xml in archive.namelist(), f'Missing {package} permission allowlist')
    root = ET.fromstring(archive.read(xml))
    grants = root.findall(f"privapp-permissions[@package='{package}']/permission")
    require(permission in {item.get('name') for item in grants}, f'{package} lacks {permission}')


def check_cellular(archive, aapt2):
    # Settings queries this provider when resuming the Safety & emergency dashboard.
    manifest = privileged_manifest(archive, aapt2, 'EmergencyInfo')
    require(re.search(r'android:authorities(?:\(0x[0-9a-f]+\))?="com\.android\.emergency\.gesture"',
                      manifest), 'Missing emergency gesture provider')
    check_privileged_permission(archive, 'com.android.emergency', 'android.permission.WRITE_SECURE_SETTINGS')
    carrier = privileged_manifest(archive, aapt2, 'CarrierConfig')
    require('"android.service.carrier.CarrierService"' in carrier,
            'Missing default carrier configuration service')
    check_privileged_permission(archive, 'com.android.carrierconfig',
                                'android.permission.READ_PRIVILEGED_PHONE_STATE')
    modules = {'SYSTEM/apex/com.android.cellbroadcast.apex',
               'SYSTEM/apex/com.android.cellbroadcast.capex'}
    require(len(modules.intersection(archive.namelist())) == 1, 'Expected one CellBroadcast module')


def check_defaults(archive, aapt2):
    def dump_resources(path):
        with TemporaryDirectory() as directory:
            apk = Path(directory) / Path(path).name
            apk.write_bytes(archive.read(path))
            return subprocess.check_output([aapt2, 'dump', 'resources', apk], text=True)

    resources = dump_resources('SYSTEM/priv-app/SettingsProvider/SettingsProvider.apk')
    for name, value in [('bool/def_accelerometer_rotation', 'true'),
                        ('integer/def_user_rotation', '1'),
                        ('bool/def_screen_brightness_automatic_mode', 'true')]:
        pattern = rf' resource 0x[0-9a-f]+ {name}\s+\(\) {value}$'
        require(re.search(pattern, resources, re.MULTILINE), f'Expected {name} = {value}')

    # A stale overlay key compiles but leaves the device without a resource mapping.
    name = 'bool/config_face_enroll_hal_owns_camera'
    pattern = rf' resource 0x[0-9a-f]+ {name}\s+\(\) '
    settings = dump_resources('SYSTEM_EXT/priv-app/Settings/Settings.apk')
    require(re.search(pattern, settings), f'Settings is missing {name}')
    overlay = dump_resources('VENDOR/overlay/SettingsResOverlaySycamore.apk')
    require(re.search(pattern + 'true$', overlay, re.MULTILINE), f'Expected vendor {name} = true')


def check_avb(archive, key, avbtool):
    parts = archive.read('META/ab_partitions.txt').decode().splitlines()
    with TemporaryDirectory() as directory:
        root = Path(directory)
        for part in parts:
            image = f'{part}.img'
            with archive.open(f'IMAGES/{image}') as source, (root / image).open('wb') as output:
                shutil.copyfileobj(source, output)
        public_key = root / 'avb.bin'
        subprocess.run([avbtool, 'extract_public_key', '--key', key, '--output', public_key], check=True)
        command = [avbtool, 'verify_image', '--image', root / 'vbmeta.img', '--key', key,
                   '--follow_chain_partitions']
        for part, location in [('boot', 3), ('vbmeta_system', 2), ('vbmeta_vendor', 4)]:
            command.extend(['--expected_chain_partition', f'{part}:{location}:{public_key}'])
        result = subprocess.check_output(command, text=True)
        digest = subprocess.check_output(
            [avbtool, 'calculate_vbmeta_digest', '--image', root / 'vbmeta.img',
             '--hash_algorithm', 'sha256'], text=True).strip()
        require(digest == archive.read('META/vbmeta_digest.txt').decode().strip(),
                'AVB digest does not match the image chain')
    verified = set(re.findall(r'^(\w+): Successfully verified sha256 hash(?:tree)? ', result, re.MULTILINE))
    expected = {part for part in parts if not part.startswith('vbmeta')}
    require(verified == expected, f'Unexpected AVB SHA-256 coverage: {sorted(verified ^ expected)}')
    print(result.rstrip())
    return digest


def ota_keys(data):
    with ZipFile(BytesIO(data)) as bundle:
        keys = {ssl.PEM_cert_to_DER_cert(bundle.read(name).decode())
                for name in bundle.namelist() if name.endswith('.pem')}
    require(keys, 'Missing OTA certificates')
    return keys


def release_time(archive):
    props = dict(line.split('=', 1) for line in archive.read('SYSTEM/build.prop').decode().splitlines()
                 if '=' in line and not line.startswith('#'))
    require(props['ro.build.tags'] == 'release-keys', 'Expected a release-signed build')
    return int(props['ro.build.date.utc'])


def check_snapshot_dump(dump):
    # A staged OTA can have no mapped devices and report 'none' via lpdump.
    # Its snapshot records survive until the update is reset or merged.
    states = re.findall(r'^Update state: (.+)$', dump, re.MULTILINE)
    require(states == ['none'], 'Pending or unknown Virtual A/B update')
    require(not re.search(r'^Snapshot:', dump, re.MULTILINE), 'Pending snapshot records')


def check_android(serial, source_digest, source_time, trusted):
    adb = ['adb', '-s', serial]

    def shell(*args):
        return subprocess.check_output(adb + ['shell', *args], text=True, timeout=15).strip()

    status = shell('gsi_tool', 'status').splitlines()
    require(status in (['normal'], ['installed', 'disabled']), 'Running, pending or unknown DSU state')
    require(shell('getprop', 'ro.gsid.image_running') in ('', '0', 'false'), 'Conflicting DSU state')
    # During payload application the boot HAL can still report merge status NONE.
    mapped = set(shell('ls', '-1', '/dev/block/mapper').splitlines())
    require('system_a' in mapped, 'Cannot confirm running logical partition mappings')
    for part in LOGICAL:
        for slot in ('a', 'b'):
            name = f'{part}_{slot}'
            # A reserved -cow mapping can survive a normal boot without a live snapshot.
            require(not mapped.intersection({name + '-base', name + '-user'}),
                    f'Active snapshot mapping for {name}')
    check_snapshot_dump(shell('lpdump', '--slot=1'))
    for name, expected in [('ro.product.vendor.model', 'XT2575-4'), ('ro.boot.slot_suffix', '_a'),
                           ('ro.boot.flash.locked', '0'),
                           ('sys.boot_completed', '1'), ('ro.boot.veritymode', 'enforcing'),
                           ('ro.boot.vbmeta.digest', source_digest), ('ro.build.date.utc', str(source_time))]:
        require(shell('getprop', name) == expected, f'Unexpected {name}')
    installed = subprocess.check_output(adb + ['exec-out', 'cat', '/system/etc/security/otacerts.zip'],
                                        timeout=15)
    require(ota_keys(installed) == trusted, 'Installed OTA certificates differ')


def getvar(serial, key):
    output = subprocess.check_output(['fastboot', '-s', serial, 'getvar', key],
                                     stderr=subprocess.STDOUT, text=True, timeout=15)
    values = re.findall(rf'^{re.escape(key)}:([^\r\n]*)', output, re.MULTILINE)
    require(len(values) == 1 and len(values[0].split()) == 1, f'Cannot verify {key}')
    return values[0].strip()


def check_bootloader(serial):
    for key, expected in [('is-userspace', 'no'), ('current-slot', 'a'),
                          ('product', 'sycamore_row_5G'), ('unlocked', 'yes')]:
        require(getvar(serial, key) == expected, f'Unexpected bootloader {key}')
    # LK prints bare hex and omits init_boot_a. Measure that partition in fastbootd.
    for part, capacity in [('super', 11811160064), ('boot_a', 67108864),
                           ('vendor_boot_a', 67108864), ('dtbo_a', 8388608),
                           ('vbmeta_a', 8388608), ('vbmeta_system_a', 8388608),
                           ('vbmeta_vendor_a', 8388608)]:
        value = getvar(serial, f'partition-size:{part}')
        require(re.fullmatch(r'(?:0x)?[0-9a-fA-F]+', value) and int(value, 16) == capacity,
                f'Unexpected bootloader capacity for {part}')


def check_fastbootd(serial, archive, source):
    def variable(key):
        return getvar(serial, key)

    require(variable('is-userspace') == 'yes', 'Expected fastbootd')
    require(variable('current-slot') == 'a', 'Expected slot A')
    require(variable('snapshot-update-status') == 'none', 'Pending snapshots')
    require(int(variable('partition-size:super'), 0) == 11811160064, 'Unexpected super layout')
    boot_layout = {'boot': 67108864, 'init_boot': 8388608, 'vendor_boot': 67108864}
    for part in archive.read('META/ab_partitions.txt').decode().split():
        capacity = int(variable(f'partition-size:{part}_a'), 0)
        if part in boot_layout:
            require(capacity == boot_layout[part], f'Unexpected {part}_a layout')
        name = f'IMAGES/{part}.img'
        with archive.open(name) as image:
            require(image.read(4) != bytes.fromhex('3aff26ed'), f'Expected raw image for {part}')
        size = archive.getinfo(name).file_size
        require(0 < size <= capacity, f'Insufficient space for {part}_a')
        if part in LOGICAL:
            require(variable(f'is-logical:{part}_a') == 'yes', f'Expected logical {part}_a')
            require(capacity == source.getinfo(name).file_size, f'Unexpected source size: {part}_a')
            if size != capacity:
                # fastboot flash resizes logical partitions to the raw image length.
                reviewed = (part, capacity, size) in {
                    ('product', 306331648, 306323456),
                    ('vendor', 511266816, 511082496),
                }
                product_block = part == 'product' and capacity - size == 4096
                require(size % 4096 == 0 and (reviewed or product_block),
                        f'Partition resize requires separate review: {part}_a')
                print(f'fastboot flash will shrink {part}_a from {capacity} to {size} bytes')


def check_upgrade(args, target):
    with ZipFile(args.upgrade_from) as source:
        check_base(source)
        source_time = release_time(source)
        require(release_time(target) > source_time, 'Expected a newer build')
        digest = check_avb(source, args.avb_key, args.avbtool)
        trusted = ota_keys(source.read('SYSTEM/etc/security/otacerts.zip'))
        for archive in (source, target):
            for path in ('SYSTEM/etc/security/otacerts.zip',
                         'VENDOR_BOOT/RAMDISK_FRAGMENTS/recovery/RAMDISK/system/etc/security/otacerts.zip'):
                require(ota_keys(archive.read(path)) == trusted, f'Changed OTA trust in {path}')
        if args.bootloader:
            check_bootloader(args.serial)
        elif args.fastbootd:
            check_fastbootd(args.serial, target, source)
        else:
            check_android(args.serial, digest, source_time, trusted)


def check_hardware(archive):
    driver = archive.read('VENDOR_BOOT/RAMDISK/lib/modules/tcpc_wusb3812.ko')
    require(driver and sha256(driver).hexdigest() !=
            '35ba69e2d23a2319fa34411c4cf9bd1805aa333e29446aafd79aecc70c933f0e',
            'Stock WUSB3812 driver has a self-wait in hard-reset work. See BUILDING.md')
    checksums = Path(__file__).with_name('calibration.sha256')
    for line in checksums.read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        data = archive.read(f'VENDOR/etc/{name}')
        require(sha256(data).hexdigest() == digest, f'Stock configuration mismatch: {name}')

    service = archive.read('VENDOR/bin/hw/android.hardware.audio.service.sycamore')
    for library in ('vendor.mediatek.hardware.bluetooth.audio-impl',
                    'android.hardware.bluetooth.audio-impl-mediatek-aidl'):
        require(archive.getinfo(f'VENDOR/lib64/{library}.so').file_size > 0, library)
        require(library.encode() + b'\0' in service, f'Audio service missing {library}')
    require(archive.getinfo('VENDOR/lib64/android.hardware.bluetooth.audio-impl.so').file_size > 0,
            'Missing Bluetooth software provider')
    for prefix in ('android', 'vendor.mediatek'):
        name = f'{prefix}.hardware.bluetooth.audio-V6-ndk.so'
        require(archive.getinfo(f'VENDOR/lib64/{name}').file_size > 0, name)
    for name, interface in [('bluetooth_audio', 'android.hardware.bluetooth.audio'),
                            ('bluetooth_audio_mediatek', 'vendor.mediatek.hardware.bluetooth.audio')]:
        manifest = ET.fromstring(archive.read(f'VENDOR/etc/vintf/manifest/{name}.xml'))
        require(any(hal.findtext('name') == interface and
                    hal.findtext('fqname') == 'IBluetoothAudioProviderFactory/default'
                    for hal in manifest.findall('hal')), f'Missing {interface} factory')


def check_base(archive):
    files = archive.namelist()
    require(len(files) == len(set(files)), 'Duplicate ZIP entries')
    for suffix in ('/Contacts.apk', '/Dialer.apk',
                   '/NotoColorEmoji.ttf', '/NotoColorEmojiFlags.ttf'):
        require(any(path.endswith(suffix) for path in files), f'Missing {suffix}')
    for target in ('framework-res', 'CompanionDeviceManager', 'TeleService', 'TelephonyProvider'):
        overlay = f'PRODUCT/overlay/{target}__tablet__auto_generated_characteristics_rro.apk'
        require(overlay in files, f'Missing tablet overlay for {target}')
    # Launcher3QuickStep overrides QuickSearchBox and implements app search internally.
    launcher = 'SYSTEM_EXT/priv-app/Launcher3QuickStep/Launcher3QuickStep.apk'
    with ZipFile(BytesIO(archive.read(launcher))) as apk:
        search = b'Lcom/android/launcher3/allapps/search/AppsSearchContainerLayout;'
        require(any(search in apk.read(name) for name in apk.namelist() if name.endswith('.dex')),
                'Missing launcher app search')
    for path in files:
        if path.endswith('/adb_keys'):
            mode = archive.getinfo(path).external_attr >> 16
            require(stat.S_ISLNK(mode) and archive.read(path) == b'/product/etc/security/adb_keys',
                    f'Embedded ADB authorization in {path}')
        require(not path.endswith(('.pk8', '.p12', '.jks', '.key', '.pem')), f'Key file: {path}')
        if not path.startswith(('PRODUCT/', 'SYSTEM/', 'SYSTEM_EXT/', 'VENDOR/', 'INIT_BOOT/')):
            continue
        if path.startswith('INIT_BOOT/RAMDISK/'):
            require(not path.endswith(('.ko', '/init.real')), f'Unexpected ramdisk file {path}')
        require(Path(path).name != 'su', f'Unexpected executable {path}')
        for marker in ('gmssystem', 'phonesky.apk', 'gmscore', 'googleservicesframework.apk',
                       'euiccgoogle.apk', '/app/xt2575', '/priv-app/xt2575',
                       'googlepartnersetup.apk', 'sensor.proximity.xml', 'adb_keys.pub',
                       '/updater.apk', 'init.lineage-updater.rc'):
            require(marker not in path.lower(), f'Unexpected component {path}')
    # Pin the font files and configuration to the LineageOS manifest snapshot.
    fonts = sha256()
    for path in sorted(files):
        if path.endswith('/'):
            continue
        if path.startswith(('SYSTEM/fonts/', 'PRODUCT/fonts/')) or path == 'PRODUCT/etc/fonts_customization.xml':
            fonts.update(path.encode())
            fonts.update(sha256(archive.read(path)).digest())
    require(fonts.hexdigest() == '136a487dc3344c737430bb29bf24503289ceec535b38ef819504eb85ffa72be0',
            'Font inventory differs from the pinned LineageOS build')
    for path, prop in [('VENDOR/build.prop', 'ro.product.vendor.model=XT2575-4'),
                       ('VENDOR/build.prop', 'ro.sf.lcd_density=320'),
                       ('PRODUCT/etc/build.prop', 'ro.build.characteristics=tablet'),
                       ('SYSTEM/build.prop', 'ro.bootanim.set_orientation_logical_0=ORIENTATION_90'),
                       ('SYSTEM/build.prop', 'ro.secure=1'),
                       ('SYSTEM/build.prop', 'ro.debuggable=0'),
                       ('SYSTEM/build.prop', 'ro.control_privapp_permissions=enforce'),
                       ('SYSTEM_EXT/etc/build.prop', 'ro.adb.secure=1')]:
        require(prop in archive.read(path).decode().splitlines(), f'Missing {prop}')
    check_layout(archive)


def check_provenance(archive):
    def revisions(root):
        return sorted((p.get('path', p.attrib['name']), p.attrib['name'], p.attrib['revision'])
                      for p in root.findall('project'))

    pinned = ET.parse(Path(__file__).with_name('manifest.xml'))
    embedded = ET.fromstring(archive.read('PRODUCT/etc/build-manifest.xml'))
    require(revisions(embedded) == revisions(pinned), 'Stale or unexpected build manifest')

    props = archive.read('SYSTEM/build.prop').decode().splitlines()
    fingerprints = [line.partition('=')[2] for line in props if line.startswith('ro.build.fingerprint=')]
    require(len(fingerprints) == 1 and fingerprints[0], 'Expected a single system fingerprint')
    misc = archive.read('META/misc_info.txt').decode()
    fields = re.findall(r'com\.android\.build\.(\w+)\.fingerprint:(\S+)', misc)
    parts = archive.read('META/ab_partitions.txt').decode().split()
    for part in parts:
        if not part.startswith('vbmeta'):
            require([value for name, value in fields if name == part] == fingerprints,
                    f'Missing or stale AVB fingerprint for {part}')


def check_zygote(archive, dexdump):
    # Other ProcessList methods already called the getter before the fix.
    marker = '] com.android.server.am.ProcessList.getOrCreateIsolatedUidRangeLocked:('
    with TemporaryDirectory() as directory:
        jar = Path(directory) / 'services.jar'
        jar.write_bytes(archive.read('SYSTEM/framework/services.jar'))
        dump = Path(directory) / 'services.txt'
        subprocess.run([dexdump, '-d', '-o', dump, jar], check=True)
        with dump.open(errors='replace') as lines:
            for line in lines:
                if marker in line:
                    break
            else:
                raise ValueError('Missing ProcessList isolated UID allocator')
            instructions = []
            for line in lines:
                if not line.strip() or '] com.android.' in line:
                    break
                instructions.append(line)
    code = ''.join(instructions)
    require(re.search(r'invoke-virtual.*ProcessList;\.getUidTransitionPolicy:.*?'
                      r'if-eqz .*?ProcessList;\.mGlobalAppIsolatedUids:', code, re.S),
            'Missing app zygote UID policy initialization guard')


def check(archive):
    check_base(archive)
    check_provenance(archive)
    check_partition_versions(archive)
    check_hardware(archive)
    audio = archive.read('VENDOR/etc/init/android.hardware.audio.service.sycamore.rc').decode()
    require('on post-fs-data\n    mkdir /data/vendor/audiohal 0771 system audio\n' in audio,
            'Missing MediaTek audio parameter directory setup')
    supplicant = archive.read('VENDOR/etc/wifi/wpa_supplicant.conf')
    require(sha256(supplicant).hexdigest() ==
            '51ccec28eda1bd90e810557d0ebbc72b89ef38631f690a7c9eb89bfccc3c42fc',
            'Expected the stock MediaTek supplicant configuration')
    wifi = archive.read('VENDOR/firmware/wifi.cfg').decode().splitlines()
    require([line.split() for line in wifi if line.strip().startswith('BaMissTimeoutMs')]
            == [['BaMissTimeoutMs', '50']], 'Wi-Fi RX reorder timeout')
    tuning = archive.read('VENDOR/etc/init/hw/init.cgroup.rc').decode().splitlines()
    margin = '/sys/kernel/ged/hal/timer_base_dvfs_margin'
    require([line.split() for line in tuning if margin in line] == [['write', margin, '50']], margin)
    for cluster in (0, 6):
        for direction, delay in [('up', 0), ('down', 22000)]:
            knob = f'/sys/devices/system/cpu/cpufreq/policy{cluster}/sugov_ext/{direction}_rate_limit_us'
            require([line.split() for line in tuning if knob in line] == [['write', knob, str(delay)]], knob)
    policy = archive.read('VENDOR/etc/selinux/vendor_sepolicy.cil')
    require(b'(allow hal_wifi_supplicant_default self (capability (setgid setuid)))' in policy,
            'Missing Wi-Fi supplicant UID/GID transition permissions')
    for node in (b'3-006b/power_supply/charger/', b'7-0020/tcpc/type_c_port0/wakeup'):
        require(node in policy, f'Missing charger label {node}')


def check_partition_versions(archive):
    # Make can reuse vendor/build.prop even when Soong has refreshed SYSTEM/build.prop.
    props = dict(line.split('=', 1) for line in archive.read('SYSTEM/build.prop').decode().splitlines()
                 if line.startswith('ro.build.') and '=' in line)
    versions = {'SYSTEM/build.prop': 'system', 'VENDOR/build.prop': 'vendor',
                'VENDOR/odm/etc/build.prop': 'odm'}
    for part in LOGICAL - {'system', 'vendor'}:
        versions[f'{part.upper()}/etc/build.prop'] = part
    for part in ('BOOT', 'INIT_BOOT'):
        versions[f'{part}/RAMDISK/system/etc/ramdisk/build.prop'] = 'bootimage'
    for path, part in versions.items():
        lines = archive.read(path).decode().splitlines()
        for field in ('fingerprint', 'date.utc', 'version.incremental'):
            prefix = f'ro.{part}.build.{field}='
            values = [line[len(prefix):] for line in lines if line.startswith(prefix)]
            require(values == [props[f'ro.build.{field}']], f'Missing or stale {field} in {path}')


def check_layout(archive):
    parts = archive.read('META/ab_partitions.txt').decode().splitlines()
    expected = LOGICAL | {'boot', 'dtbo', 'init_boot', 'vbmeta', 'vbmeta_system', 'vbmeta_vendor', 'vendor_boot'}
    require(sorted(parts) == sorted(expected), f'Unexpected A/B partitions: {parts}')
    layout = archive.read('META/dynamic_partitions_info.txt').decode().splitlines()
    lists = [s.split('=', 1)[1].split() for s in layout if s.startswith('dynamic_partition_list=')]
    require(len(lists) == 1 and sorted(lists[0]) == sorted(LOGICAL), 'Unexpected dynamic partitions')
    misc = archive.read('META/misc_info.txt').decode().splitlines()
    for setting in ('avb_enable=true', 'ab_update=true', 'virtual_ab=true',
                    'super_partition_size=11811160064', 'init_boot_size=8388608'):
        require(setting in misc, f'Missing {setting}')
    for part in parts:
        image = archive.getinfo(f'IMAGES/{part}.img')
        require(image.file_size > 0, f'Empty image: {part}')
    for part, limit in [('init_boot', 8), ('dtbo', 8), ('boot', 64), ('vendor_boot', 64)]:
        require(archive.getinfo(f'IMAGES/{part}.img').file_size <= limit * 1048576,
                f'{part} exceeds slot A capacity')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target_files', type=Path)
    parser.add_argument('--aapt2', default='out/host/linux-x86/bin/aapt2',
                        help='Path to the Android resource inspection tool')
    parser.add_argument('--avb-key', type=Path, help='Verify the AVB chain against this trusted PEM key')
    parser.add_argument('--avbtool', default='out/host/linux-x86/bin/avbtool')
    parser.add_argument('--dexdump', default='prebuilts/sdk/tools/linux/bin/dexdump')
    parser.add_argument('--typec-module', type=Path, help='Compare the packaged USB-C driver with the checked build')
    parser.add_argument('--upgrade-from', type=Path, help='Signed target-files of the running release')
    parser.add_argument('--serial', help='USB serial for a read-only upgrade check')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--fastbootd', action='store_true', help='Check partition sizes in fastbootd')
    mode.add_argument('--bootloader', action='store_true', help='Recheck LK before physical writes')
    args = parser.parse_args()
    if args.upgrade_from or args.serial is not None or args.fastbootd or args.bootloader:
        if not (args.upgrade_from and args.serial and args.avb_key):
            parser.error('Upgrade checks require --upgrade-from, --serial and --avb-key')
    with ZipFile(args.target_files) as archive:
        check_zygote(archive, args.dexdump)
        check_defaults(archive, args.aapt2)
        check_cellular(archive, args.aapt2)
        check(archive)
        if args.typec_module:
            driver = archive.read('VENDOR_BOOT/RAMDISK/lib/modules/tcpc_wusb3812.ko')
            require(driver == args.typec_module.read_bytes(), 'USB-C driver differs from the checked build')
        if args.avb_key:
            check_avb(archive, args.avb_key, args.avbtool)
        if args.upgrade_from:
            check_upgrade(args, archive)
        tags = [s for s in archive.read('SYSTEM/build.prop').decode().splitlines()
                if s.startswith('ro.build.tags=')]
    print('XT2575-4 base package checks passed', *tags)
