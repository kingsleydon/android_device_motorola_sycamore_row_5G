#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0
# Build only. Uses a prepared GKI object tree and the matching vendor exports.
set -euo pipefail
if [[ $# != 4 ]]; then
    echo 'Usage: build-typec.sh kernel-5.15 KERNEL_OBJ vendor_ramdisk output-dir' >&2
    exit 2
fi
vendor=$(realpath "$1")
obj=$(realpath "$2")
modules=$(realpath "$3")
out=$(realpath -m "$4")
mkdir "$out"
work=$(mktemp -d "$out/build.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
rel=drivers/misc/mediatek/typec/tcpc
driver=$work/$rel
name=tcpc_wusb3812
stock=$modules/$name.ko
printf '%s  %s\n' \
    35ba69e2d23a2319fa34411c4cf9bd1805aa333e29446aafd79aecc70c933f0e "$stock" \
    7cce940bc246811ceb3fd7849b384f2cef51261d1252f5a5f90226b1e44de8a6 "$vendor/$rel/$name.c" | sha256sum -c -
mkdir -p "$driver/linux" "$work/drivers/power/supply"
cp -R "$vendor/$rel/inc" "$vendor/$rel/$name.c" "$driver/"
cp "$vendor/include/linux/hqsysfs.h" "$driver/linux/"
cp "$vendor/drivers/power/supply/charger_class.h" "$work/drivers/power/supply/"
patch -F0 -d "$work" -p1 < "$(dirname "$0")/wusb3812.patch"
cat > "$driver/Makefile" <<'MAKE'
obj-m := tcpc_wusb3812.o
ccflags-y += -I$(src) -DCONFIG_RT_REGMAP=1 -DCONFIG_TCPC_CLASS_MODULE=1
ccflags-y += -DCONFIG_HQ_SYSFS_SUPPORT_MODULE=1 -DCONFIG_USB_POWER_DELIVERY=1
ccflags-y += -DCONFIG_PD_DBG_INFO_MODULE=1 -DCONFIG_MTK_TYPEC_WATER_DETECT=1
MAKE
for provider in hqsysfs tcpc_class pd_dbg_info; do
    modprobe --show-exports "$modules/$provider.ko" |
        awk -v p="$provider" '{printf "%s\t%s\t%s\tEXPORT_SYMBOL_GPL\t\n",$1,$2,p}'
done > "$work/vendor.symvers"
make -C kernel/lenovo/mt6835 O="$obj" M="$driver" ARCH=arm64 LLVM=1 LLVM_IAS=1 \
    CROSS_COMPILE=aarch64-linux-gnu- KBUILD_EXTRA_SYMBOLS="$work/vendor.symvers" modules
llvm-strip --strip-debug -o "$work/$name.ko" "$driver/$name.ko"
modprobe --show-modversions "$stock" | sort > "$work/stock.versions"
modprobe --show-modversions "$work/$name.ko" | sort > "$work/built.versions"
test -s "$work/stock.versions"
diff -u "$work/stock.versions" "$work/built.versions"
llvm-objdump -dr --disassemble-symbols=wusb3812_hreset_dwork_handler "$work/$name.ko" > "$work/handler"
grep -F '<wusb3812_hreset_dwork_handler>:' "$work/handler"
if grep -F 'cancel_delayed_work_sync' "$work/handler"; then
    exit 1
fi
llvm-objdump -dr --disassemble-symbols=wusb3812_i2c_remove "$work/$name.ko" | grep -F 'cancel_delayed_work_sync'
# Compare the stripped ELF with the device-tested build. Linker IDs vary by path.
llvm-objcopy --remove-section=.note.gnu.build-id "$work/$name.ko" "$work/compare.ko"
printf '%s  %s\n' 21bb5dc96c3d06ca8120afe5e525c83ec582f6cec0193e687fc516f71c132cd5 \
    "$work/compare.ko" | sha256sum -c -
mv "$work/$name.ko" "$out/"
sha256sum "$out/$name.ko"
