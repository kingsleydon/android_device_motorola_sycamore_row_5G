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

## Validation

The base build passed the target-files checks. The latest auto-rotation change passed AAPT2 compilation and awaits a full build and clean install.

Hardware tests on one XT2575-4 running an earlier build confirmed landscape boot, charging, 5 GHz Wi-Fi reconnection and Bluetooth startup. Single-frame tests used hardware decoding for AVC, HEVC, VP9, H.263 and MPEG-4 Part 2, and software decoding for VP8 and AV1.

## Known limitations

- OTA updates are disabled. The test device has 8 MiB and 15 MiB `init_boot` partitions on slots A and B. Slot B was unbootable. Recovery installation and rollback remain unverified.
- Calls, IMS roaming, SMS, eSIM provisioning and overnight power consumption need further testing.
- The vendor `sugov_ext` governor falls outside the [LineageOS governor list](https://github.com/LineageOS/charter/blob/c1d68396a32eca92abfc0d12e5cb4bdd8ba18394/device-support-requirements.md#L222). [Vendor extraction](https://github.com/LineageOS/charter/blob/c1d68396a32eca92abfc0d12e5cb4bdd8ba18394/device-support-requirements.md#L281) currently requires the stock images.

[License](LICENSE) · [Attribution](NOTICE)
