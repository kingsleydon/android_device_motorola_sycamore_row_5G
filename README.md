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

This preview contains source only. The partition mapping comes from an in-place upgrade on an already unlocked XT2575-4. The unlock and root instructions follow the upstream references below. A clean install from stock remains untested.

1. **Bootloader.** Back up your data. Unlocking erases user data. Enable OEM unlocking in Developer options, then check eligibility through [Motorola's unlock portal](https://en-us.support.motorola.com/app/standalone/bootloader/unlock-your-device-a). If Motorola accepts your device, follow its instructions and confirm on the tablet. Eligibility for this model is unconfirmed. [Android bootloader reference](https://source.android.com/docs/core/architecture/bootloader/locking_unlocking)
2. **Images.** Use the `IMAGES/` directory from one verified, signed XT2575-4 target-files package. Keep a backup of the previous set. Run `adb reboot fastboot` and confirm that `fastboot getvar is-userspace` returns `yes`, `fastboot getvar current-slot` is `a` and `fastboot getvar snapshot-update-status` is `none`. Stop on any mismatch or error.
3. **Flash slot A.** In fastbootd, flash `system`, `system_ext`, `product`, `vendor`, `odm_dlkm`, `system_dlkm` and `vendor_dlkm`. Use `fastboot flash system_a system.img` as the pattern for each image. Run `fastboot reboot bootloader` and use the same pattern for `boot`, `init_boot`, `vendor_boot`, `dtbo`, `vbmeta_system`, `vbmeta_vendor` and `vbmeta`. Keep the bootloader unlocked. Run `fastboot reboot` and verify Android starts.
4. **Optional root.** Save the original `init_boot.img`. Follow the [KernelSU 3.3.2 installation guide](https://github.com/tiann/KernelSU/blob/v3.3.2/website/docs/guide/installation.md) to patch that build's `init_boot.img` using **Select a file** in LKM mode on the tablet. Copy the result back to the host as `patched.img`. In bootloader fastboot, confirm slot A, run `fastboot flash init_boot_a patched.img`, then `fastboot reboot`. Verify LKM status in the manager. To undo the change, flash the saved image to `init_boot_a`.

## Validation

The base build passed the target-files checks. The latest auto-rotation change passed AAPT2 compilation and awaits a full build and clean install.

Hardware tests on one XT2575-4 running an earlier build confirmed landscape boot, charging, 5 GHz Wi-Fi reconnection and Bluetooth startup. Single-frame tests used hardware decoding for AVC, HEVC, VP9, H.263 and MPEG-4 Part 2, and software decoding for VP8 and AV1.

## Known limitations

- OTA updates are disabled. The test device has 8 MiB and 15 MiB `init_boot` partitions on slots A and B. Slot B was unbootable. Recovery installation and rollback remain unverified.
- Calls, IMS roaming, SMS, eSIM provisioning and overnight power consumption need further testing.
- The vendor `sugov_ext` governor falls outside the [LineageOS governor list](https://github.com/LineageOS/charter/blob/c1d68396a32eca92abfc0d12e5cb4bdd8ba18394/device-support-requirements.md#L222). [Vendor extraction](https://github.com/LineageOS/charter/blob/c1d68396a32eca92abfc0d12e5cb4bdd8ba18394/device-support-requirements.md#L281) currently requires the stock images.

[License](LICENSE) · [Attribution](NOTICE)
