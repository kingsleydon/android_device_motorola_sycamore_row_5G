# XT2575-4 device controls and audio

The standard preparation step installs the device controls in the common tree for Motorola XT2575-4 firmware 696ccc_021. Use the same hardware base for builds with personal add-ons. Run the hardware check on both the development and signed target files.

~~~bash
python3 "$PAD/verify-hardware.py" "$target" --aapt2 out/host/linux-x86/bin/aapt2
~~~

## Hardware controls

The hall_irq key layout maps cover near and far events to Android Sleep and Wake Up. Check that InputReader selects /vendor/usr/keylayout/hall_irq.kl and test a physical cover in both directions. The stylus reports pressure, tilt, hover and two buttons. Check real pen input and attach the magnetic keyboard before testing its hotkeys.

The vendor image declares the MediaTek RISC-V VOW feature. Check the sound trigger service, loaded VOW engines and DSP handles separately from assistant enrollment and screen-off recognition. The thermal service has read access to the calibration provider at 11c10000.efuse/mtk-devinfo0/nvmem. Verify its label and check early boot denials after changing kernels.

The health service implements LineageOS IChargingControl v2 in limit mode. LineageParts supplies a 70–100 percent slider. A request for 100 percent disables the limit. The MM8013 gauge stores the restart and stop thresholds in one nonvolatile register. The service checks existing protection and bypass policies, skips duplicate writes and reads back changes. Setting a limit below the current level may suspend input until the battery reaches the requested level. Disable the limit before moving to firmware without this control.

The touch service implements IStylusMode v1. The panel service uses the built-in display rotation for Himax edge rejection and observes Android's double-tap-to-wake setting. It reads the current wake state before changing it because repeated writes change the IRQ wake reference count. Test on a Himax panel. Other panel controllers need separate qualification.

Verify charging stop, restart, reset and unplug behavior on hardware. Check all four rotations after sleep, a physical pen, double tap while asleep and idle drain. Confirm the active framework overlay and service registrations under enforcing SELinux. A component build alone cannot qualify these behaviors.

Driver references are pinned to the [MM8013 battery driver](https://github.com/BobTheBlinker/android_kernel_motorola_mt6835/blob/0dda0bbb53edbe539105a849fb89d1ceecb39c43/kernel-5.15/drivers/power/supply/mm8013.c), [Himax panel controls](https://github.com/BobTheBlinker/android_kernel_motorola_mt6835/blob/0dda0bbb53edbe539105a849fb89d1ceecb39c43/kernel-5.15/drivers/input/touchscreen/HX83102J/himax_debug.c) and [Himax wake gesture driver](https://github.com/BobTheBlinker/android_kernel_motorola_mt6835/blob/0dda0bbb53edbe539105a849fb89d1ceecb39c43/kernel-5.15/drivers/input/touchscreen/HX83102J/himax_common.c).

## Local audio integration

For local builds, stage DAX once on the prepared common tree before signing or adding personal packages. Use --hardware only to migrate an older prepared device tree. This option needs proprietary components from the owner's factory images. Only source code, build configuration and hashes belong in the source archive. Keep the staged directory and resulting images private. [DAX build and validation](dolby/README.md)
