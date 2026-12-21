#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
src=$(cd "$(dirname "$0")" && pwd)
sdk=$PWD/prebuilts/sdk/36/public/android.jar
export JAVA_HOME=$PWD/prebuilts/jdk/jdk21/linux-x86
export PATH=$JAVA_HOME/bin:$PWD/out/host/linux-x86/bin:$PATH
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
javac --release 17 -classpath "$sdk" -d "$work" "$src/Probe.java"
d8 --lib "$sdk" --min-api 31 --output "$work" "$work/local/xt2575/probe/Probe.class"
aapt2 link -A "$src/samples" -I "$sdk" --manifest "$src/AndroidManifest.xml" -o "$work/probe.apk"
zip -qj "$work/probe.apk" "$work/classes.dex"
keytool -genkeypair -alias probe -keyalg RSA -dname CN=Probe -validity 2 -keystore "$work/key" -storepass temporary
java -jar "$PWD/prebuilts/sdk/tools/linux/lib/apksigner.jar" sign \
    --ks "$work/key" --ks-pass pass:temporary --out "$src/probe.apk" "$work/probe.apk"
