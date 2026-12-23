#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Run once from the root of a freshly synced LineageOS checkout.
set -euo pipefail
pad=$(cd "$(dirname "$0")" && pwd)
stock=$(cd "${1:?Usage: prepare.sh STOCK_DIRECTORY}" && pwd)
tree=device/lenovo/sycamore_row_5G
vendor=vendor/lenovo/sycamore_row_5G
wifi=hardware/mediatek/wlan/config/xt2575.conf
key=vendor/lineage-priv/keys/avb.pem
if [[ $# -gt 2 || ( $# -eq 2 && $2 != --new-development-key ) ]]; then
    echo 'Usage: prepare.sh STOCK_DIRECTORY [--new-development-key]' >&2
    exit 1
fi
if [[ ! -f "$key" && ${2:-} != --new-development-key ]]; then
    echo "Restore $key or explicitly request --new-development-key for a fresh development build" >&2
    exit 1
fi

[[ -f build/envsetup.sh && -d tools/extract-utils ]] || { echo 'Expected Android source root' >&2; exit 1; }
exec 9< .
flock -n 9 || { echo 'Another preparation is in progress' >&2; exit 1; }
for path in "$tree-kernel" "$vendor" "$wifi" "$tree/controls"; do
    if [[ -e "$path" || -L "$path" ]]; then
        echo "Already present: $path. Reuse the prepared checkout or start from a clean one." >&2
        exit 1
    fi
done
for project in "$tree" hardware/interfaces hardware/mediatek vendor/lineage frameworks/native frameworks/base frameworks/av; do
    changes=$(git -C "$project" status --porcelain)
    if [[ -n "$changes" ]]; then
        echo "Local changes in $project" >&2
        exit 1
    fi
done
device_patches=("$pad/controls.patch" "$pad/display-power.patch" "$pad/voice.patch" "$pad/services.patch" "$pad/cleanup.patch")
git -C "$tree" apply --check "$pad/xt2575-4.patch"
git -C frameworks/av apply --check "$pad/vendor-handler.patch"
git -C frameworks/native apply --check "$pad/power.patch"
git -C frameworks/base apply --check "$pad/app-zygote.patch"
git -C hardware/interfaces apply --check "$pad/boot-control.patch"
mediatek_patches=("$pad/wifi.patch" "$pad/boot-region.patch")
git -C hardware/mediatek apply --check "${mediatek_patches[@]}"
lineage_patches=("$pad/offline-updates.patch" "$pad/bootanimation.patch")
git -C vendor/lineage apply --check "${lineage_patches[@]}"

# extract-utils derives its output root from the library's physical location.
# Stage it separately so a failed extraction cannot leave a partial vendor tree.
work=$(mktemp -d "$PWD/device/lenovo/.xt2575.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
bash "$pad/extract-stock.sh" "$stock" "$work/dump"
mkdir -p "$work/$tree" "$work/tools/extract-utils"
ln -s "$PWD/prebuilts" "$work/prebuilts"
cp -a tools/extract-utils/extract_utils "$work/tools/extract-utils/"
git -C "$tree" archive HEAD | tar -x -C "$work/$tree"
(
    cd "$work/$tree"
    git init -q
    git apply "$pad/xt2575-4.patch"
    git apply "${device_patches[@]}"
    cd "$work"
    PYTHONPATH=tools/extract-utils python3 "$tree/extract-files.py" "$work/dump"
)
check_tree() {
    local actual
    actual=$(cd "$1" && find . -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum)
    if [[ ${actual%% *} != "$2" ]]; then
        echo "Unexpected extracted files in $1 (digest ${actual%% *})" >&2
        exit 1
    fi
}
check_tree "$work/dump/kernel" 04e869790dba38d660ad3073a5fb51469f36509b18673839db47cbb94ab5a74b
check_tree "$work/$vendor" 9e10e18baac9ef35ceb2d339af46bc966e54148d29cc0f935e24f8c5c01a0a1b
cp -a "$pad/hardware" "$work/controls"
if [[ ! -e "$key" && ! -L "$key" ]]; then
    (umask 077 && openssl genrsa -traditional -out "$work/avb.pem" 4096)
    mkdir -p "$(dirname "$key")"
    mv -n "$work/avb.pem" "$key"
fi
openssl rsa -in "$key" -passin pass: -noout -check >/dev/null
echo 'AVB public key SHA-256 (DER SubjectPublicKeyInfo)'
openssl pkey -in "$key" -passin pass: -pubout -outform DER | sha256sum
mkdir -p "$(dirname "$vendor")"
# All writes below are to previously checked clean paths. Restore them if
# a later step fails, retaining the developer's AVB key for the next run.
rollback() {
    if [[ ! -d "$work/$vendor" && -d "$vendor" ]]; then
        mv -T "$vendor" "$work/$vendor"
    fi
    if [[ ! -d "$work/dump/kernel" && -d "$tree-kernel" ]]; then
        mv -T "$tree-kernel" "$work/dump/kernel"
    fi
    if [[ -f "$work/handler-applied" ]]; then
        git -C frameworks/av apply -R "$pad/vendor-handler.patch"
    fi
    if [[ -f "$work/zygote-applied" ]]; then
        git -C frameworks/base apply -R "$pad/app-zygote.patch"
    fi
    if [[ -f "$work/power-applied" ]]; then
        git -C frameworks/native apply -R "$pad/power.patch"
    fi
    if [[ -f "$work/mediatek-applied" ]]; then
        rm -f -- "$wifi"
        git -C hardware/mediatek apply -R "${mediatek_patches[@]}"
    fi
    if [[ -f "$work/interfaces-applied" ]]; then
        git -C hardware/interfaces apply -R "$pad/boot-control.patch"
    fi
    if [[ -f "$work/lineage-applied" ]]; then
        git -C vendor/lineage apply -R "${lineage_patches[@]}"
    fi
    if [[ -f "$work/controls-applied" ]]; then
        git -C "$tree" apply -R "${device_patches[@]}"
    fi
    git -C "$tree" apply -R "$pad/xt2575-4.patch"
}
git -C "$tree" apply "$pad/xt2575-4.patch"
trap 'set +e; rollback; rm -rf -- "$work"' EXIT
git -C "$tree" apply "${device_patches[@]}"
touch "$work/controls-applied"
git -C vendor/lineage apply "${lineage_patches[@]}"
touch "$work/lineage-applied"
git -C hardware/interfaces apply "$pad/boot-control.patch"
touch "$work/interfaces-applied"
git -C hardware/mediatek apply "${mediatek_patches[@]}"
touch "$work/mediatek-applied"
git -C frameworks/native apply "$pad/power.patch"
touch "$work/power-applied"
git -C frameworks/base apply "$pad/app-zygote.patch"
touch "$work/zygote-applied"
git -C frameworks/av apply "$pad/vendor-handler.patch"
touch "$work/handler-applied"
cp "$work/dump/vendor/etc/wifi/wpa_supplicant.conf" "$wifi"
mv -T "$work/dump/kernel" "$tree-kernel"
mv -T "$work/$vendor" "$vendor"
mv -T "$work/controls" "$tree/controls"
trap 'rm -rf -- "$work"' EXIT
echo 'XT2575-4 device tree and stock inputs ready'
