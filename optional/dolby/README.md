# XT2575-4 optional DAX integration

Use a separate private LineageOS 24.0 build directory. Prepare the standard tree first. Extract the XT2575-4 696ccc_021 vendor and system_ext images with fsck.erofs into separate directories outside the checkout. Set DOLBY to this directory and STAGE to a new path outside the source tree.

~~~bash
python3 "$DOLBY/../stage.py" device/lenovo/sycamore_row_5G "$STAGE" --dolby "$VENDOR_DUMP" "$SYSTEM_EXT_DUMP"
~~~

Mount the staged tree at /src/device/lenovo/sycamore_row_5G in the private build container. The staged tree contains proprietary files. Keep it outside Git. Use a separate out directory and a new build timestamp for release builds. Run the standard build and signing steps, then check both the base and signed target-files archives.

~~~bash
python3 "$DOLBY/verify.py" "$TARGET_FILES" --apksigner "$APKSIGNER"
~~~

The stock persistent DAX service uses platform APIs and receives the build's platform signature. The Sound settings activity and optional Quick Settings tile control the global DAP effect. The profile IDs follow the default group in vendor/etc/dolby/dax-default.xml. The Music speaker equalizer uses ten controls for twenty bands. It checks the active route and reads back the gains after applying a change.

## Device acceptance

Use a test environment with the matching vendor, system_ext and compiled SELinux policy. A system-only guest on the original vendor cannot exercise the new HAL policy. Check enforcing mode, dms-hal-2-0, IDms/default registration, the DAX process and AVC logs. During stereo playback verify the DAP UUID 9d4921da-8225-4f29-aefa-39537a04bcaa on the output mix, toggle it and read back each profile. Check persistence after reboot, speaker output, wired and Bluetooth routing, microphone capture, calls and coexistence with AudioFX. Record results separately for the signed build.

The factory client targets API 36 and uses the platform_app_36 SELinux domain. Apply the vendor AHandler compatibility patch through prepare.sh before building the device tree. An older factory handler places a map at the offset used by Android 17 for message delivery timing. Verify repeated stereo output with volume changes and check the vendor audio HAL PID across sessions. Confirm DAP and Music Listener during playback and check the AudioFX master switch for each output route.
