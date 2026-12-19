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

This source preview covers manual upgrades between builds signed with the same keys. A clean install from stock remains untested.

1. **Bootloader.** Back up your data before unlocking. The test device used Val Protocol by Maikyxd and Matt Cabrices. [XT2575-4 bootloader unlock guide](https://github.com/Mattcabrices/moto-pad-2026-xt2575-4-unlock)
2. **Prepare.** Use the `IMAGES/` directory from one verified, signed XT2575-4 target-files package. Back up user data and save the previous images. Run `adb reboot fastboot`. Check that `fastboot getvar is-userspace` returns `yes` and `fastboot getvar snapshot-update-status` returns `none`. Record `fastboot getvar current-slot`. Stop on any error or unexpected result.
3. **Flash.** Use `fastboot flash <partition> <partition>.img` for each entry below, for example `fastboot flash system system.img`. Fastboot selects the current slot by default. [Android A/B reference](https://source.android.com/docs/core/ota/ab/ab_implement)
   - In fastbootd, flash `system`, `system_ext`, `product`, `vendor`, `odm_dlkm`, `system_dlkm` and `vendor_dlkm`.
   - Run `fastboot reboot bootloader` and confirm the same current slot. Flash `boot`, `init_boot`, `vendor_boot`, `dtbo`, `vbmeta_system`, `vbmeta_vendor` and `vbmeta`. Keep the bootloader unlocked. Run `fastboot reboot` and verify Android starts.
4. **Optional root.** Save the original `init_boot.img`. Follow the [KernelSU 3.3.2 installation guide](https://github.com/tiann/KernelSU/blob/v3.3.2/website/docs/guide/installation.md) to patch that build's `init_boot.img` using **Select a file** in LKM mode on the tablet. Copy the result back to the host as `patched.img`. In bootloader fastboot, confirm the current slot matches the running build, run `fastboot flash init_boot patched.img`, then `fastboot reboot`. Verify LKM status in the manager. To undo the change, flash the saved image to `init_boot`.

## Validation

An incremental Android 17 userdebug build passed the target-files checks, including the compiled rotation defaults, stock Wi-Fi configuration and AVB verification across 14 images. VINTF reported COMPATIBLE. The build uses test keys and a locally built GKI kernel. A full build from an empty output directory and on-device validation of this revision are pending.

Hardware tests on one XT2575-4 running an earlier build confirmed landscape boot, charging, 5 GHz Wi-Fi reconnection and Bluetooth startup. Single-frame tests used hardware decoding for AVC, HEVC, VP9, H.263 and MPEG-4 Part 2, and software decoding for VP8 and AV1.

## Known limitations

- OTA updates are disabled. The test device has 8 MiB and 15 MiB `init_boot` partitions on slots A and B. Slot B was unbootable. Recovery installation and rollback remain unverified.
- Calls, IMS roaming, SMS, eSIM provisioning, camera capture, audio routing, GNSS and overnight power consumption need further testing.
- Official support also requires changes to the CPU governor, userdebug system verity and proprietary file extraction. [LineageOS device support requirements](https://github.com/LineageOS/charter/blob/c1d68396a32eca92abfc0d12e5cb4bdd8ba18394/device-support-requirements.md)

[License](LICENSE) · [Attribution](NOTICE)
