# Building LineageOS 24.0 for the Motorola Moto Pad (XT2575-4)

## Prerequisites

Use a Linux x86-64 LineageOS build host with Git LFS, Repo (tested with v2.75), Python 3.12, GNU coreutils, util-linux, tar, cpio, lz4, erofs-utils, kmod, patch and OpenSSL 3. Allow extra memory for full kernel LTO. The reference build linked the kernel separately under memory pressure. Use a case-sensitive filesystem and absolute paths without spaces. [Android build environment](https://source.android.com/docs/setup/start/requirements)

Keep four **raw** images from your own stock backup together in a directory outside the checkout. The required files are dtbo_a.img, vendor_boot_a.img, vendor_dlkm_a.img and vendor_a.img. Extraction offsets only apply to the hashes in [stock.sha256](stock.sha256).

Run these commands in Bash from the root of the source kit. Set STOCK to your backup directory and use an empty checkout. Set SOURCE_DATE_EPOCH once per revision, for example `export SOURCE_DATE_EPOCH=1797746008` for the reference rebuild. Use a later timestamp for an upgrade. Stop on the first error.

For the USB-C fix, set VENDOR_KERNEL to the absolute path of the [reference kernel-5.15 directory](https://github.com/BobTheBlinker/android_kernel_motorola_mt6835/tree/0dda0bbb53edbe539105a849fb89d1ceecb39c43/kernel-5.15) at commit `0dda0bbb53edbe539105a849fb89d1ceecb39c43`. Keep that checkout outside the Android source tree. The stock WUSB3812 hard-reset callback waits synchronously for its own completion. The [driver patch](wusb3812.patch) removes that wait and keeps cancellation during driver removal.

## Sync and build

Preparation includes the charging, stylus and panel controls. For local DAX integration, stage the factory files after preparation and before lunch. [Device controls and audio](optional/README.md)

~~~bash
export PAD="$PWD"
export STOCK=/absolute/path/to/raw-images
mkdir -p ~/android/xt2575-4
cd ~/android/xt2575-4
repo init --standalone-manifest -u "file://$PAD/manifest.xml" --git-lfs
repo sync -c -j4
python3 "$PAD/check-sources.py"
# First development checkout only. For an existing key, omit the flag.
bash "$PAD/prepare.sh" "$STOCK" --new-development-key
export BUILD_DATETIME="${SOURCE_DATE_EPOCH:?Set SOURCE_DATE_EPOCH to the release Unix timestamp}"
export BUILD_HOSTNAME=xt2575-build BUILD_USERNAME=android
export BUILD_NUMBER="$BUILD_DATETIME"
source build/envsetup.sh
lunch lineage_sycamore_row_5G-cp2a-userdebug
product=out/target/product/sycamore_row_5G
# Make reads the build ID from a file outside its dependency graph. Regenerate
# these outputs on a version change, including retries of interrupted builds.
rm -f "$product/boot.img" "$product/dtbo.img" "$product/vendor/build.prop" "$product/misc_info.txt"
m -j3 kernel
inputs=device/lenovo/sycamore_row_5G-kernel
ramdisk="$inputs/modules/vendor_ramdisk"
usb=$(mktemp -d "$PWD/out/xt2575-usb-$BUILD_NUMBER.XXXXXXXX")
# Preserve the stock input for later revisions in this checkout.
if [ ! -d out/xt2575-stock-ramdisk ]; then
    cp -a "$ramdisk" out/xt2575-stock-ramdisk
fi
(
    export PATH="$PWD/prebuilts/clang/host/linux-x86/clang-r596125/bin:$PWD/prebuilts/kernel-build-tools/linux-x86/bin:$PATH"
    bash "$PAD/build-typec.sh" "$VENDOR_KERNEL" "$product/obj/KERNEL_OBJ" out/xt2575-stock-ramdisk "$usb/driver"
)
install -m644 "$usb/driver/tcpc_wusb3812.ko" "$ramdisk/tcpc_wusb3812.ko"
m -j3 otatools-package target-files-package check_target_files_vintf checkvintf
target="$product/obj/PACKAGING/target_files_intermediates/lineage_sycamore_row_5G-target_files.zip"
python3 "$PAD/check-target.py" "$target" --typec-module "$usb/driver/tcpc_wusb3812.ko" --avb-key vendor/lineage-priv/keys/avb.pem
python3 "$PAD/verify-hardware.py" "$target" --aapt2 out/host/linux-x86/bin/aapt2
out/host/linux-x86/bin/check_target_files_vintf -v -p out/host/linux-x86 "$target"
~~~

The pinned manifest includes the device projects. The smaller xt2575-4.xml is an alternative local manifest for maintainers tracking the moving lineage-24.0 branch. Use one manifest method per checkout. The revision check compares Git HEADs and the preparation script checks for local changes in the seven projects it modifies.

Preparation runs once. It stages extraction, checks the contents of 401 kernel inputs and 2,507 vendor files, applies fourteen patches, selects the stock Wi-Fi configuration for this target and prints the AVB public key fingerprint. Restore the existing key at `vendor/lineage-priv/keys/avb.pem` before preparing a subsequent checkout. Only `--new-development-key` permits creation of a missing key. Compare the fingerprint with your previous record. For each new release, start at the BUILD_DATETIME export so the build fingerprint and timestamp identify the same revision. Keep both values for retries of that revision. Protect vendor/lineage-priv/keys and keep the extracted files local. [Device patch](xt2575-4.patch) · [Updater patch](offline-updates.patch) · [Animation timestamps](bootanimation.patch) · [Wi-Fi patch](wifi.patch) · [Power patch](power.patch) · [App zygote UID allocation](app-zygote.patch) · [Boot metadata](boot-control.patch) · [UFS boot region](boot-region.patch) · [Hardware controls](controls.patch) · [Vendor handler compatibility](vendor-handler.patch) · [Thermal calibration](display-power.patch) · [Voice DSP](voice.patch) · [Vendor services](services.patch) · [Boot cleanup](cleanup.patch)

The USB-C build compares the imported symbol versions with the stock driver, checks both callbacks and verifies the stripped module against a tested reference after excluding its linker build ID. Each run uses a fresh driver directory so a retry preserves the previous output. The package check compares the checked module byte for byte with the vendor ramdisk entry.

The package check also looks up `bool/config_face_enroll_hal_owns_camera` in the compiled Settings resources and checks that the vendor overlay enables it. After booting the matching vendor image, verify the mapping with `adb shell cmd overlay lookup com.android.settings com.android.settings:bool/config_face_enroll_hal_owns_camera`. Expect `true`. Enrollment and authentication require a separate device test.

The target check uses the checkout’s Linux dexdump to verify the UID policy guard inside the compiled ProcessList allocator in services.jar. Use --dexdump to specify another path. It compares the embedded project revisions with `manifest.xml` and the AVB footer arguments with `ro.build.fingerprint`. It also compares the fingerprint, build timestamp and incremental version in ten partition property files. Keep the pinned manifest beside `check-target.py`. When updating the snapshot, regenerate the manifest and start with an empty output directory. An incremental build can reuse a previous revision’s manifest or AVB arguments. The boot animation generator omits PNG date and time chunks to keep the frame data reproducible.

The AVB check extracts 14 images into a temporary directory and verifies the signing key, chain locations and SHA-256 coverage. Allow 12 GiB of temporary disk space. Confirm that checkvintf reports COMPATIBLE. Its ZIP reader scans a subset of the archive and may log missing boot image properties.

The development build reports test-keys. LineageOS sets `PRODUCT_NOT_DEBUGGABLE_IN_USERDEBUG` in `vendor/lineage/config/common.mk`, so the checker expects `ro.debuggable=0`. The AVB key alone does not sign APKs, APEXes or OTAs. A binary release needs its own signing inventory, verification of recovery trust and AVB chains, appropriate redistribution rights, and device testing. Full CTS and VTS qualification remains open. [Android release signing](https://source.android.com/docs/core/ota/sign_builds)

## Re-extracting vendor files

From the prepared Android checkout, run the pinned LineageOS extract-utils against a matching installation. Set SOURCE to a dump directory containing vendor/, a target-files ZIP or `adb` for a single attached device with root-capable ADB. The upstream ADB backend requests adb root. Choose a new output directory outside the checkout.

~~~bash
python3 "$PAD/extract-lineage.py" "$SOURCE" "$HOME/xt2575-vendor-check"
~~~

On a device with shell access to su, set serial to the USB serial shown by adb devices and use the following command. It reads only paths listed in proprietary-files.txt and checks each archive entry before copying its contents.

~~~bash
python3 "$PAD/extract-lineage.py" adb-su "$HOME/xt2575-vendor-check" --serial "$serial"
~~~

The tool stages the extraction in a temporary tree and publishes the vendor directory after verifying its contents. It checks 2,499 vendor files and four build files byte for byte. Four resource-only APKs receive new signatures during packaging. The comparison checks their manifests and resources and rejects unexpected entries. The target-files and dump paths were tested using build 1797746008. The adb-su capture and Linux extraction stages were tested separately on build 1797793579. Keep the original firmware inputs for the kernel modules, DTB, DTBO and Wi-Fi configuration.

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
