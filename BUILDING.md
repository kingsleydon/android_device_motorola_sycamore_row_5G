# Building LineageOS 24.0 for the Motorola Moto Pad (XT2575-4)

## Prerequisites

Use a Linux x86-64 LineageOS build host with Git LFS, Repo (tested with v2.75), Python 3.12, GNU coreutils, util-linux, tar, cpio, lz4, erofs-utils, kmod and OpenSSL 3. Allow extra memory for full kernel LTO. The reference build linked the kernel separately under memory pressure. Use a case-sensitive filesystem and absolute paths without spaces. [Android build environment](https://source.android.com/docs/setup/start/requirements)

Keep four **raw** images from your own stock backup together in a directory outside the checkout. The required files are dtbo_a.img, vendor_boot_a.img, vendor_dlkm_a.img and vendor_a.img. Extraction offsets only apply to the hashes in [stock.sha256](stock.sha256).

Run these commands in Bash from the root of the source kit. Set STOCK to your backup directory and use an empty checkout. Stop on the first error.

## Sync and build

~~~bash
export PAD="$PWD"
export STOCK=/absolute/path/to/raw-images
mkdir -p ~/android/xt2575-4
cd ~/android/xt2575-4
repo init --standalone-manifest -u "file://$PAD/manifest.xml" --git-lfs
repo sync -c -j4
python3 "$PAD/check-sources.py"
bash "$PAD/prepare.sh" "$STOCK"
export BUILD_DATETIME="$(date -u +%s)"
export BUILD_NUMBER="$BUILD_DATETIME"
source build/envsetup.sh
lunch lineage_sycamore_row_5G-cp2a-userdebug
m -j3 otatools-package target-files-package
product=out/target/product/sycamore_row_5G
target="$product/obj/PACKAGING/target_files_intermediates/lineage_sycamore_row_5G-target_files.zip"
python3 "$PAD/check-target.py" "$target" --avb-key vendor/lineage-priv/keys/avb.pem
out/host/linux-x86/bin/check_target_files_vintf -v -p out/host/linux-x86 "$target"
~~~

The pinned manifest includes the device projects. The smaller xt2575-4.xml is an alternative local manifest for maintainers tracking the moving lineage-24.0 branch. Use one manifest method per checkout. The revision check compares Git HEADs and the preparation script checks for local changes in the four projects it modifies.

Preparation runs once. It stages extraction, checks the contents of 401 kernel inputs and 2,532 vendor files, applies the four patches, selects the stock Wi-Fi configuration for this target and creates a local AVB key if needed. For each new release, start at the BUILD_DATETIME export so the build fingerprint and timestamp identify the same revision. Keep both values for retries of that revision. Protect vendor/lineage-priv/keys and keep the extracted files local. [Device patch](xt2575-4.patch) · [Updater patch](offline-updates.patch) · [Wi-Fi patch](wifi.patch) · [Power patch](power.patch)

The AVB check extracts 14 images into a temporary directory and verifies the signing key, chain locations and SHA-256 coverage. Allow 12 GiB of temporary disk space. Confirm that checkvintf reports COMPATIBLE. Its ZIP reader scans a subset of the archive and may log missing boot image properties.

The development build reports test-keys. The AVB key alone does not sign APKs, APEXes or OTAs. A binary release needs its own signing inventory, verification of recovery trust and AVB chains, appropriate redistribution rights, and device testing. Full CTS and VTS qualification remains open. [Android release signing](https://source.android.com/docs/core/ota/sign_builds)

## Kernel verification

The default build compiles the kernel from the pinned source. Check the vendor modules against the final kernel symbol table from the same build. The reference build resolved 4,009 distinct imports across 396 modules.

~~~bash
kernel_out="$product/obj/KERNEL_OBJ"
inputs=device/lenovo/sycamore_row_5G-kernel
python3 "$PAD/check_modules.py" "$kernel_out/Module.symvers" "$inputs/modules"
~~~

For a separate link stage, build Image.lz4 and modules with the [pinned GKI configuration](NOTICE) first. After the symbol check passes, copy the matching kernel with the command below and rerun lunch and the package build. Remove the staged image before rebuilding the kernel or changing revisions.

~~~bash
install -Dm644 "$kernel_out/arch/arm64/boot/Image.lz4" "$inputs/staged/Image.lz4"
~~~

## Hardware configuration

The device tree selects panel-specific MediaTek PQ calibration at runtime. The package check verifies the [24 stock calibration files](calibration.sha256) for display, audio, camera, power, thermal control and GNSS. Bluetooth audio uses the MediaTek AIDL adapter. The userdebug build enables system and vendor verity. Both CPU policies use the vendor sugov_ext governor with 0 µs up and 22,000 µs down rate limits. The MediaTek GED timer-based GPU DVFS margin is 50 at boot. The Wi-Fi receive reorder timeout is 50 ms. Stock frequency limits and thermal controls apply.

At 90 Hz, SurfaceFlinger uses a 16.49 ms composition budget for early, early GL and late frames. Firmware 696ccc_021 reports support for EXPENSIVE_RENDERING and DISPLAY_INACTIVE but rejects both requests. The framework power client treats these two modes as unsupported on the XT2575-4 with remote IPower V3. Recheck the vendor implementation when updating firmware.

## Optional device probe

From the built Android checkout, use FFmpeg with libaom-av1 and libvpx-vp9, and one connected device. The probe uses synthetic frames and a temporary Android Keystore key. Look for a codec result for each of the seven formats and check each reported error independently. This checks one frame per format. DRM, HDR, streaming and sustained throughput require other tests.

~~~bash
bash "$PAD/probe/samples.sh"
bash "$PAD/probe/build.sh"
adb install "$PAD/probe/probe.apk"
adb shell am instrument -w local.xt2575.probe/.Probe
adb uninstall local.xt2575.probe
~~~
