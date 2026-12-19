# Building LineageOS 24.0 for the Motorola Moto Pad (XT2575-4)

## Prerequisites

Use a Linux x86-64 LineageOS build host with Git LFS, Repo (tested with v2.75), Python 3.12, GNU coreutils, util-linux, tar, cpio, lz4, erofs-utils and OpenSSL 3. Allow extra memory for full kernel LTO. The reference build linked the kernel separately under memory pressure. Use a case-sensitive filesystem and absolute paths without spaces. [Android build environment](https://source.android.com/docs/setup/start/requirements)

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
source build/envsetup.sh
lunch lineage_sycamore_row_5G-cp2a-userdebug
m -j3 otatools-package target-files-package
product=out/target/product/sycamore_row_5G
target="$product/obj/PACKAGING/target_files_intermediates/lineage_sycamore_row_5G-target_files.zip"
python3 "$PAD/check-target.py" "$target"
out/host/linux-x86/bin/check_target_files_vintf -p out/host/linux-x86 "$target"
~~~

The pinned manifest includes the device projects. The smaller xt2575-4.xml is an alternative local manifest for maintainers tracking the moving lineage-24.0 branch. Use one manifest method per checkout. The revision check compares Git HEADs and the preparation script checks for local changes in the three projects it modifies.

Preparation runs once. It stages extraction, checks the contents of 401 kernel inputs and 2,508 vendor files, applies both patches, installs the stock Wi-Fi configuration and creates a local AVB key if needed. For a rebuild, resume at the envsetup step. Protect vendor/lineage-priv/keys and keep the extracted files local. [Device patch](xt2575-4.patch) · [Updater patch](offline-updates.patch)

The development build reports test-keys. The AVB key alone does not sign APKs, APEXes or OTAs. A binary release needs its own signing inventory, verification of recovery trust and AVB chains, appropriate redistribution rights, and device testing. Full CTS and VTS qualification remains open. [Android release signing](https://source.android.com/docs/core/ota/sign_builds)

## Hardware configuration

The device tree configures the panel, ambient light sensor, charger, USB-C controller and cellular interfaces. Both CPU policies use 0 µs up and 22,000 µs down rate limits. The Wi-Fi receive reorder timeout is 50 ms. Stock frequency limits and thermal controls apply.

## Optional device probe

From the built Android checkout, use FFmpeg with libaom-av1 and libvpx-vp9, and one connected device. The probe uses synthetic frames and a temporary Android Keystore key. Look for a codec result for each of the seven formats and check each reported error independently. This checks one frame per format. DRM, HDR, streaming and sustained throughput require other tests.

~~~bash
bash "$PAD/probe/samples.sh"
bash "$PAD/probe/build.sh"
adb install "$PAD/probe/probe.apk"
adb shell am instrument -w local.xt2575.probe/.Probe
adb uninstall local.xt2575.probe
~~~
