#!/bin/bash
set -eu
cd "$(dirname "$0")"
sdk=${ANDROID_HOME:-$HOME/Library/Android/sdk}
export PATH="${JAVA_HOME:+$JAVA_HOME/bin:}$sdk/build-tools/35.0.0:$PATH"
jar="$sdk/platforms/android-35/android.jar"
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
mkdir "$d/classes"
javac --release 11 -g -cp "$jar" -d "$d/classes" MainActivity.java
d8 --min-api 24 --lib "$jar" --output "$d" "$d"/classes/edu/crashlens/split/*.class
aapt package -f -M AndroidManifest.xml -I "$jar" -F "$d/base.apk"
(cd "$d" && zip -q base.apk classes.dex)
zipalign -f 4 "$d/base.apk" "$d/aligned.apk"
keytool -genkeypair -alias demo -keyalg RSA -keystore "$d/key.p12" -storepass android -validity 3650 -dname CN=CrashLens
apksigner sign --ks "$d/key.p12" --ks-pass pass:android --v4-signing-enabled false --out SplitBill.apk "$d/aligned.apk"
apksigner verify SplitBill.apk
