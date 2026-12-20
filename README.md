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

This source preview covers read-only checks for manual upgrades between signed builds on slot A. Clean installation from stock and recovery after an interrupted write remain untested. Slot A may be the only bootable copy.

1. **Bootloader.** Back up your data before unlocking. The test device used Val Protocol by Maikyxd and Matt Cabrices. [XT2575-4 bootloader unlock guide](https://github.com/Mattcabrices/moto-pad-2026-xt2575-4-unlock)
2. **Prepare.** Back up your data and retain the original images. Use the two complete target-files archives from your own release process. Confirm the APK and APEX signing inventory, verify both archives against your release checksums and run the [build checks](BUILDING.md). Set `previous` and `target` to the two archive paths, `key` to the trusted AVB PEM path and `serial` to the USB serial reported by `adb devices`. Stop on any failed check or change of device.
3. **Check Android.** Run the first command below from the Android checkout with the primary system running. This checks the running build against the previous AVB digest, compares the OTA trust sets and verifies both AVB chains against your trusted key. A running or pending DSU, a development build, a mismatched model, slot B or a timestamp downgrade stops the check.

~~~bash
check=(python3 "$PAD/check-target.py" "$target" --upgrade-from "$previous" --serial "$serial" --avb-key "$key")
"${check[@]}"
~~~

4. **Check fastbootd.** After the Android check passes, run `adb -s "$serial" reboot fastboot`. Run the second check below. It requires fastbootd on slot A with no pending snapshots, 64/8/64 MiB for boot_a, init_boot_a and vendor_boot_a, the expected super size and logical partition sizes matching the previous build. The only supported resize is a one-block (4096-byte) reduction of logical product_a. Android 17 fastboot resizes it during flash. Stop on any unsupported query or other resize.

~~~bash
"${check[@]}" --fastbootd
~~~

5. **Manual upgrade.** Use only the verified target's raw images. Review the changed partitions before writing. In fastbootd, the logical names are `system_a`, `system_ext_a`, `product_a`, `vendor_a`, `odm_dlkm_a`, `system_dlkm_a` and `vendor_dlkm_a`. The command form is `fastboot -s "$serial" flash system_a IMAGES/system.img`. For physical images run `fastboot -s "$serial" reboot bootloader` and verify `is-userspace=no` and `current-slot=a` with getvar again. Physical names are `boot_a`, `init_boot_a`, `vendor_boot_a`, `dtbo_a`, `vbmeta_system_a`, `vbmeta_vendor_a` and finally `vbmeta_a`. Keep the bootloader unlocked. After every required write succeeds, reboot and compare `ro.boot.vbmeta.digest` with the new archive's `META/vbmeta_digest.txt`. [Android A/B reference](https://source.android.com/docs/core/ota/ab/ab_implement)
6. **Optional root.** Save the original `init_boot.img`. Follow the [KernelSU 3.3.2 installation guide](https://github.com/tiann/KernelSU/blob/v3.3.2/website/docs/guide/installation.md) to patch that build's image using **Select a file** in LKM mode. In bootloader fastboot confirm slot A and an 8 MiB init_boot_a partition. Run `fastboot -s "$serial" flash init_boot_a patched.img` and reboot. Verify LKM status in the manager. Restore the saved image to `init_boot_a` before upgrading.

## Validation

Incremental Android 17 userdebug build 1797746008 passed the target-files checks, including the compiled rotation defaults, stock Wi-Fi configuration, 24 calibration files, the rebuilt WUSB3812 driver and AVB verification across 14 images. All 4,009 distinct imports across 396 modules resolved against the GKI and vendor exports. VINTF reported COMPATIBLE. The build uses a locally built GKI kernel. The release-signed package passed VINTF and AVB checks. The recovery fragment in vendor_boot matched the recovery binaries, mount table and OTA certificate bundle. Offline replay of both the full OTA and the incremental OTA from build 1797715794 reproduced all 14 signed images byte for byte. A full build from an empty output directory and on-device validation of this revision are pending. The USB upgrade checks have been exercised with simulated fastboot responses.

Hardware tests on one XT2575-4 running an earlier build confirmed landscape boot, charging, 5 GHz Wi-Fi reconnection and Bluetooth startup. Single-frame tests used hardware decoding for AVC, HEVC, VP9, H.263 and MPEG-4 Part 2, and software decoding for VP8 and AV1.

## Known limitations

- On-device OTA updates are disabled. The test device has 8 MiB and 15 MiB `init_boot` partitions on slots A and B. Slot B was unbootable. Recovery installation and rollback remain unverified.
- Calls, IMS roaming, SMS, eSIM provisioning, camera capture, audio routing, GNSS and overnight power consumption need further testing.
- The vendor kernel modules expose the MediaTek sugov_ext governor. The userdebug configuration enforces system verity. Both differ from the current support requirements. Vendor extraction passed against the built target-files and a directory dump. [Extraction from an installed system](BUILDING.md#re-extracting-vendor-files) still needs device verification. [LineageOS device support requirements](https://github.com/LineageOS/charter/blob/c1d68396a32eca92abfc0d12e5cb4bdd8ba18394/device-support-requirements.md)

[License](LICENSE) · [Attribution](NOTICE)
