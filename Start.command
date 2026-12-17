#!/bin/bash
set -eu
cd "$(dirname "$0")"
export ANDROID_HOME="${ANDROID_HOME:-$HOME/Library/Android/sdk}"
export PATH="$ANDROID_HOME/platform-tools:$ANDROID_HOME/emulator:$PATH"
export PYTHONDONTWRITEBYTECODE=1
if ! adb devices | grep -Eq '^emulator-[0-9]+[[:space:]]+device'; then
  avd=$(emulator -list-avds | grep -x CrashLens_API30 || true)
  if [ -z "$avd" ]; then
    echo "请先在 Android Studio 启动一个专用测试模拟器。"
    exit 1
  fi
  echo "正在启动 Android 模拟器…"
  emulator -avd CrashLens_API30 -no-snapshot -gpu swiftshader -no-boot-anim >"$(mktemp -t crashlens)" 2>&1 &
  pid=$!
  for ((i=0; i<120; i++)); do
    if [ "$(adb -e shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')" = 1 ]; then break; fi
    kill -0 "$pid" || exit 1
    sleep 1
  done
  adb -e shell input keyevent 82
fi
exec python3 code/android/dashboard.py
