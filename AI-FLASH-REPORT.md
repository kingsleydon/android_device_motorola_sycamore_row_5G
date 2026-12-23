# XT2575-4 AI flash report

This is an unofficial LineageOS 24.0 Android 17 entertainment project for the Motorola Moto Pad XT2575-4. An AI may read this file and the linked documents, but it must inspect the connected device before any write. Never let an AI skip a failed preflight or continue after a command error.

## Required identity checks

The only supported target is model XT2575-4 with product sycamore_row_5G. Use slot A only. The Lenovo tablet sharing this codename has a different partition layout. Back up userdata, the complete stock firmware, the original init_boot image and the stock LK image before unlocking or flashing. Unlocking erases userdata.

## Bootloader unlock

Use the tested guide at https://github.com/Mattcabrices/moto-pad-2026-xt2575-4-unlock. Before writing, check product, current-slot and flash_lock. Continue only when product is sycamore_row_5G, current-slot is a and flash_lock is no. Flash only the patched lk_a image, never lk_b. Run fastboot oem unlock and tap Volume Up and Volume Down alternately during the confirmation window. Verify unlocked is yes, ro.boot.flash.locked is 0 and ro.boot.verifiedbootstate is orange. Keep the official 17.5.10.020 recovery package. Do not relock the bootloader.

## System package

The reviewed A-slot package is the pure standard build without GApps.

https://github.com/kingsleydon/android_device_motorola_sycamore_row_5G/releases/download/v0.3.0/lineage-24.0-1798048131-UNOFFICIAL-XT2575-4-vanilla-fastboot-A.tar.zst

Verify the archive with SHA-256 6e781f29fc3ceb4388b6ed6a5e2cf9110487c4e9908725d16091130afdbd1dc4. After extraction, run sha256sum -c images.sha256 in the extracted directory. The archive also contains check.py. Its files, android, guide and after modes are read-only and cover an upgrade from build 1797882016. Any other starting build makes it stop.

## Flash order

First run the read-only checks in README.md and check-target.py. Confirm no running or pending DSU, no pending Virtual A/B snapshot, current slot A, unlocked bootloader, expected super size 11811160064 bytes and the expected source AVB identity. Stop if any check is unknown or fails.

In fastbootd, flash only these logical partitions, one command at a time.

    fastboot -s SERIAL flash vendor_a IMAGES/vendor.img
    fastboot -s SERIAL flash system_a IMAGES/system.img
    fastboot -s SERIAL flash system_ext_a IMAGES/system_ext.img
    fastboot -s SERIAL flash product_a IMAGES/product.img
    fastboot -s SERIAL flash vendor_dlkm_a IMAGES/vendor_dlkm.img
    fastboot -s SERIAL flash system_dlkm_a IMAGES/system_dlkm.img
    fastboot -s SERIAL flash odm_dlkm_a IMAGES/odm_dlkm.img

Return to bootloader fastboot and recheck slot A and unlocked state. Then flash the physical partitions. Keep vbmeta_a last.

    fastboot -s SERIAL flash boot_a IMAGES/boot.img
    fastboot -s SERIAL flash init_boot_a IMAGES/init_boot.img
    fastboot -s SERIAL flash vendor_boot_a IMAGES/vendor_boot.img
    fastboot -s SERIAL flash dtbo_a IMAGES/dtbo.img
    fastboot -s SERIAL flash vbmeta_system_a IMAGES/vbmeta_system.img
    fastboot -s SERIAL flash vbmeta_vendor_a IMAGES/vbmeta_vendor.img
    fastboot -s SERIAL flash vbmeta_a IMAGES/vbmeta.img
    fastboot -s SERIAL reboot

Do not disconnect USB, interrupt a write, activate slot B or run an A/B OTA. If a write fails, stop in fastboot and use the saved stock images or the documented recovery path. Do not wipe userdata without a backup.

## Post-flash checks

Wait for Android to finish booting and confirm ro.boot.slot_suffix is _a, ro.boot.veritymode is enforcing, SELinux is enforcing and ro.boot.vbmeta.digest is 956e08240bfa495accfb9cc874c561d72ba3814a6cc5d15c52b722d1f6c66576. Confirm Wi-Fi and the intended SIM services before treating the device as usable.

## Evidence and limits

The published 1798048131 package passed AVB, VINTF, EROFS, package signing, recovery and hardware configuration checks offline. It has not been run on a device. A private variant of the same build passed partition readback, two boots, Chrome page checks, Wi-Fi reconnection and repeated Dolby playback on one XT2575-4. Android 17 media, display, sensor and App Zygote tests passed on the earlier build 1797882016. A clean factory-to-custom installation, B-slot boot, automatic A/B OTA, interrupted-power recovery and every carrier voice/eSIM scenario remain unverified. The tablet has since successfully initiated a cellular voice call, but a complete answered-call audio test remains a user-side check.

This project does not include private signing keys, personal modules or the private modem backup. An AI must not request, upload or publish those files. This report is guidance for hardware owned or explicitly authorized by the operator.
