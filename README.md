# LineageOS for Motorola Moto Pad (XT2575-4)

Unofficial device patches and build tools for LineageOS 24.0 (Android 17).

| Device | Motorola Moto Pad XT2575-4 |
| --- | --- |
| Codename | `sycamore_row_5G` |
| SoC | MediaTek MT6835 |
| Kernel | Android 13 GKI 5.15 |
| Display | 2560 × 1600, 90 Hz, 320 dpi |
| Stock firmware | `696ccc_021` |

The Lenovo reference tablet shares this codename but uses a different partition layout. Verify the model and [firmware checksums](stock.sha256) before following the [build instructions](BUILDING.md).

## Installation notes

The [v0.3.0 pre-release](https://github.com/kingsleydon/android_device_motorola_sycamore_row_5G/releases/tag/v0.3.0) includes a signed package for slot A without Google apps. That exact package was only checked offline.

For a compact AI-readable safety and flashing checklist, see [AI-FLASH-REPORT.md](AI-FLASH-REPORT.md).

This source preview covers read-only checks for manual upgrades between signed builds on slot A. Clean installation from stock and recovery after an interrupted write remain untested. Slot A may be the only bootable copy.

1. **Bootloader.** Back up your data before unlocking. The test device used Val Protocol by Maikyxd and Matt Cabrices. [XT2575-4 bootloader unlock guide](https://github.com/Mattcabrices/moto-pad-2026-xt2575-4-unlock)
2. **Prepare.** Back up your data and retain the original images. Use the two complete target-files archives from your own release process. Confirm the APK and APEX signing inventory, verify both archives against your release checksums and run the [build checks](BUILDING.md). Set `previous` and `target` to the two archive paths, `key` to the trusted AVB PEM path and `serial` to the USB serial reported by `adb devices`. Stop on any failed check or change of device.
3. **Check Android.** Run the first command below from the Android checkout with the primary system running. This checks the running build against the previous AVB digest, compares the OTA trust sets and verifies both AVB chains against your trusted key. A running or pending DSU, a development build, a mismatched model, a locked bootloader, slot B or a timestamp downgrade stops the check.

~~~bash
check=(python3 "$PAD/check-target.py" "$target" --upgrade-from "$previous" --serial "$serial" --avb-key "$key")
"${check[@]}"
~~~

4. **Check fastbootd.** After the Android check passes, run `adb -s "$serial" reboot fastboot`. Run the second check below. It requires fastbootd on slot A with no pending snapshots, 64/8/64 MiB for boot_a, init_boot_a and vendor_boot_a, the expected super size and logical partition sizes matching the previous build. The checker accepts a one-block (4096-byte) reduction of logical product_a, the product_a change from 306331648 to 306323456 bytes and the vendor_a change from 511266816 to 511082496 bytes. Android 17 fastboot resizes it during flash. Stop on any unsupported query or other resize.

~~~bash
"${check[@]}" --fastbootd
~~~

5. **Manual upgrade.** Use only the verified target's raw images. Review the changed partitions before writing. In fastbootd, the logical names are `system_a`, `system_ext_a`, `product_a`, `vendor_a`, `odm_dlkm_a`, `system_dlkm_a` and `vendor_dlkm_a`. The command form is `fastboot -s "$serial" flash system_a IMAGES/system.img`. For physical images run `fastboot -s "$serial" reboot bootloader` and then run `"${check[@]}" --bootloader`. This read-only step rechecks the product, unlocked state, slot and physical capacities reported by LK. It relies on the earlier fastbootd check for init_boot_a. Stop on a failed check. Physical names are `boot_a`, `init_boot_a`, `vendor_boot_a`, `dtbo_a`, `vbmeta_system_a`, `vbmeta_vendor_a` and finally `vbmeta_a`. Keep the bootloader unlocked. After every required write succeeds, reboot and compare `ro.boot.vbmeta.digest` with the new archive's `META/vbmeta_digest.txt`. [Android A/B reference](https://source.android.com/docs/core/ota/ab/ab_implement)
6. **Optional root.** Save the original `init_boot.img`. Follow the [KernelSU 3.3.2 installation guide](https://github.com/tiann/KernelSU/blob/v3.3.2/website/docs/guide/installation.md) to patch that build's image using **Select a file** in LKM mode. In fastbootd, confirm slot A and verify that partition-size:init_boot_a is 8388608 bytes (0x800000). Reboot into bootloader fastboot and confirm the same serial, slot A and unlocked state. The tested bootloader returns an empty value for this partition and reports other capacities in hexadecimal without a prefix. Run `fastboot -s "$serial" flash init_boot_a patched.img` and reboot. Verify LKM status in the manager. Restore the saved image to `init_boot_a` before upgrading.

## Validation

Android 17 userdebug build 1797746008 completed from an empty Android output directory using a separately compiled GKI and WUSB3812 driver. The build resumed after restoring the device checkout’s Git metadata in the build container. All 1,246 project revisions matched the pinned manifest. The test-signed package passed VINTF, AVB verification across 14 images and checks for rotation defaults, stock Wi-Fi settings, 24 calibration files and the USB-C driver. All 4,009 distinct imports across 396 modules resolved against the GKI and vendor exports.

The earlier incremental package for the same build number contained a stale device revision and AVB fingerprint. The target checker now rejects both conditions. The earlier release signature and offline OTA tests cover only that superseded package.

After removing PNG timestamps, two independent animation builds and the integrated build produced the same animation archive. The integrated package passed VINTF and the target checks again. Only product and vbmeta changed among the 14 images compared with the clean build before the animation patch.

Build 1797793579 includes the boot control fixes in Android and recovery. The release-signed archive passed VINTF, AVB, package signing and recovery content checks. Both the full OTA and the incremental OTA from 1797715794 reproduced all 14 target images byte for byte in offline replay. The USB preflight used signed archives and simulated fastbootd and bootloader responses. Hardware tests of recovery, installation and rollback are pending.

Hardware tests on one XT2575-4 running an earlier build confirmed landscape boot, charging, 5 GHz Wi-Fi reconnection and Bluetooth startup. Single-frame tests used hardware decoding for AVC, HEVC, VP9, H.263 and MPEG-4 Part 2, and software decoding for VP8 and AV1.

The [vendor extraction check](BUILDING.md#re-extracting-vendor-files) read 2,528 files over USB using adb-su on an XT2575-4. Every file matched the signed 1797793579 vendor payload byte for byte. Running LineageOS extract-utils on that dump reproduced the reference vendor tree digest.

Development build 1797809559 passed the package checks, AVB and VINTF. The vendor overlay now enables the Android 17 Settings resource `config_face_enroll_hal_owns_camera` for the ArcSoft HAL. The checker verifies both the target resource and the overlay value. Compared with the previous development package, all 14 image sizes matched and only the Settings overlay changed among APKs. The kernel and all 396 packaged modules matched the checked inputs. On-device resource mapping, enrollment and authentication still need verification with the new vendor image.

Development build 1797817762 inherits the AOSP telephony packages for system, system_ext and product. This restores EmergencyInfo, the default carrier configuration service and the CellBroadcast module. Earlier builds could crash Settings when opening Safety & emergency or omit the wireless emergency alerts entry. The target checker verifies the gesture provider, carrier service, privileged permission grants and CellBroadcast module. The development archive passed the target checks, AVB and VINTF.

Build 1797882016 uses the same UID policy readiness check for isolated UID allocation, app zygote startup and cleanup. Earlier builds could fail to start browser renderers if the kernel exposed the policy file and the framework could not initialize the policy. On one XT2575-4, two JavaScript render checks and two HTTPS pages passed after the update. The development archive passed the target checks, AVB and VINTF.

Build 1798020309 passed the target, signing, recovery and VINTF checks. The vendor extraction check reproduced the updated reference tree from the development archive. A device running the same hardware configuration selected the Hall key layout, reported the VOW feature and started the thermal service with the calibration node correctly labeled. The signed standard package was checked offline.

Build 1798048131 adds the missing labels and access rules for the vendor BIP socket, LED nodes, partition lookups, the Dolby AIDL probe and the SafeSetID policy file. Accesses that the platform policy forbids stay denied without a log entry. It also stops the vendor init script from overriding `ro.boot.fingerprint` and `min_free_kbytes`, and drops the MediaTek geofence HAL. The full variant ran on one XT2575-4. The signed standard package was checked offline.

## Device controls

- **Settings → System → Keyboard → Touchscreen hovering** controls the Himax pen mode. Test pressure, tilt, hover and both buttons with a compatible pen. The magnetic keyboard uses the existing keyboard driver. Its dedicated shortcuts still need testing.
- **Settings → Battery → Charging control** uses the MM8013 charge limit. The default recharge margin is ten percentage points. An 80% limit requests a restart at 70%. Disable the limit before changing to firmware without this setting.
- **Settings → Display** includes double tap to wake, Night Light and LiveDisplay. The Hall sensor sends Sleep and Wake Up keys for cover close and open. A physical cover test is pending.

The device declares MediaTek VOW DSP support. Recognition requires a compatible assistant and enrolled model. See [hardware checks](optional/README.md) for verification steps.

## Known limitations

- **Use slot A only on the reviewed unlocked XT2575-4.** Both bootloaders have a 140 MiB AVB memory pool. Loading boot, vendor_boot and init_boot at partition capacity requires 136 MiB on A and 143 MiB on B. A smaller image leaves the physical capacity unchanged. An independent XT2575-4 port reports a halt on B. The network updater is disabled. Do not activate B or sideload an A/B update on this layout. [XT2575-4 bootloader observations](https://github.com/jimmielin/xt2575-mainline-linux/blob/6adf3d6eeb5518c6b7945874a099087ae8807523/docs/booting.md#before-you-start)
- Android can report an idle merge status during an active update. The Android preflight checks device mappings and snapshot records from `lpdump --slot=1`. A staged update can leave snapshot records after the mappings disappear. Resolve any pending update in Android before entering fastbootd.
- The patched MediaTek boot service checks the boot control record and reads back the UFS boot region. It attempts to restore the prior state on a reported switch error. Power loss between writes and failed restoration can still leave inconsistent state. The service running on the source system or in recovery performs the switch.
- Calls, IMS roaming, SMS, eSIM provisioning, camera capture, audio routing, GNSS and overnight power consumption need further testing.
- The vendor kernel modules expose the MediaTek sugov_ext governor. The userdebug configuration enforces system verity. Both differ from the current support requirements. [LineageOS device support requirements](https://github.com/LineageOS/charter/blob/c1d68396a32eca92abfc0d12e5cb4bdd8ba18394/device-support-requirements.md)

[License](LICENSE) · [Attribution](NOTICE)
