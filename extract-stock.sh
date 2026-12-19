#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Stock build 696ccc_021. Offsets below apply only to these pinned images.
set -euo pipefail
checksums=$(cd "$(dirname "$0")" && pwd)/stock.sha256
stock=$(cd "${1:?stock directory}" && pwd)
out=${2:?output directory}
[[ ! -e "$out" ]] || { echo 'Choose a new output directory' >&2; exit 1; }
(cd "$stock" && sha256sum -c "$checksums")
stage=$(mktemp -d "$(dirname "$out")/.extract.XXXXXXXX")
trap 'rm -rf -- "$stage"' EXIT
boot=$stock/vendor_boot_a.img
kernel=$stage/output/kernel
mkdir -p "$kernel/dtb" "$kernel/modules" "$stage/ramdisk"
fsck.erofs --extract="$stage/output/vendor" "$stock/vendor_a.img"
fsck.erofs --extract="$stage/dlkm" "$stock/vendor_dlkm_a.img"
cp "$stock/dtbo_a.img" "$kernel/dtbo.img"
# Header v4, 4096-byte pages, one LZ4 ramdisk fragment, followed by DTB.
dd if="$boot" bs=4096 skip=1 count=6695 2>/dev/null > "$stage/ramdisk.lz4"
truncate -s 27421915 "$stage/ramdisk.lz4"
dd if="$boot" bs=4096 skip=6696 count=47 2>/dev/null > "$kernel/dtb/stock.dtb"
truncate -s 192119 "$kernel/dtb/stock.dtb"
(cd "$stage/ramdisk" && lz4 -dc ../ramdisk.lz4 | cpio -id 'lib/modules/*')
copy_modules() {
    local src=$1 dest=$kernel/modules/$2
    mkdir "$dest"
    cp "$src"/*.ko "$src/modules.load" "$dest/"
    [[ $(find "$dest" -name '*.ko' | wc -l) -eq $3 ]]
}
copy_modules "$stage/dlkm/lib/modules" vendor_dlkm 193
copy_modules "$stage/ramdisk/lib/modules" vendor_ramdisk 203
cp "$stage/ramdisk/lib/modules/modules.load.recovery" "$kernel/modules/vendor_ramdisk/"
mv "$stage/output" "$out"
