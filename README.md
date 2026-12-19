# LineageOS for Motorola Moto Pad (XT2575-4)

Unofficial LineageOS 24.0 device adaptation for the cellular Moto Pad. This repository provides a patch set for the shared MediaTek device tree, a pinned Android source manifest and tools to extract the required files from stock firmware.

| Target | Value |
| --- | --- |
| Model | Motorola Moto Pad XT2575-4 |
| Device codename | `sycamore_row_5G` |
| Platform | MediaTek MT6835 |
| Android | 17 (API 37) |
| Branch | `lineage-24.0` |
| Kernel | Android 13 GKI 5.15 |
| Stock firmware | `696ccc_021` |
| Display | 2560 × 1600, 90 Hz, 320 dpi |

## Building

Follow the [build instructions](BUILDING.md) to sync the source, prepare the device tree and verify a development build. Use the model number and [stock image checksums](stock.sha256) to identify compatible hardware. The Lenovo reference device shares this codename but uses a different partition layout.

The standard build uses the LineageOS cellular tablet profile, Launcher3 and the default LineageOS fonts and emoji. It excludes Google Mobile Services and bundled su.

## Device support

| Area | Evidence and limits |
| --- | --- |
| Base build | A standard target-files package compiled and passed the device checks. All 1,246 project revisions match the snapshot. Clean preparation reproduced the kernel inputs and vendor files used by the build. |
| Device testing | Hardware observations below come from an earlier engineering build on one XT2575-4. A fresh install with the new auto-rotation default remains untested. |
| Display and power | Landscape boot configuration, tablet resources, 2560 × 1600 at 90 Hz, 320 dpi, charging and screen timeout checked. Overnight power use is unmeasured. |
| Wireless and media | Wi-Fi toggled and reconnected on 5 GHz. Bluetooth enabled. Single-frame hardware decoding worked for AVC, HEVC, VP9, H.263 and MPEG-4 Part 2. VP8 and AV1 used software. |
| Cellular | Voice, IMS roaming, SMS and eSIM provisioning need separate tests. Downloading an eSIM profile requires a compatible LPA. |
| Updates | Network Updater disabled. The test device has 8 MiB and 15 MiB init_boot partitions on A and B. Slot B was unbootable. Recovery installation, automatic slot change and rollback remain unverified. |

## Upstream compatibility

The cellular model inherits [common_full_tablet.mk](https://github.com/LineageOS/android_vendor_lineage/blob/lineage-24.0/config/common_full_tablet.mk), as does the [Galaxy Tab S6 Lite LTE](https://github.com/LineageOS/android_device_samsung_gta4xl/blob/lineage-23.2/lineage_gta4xl.mk). Auto-rotation defaults to on, following the [Pixel Tablet](https://github.com/LineageOS/android_device_google_tangorpro/blob/lineage-24.0/overlay/SettingsProviderOverlayProductTangorpro/res/values/defaults.xml) and [Galaxy Tab S6 Lite](https://github.com/LineageOS/android_device_samsung_gta4xl-common/blob/lineage-23.2/overlay/frameworks/base/packages/SettingsProvider/res/values/defaults.xml). The boot animation and fallback user rotation account for the portrait-mounted panel.

The vendor sugov_ext governor is outside the [LineageOS governor list](https://github.com/LineageOS/charter/blob/c1d68396a32eca92abfc0d12e5cb4bdd8ba18394/device-support-requirements.md#L222). Extraction currently starts from pinned stock images. Reproducing vendor files from an installed LineageOS build remains open under the [extraction requirements](https://github.com/LineageOS/charter/blob/c1d68396a32eca92abfc0d12e5cb4bdd8ba18394/device-support-requirements.md#L281).

## Contributing

Report the model, firmware build, manifest revision, exact failing command, expected behavior and a minimal redacted log. Keep device identifiers, network names, keys and firmware dumps out of issues. Submit device changes as patches against the pinned projects. Include the results of the source and target checks and identify the build tested on hardware.

Original additions are licensed under [Apache-2.0](LICENSE). Upstream code, the GPL-2.0 kernel and proprietary dependencies retain their respective terms. See [NOTICE](NOTICE).
