#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p samples
sample() {
    ffmpeg -nostdin -y -loglevel error -f lavfi -i 'nullsrc=size=352x288,format=yuv420p,geq=128:128:128' \
        -frames:v 1 -c:v "$1" -f "$2" "samples/$3"
}
sample libaom-av1 ivf av1.ivf
sample libvpx-vp9 ivf vp9.ivf
sample h263 h263 h263.frame
sample mpeg4 m4v m4v.frame
