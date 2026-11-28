#!/bin/sh
set -eu

# GNU Make runs recursive recipes even in dry-run, question, or touch mode.
makeflags=${MAKEFLAGS-}
case ${makeflags%% *} in
    -*) ;;
    *[nqt]*) exit 0 ;;
esac

adb=$1
shift
if [ "$adb" = adb ] && ! command -v adb >/dev/null; then
    for sdk in "${ANDROID_HOME:-}" "${ANDROID_SDK_ROOT:-}"; do
        if [ -n "$sdk" ] && [ -x "$sdk/platform-tools/adb" ]; then
            adb=$sdk/platform-tools/adb
            break
        fi
    done
fi
if ! command -v "$adb" >/dev/null; then
    printf '%s\n' 'adb is required. Install Android platform-tools or set ADB to the adb executable.' >&2
    exit 1
fi

serial=${ANDROID_SERIAL:-}
if [ -z "$serial" ]; then
    if ! devices=$("$adb" devices -l); then
        printf '%s\n' 'Could not contact adb. Run adb devices -l from a terminal with access to your Android device.' >&2
        exit 1
    fi
    serial=$(printf '%s\n' "$devices" | awk '$2 == "device" { print $1 }')
    case $serial in
        '')
            printf '%s\n' 'No authorized Android device is online. Unlock your phone, authorize USB debugging, and check adb devices -l.' "$devices" >&2
            exit 1 ;;
        *'
'*)
            printf '%s\n' 'Multiple Android devices are online. Set ANDROID_SERIAL to one of the serials below.' "$serial" >&2
            exit 1 ;;
    esac
fi
if ! state=$("$adb" -s "$serial" get-state) || [ "$state" != device ]; then
    printf 'Android device %s is unavailable. Check adb devices -l.\n' "$serial" >&2
    exit 1
fi

"$@"
apk=var/tmp/yhwh/mobile/yhwh-debug.apk
if [ ! -s "$apk" ]; then
    printf 'Android build produced no APK at %s.\n' "$apk" >&2
    exit 1
fi
"$adb" -s "$serial" install -r "$apk"
if ! result=$("$adb" -s "$serial" shell am start -S -W -a android.intent.action.MAIN \
    -c android.intent.category.LAUNCHER -n com.thedynamiclinker.yhwh/.MainActivity 2>&1) ||
    ! printf '%s\n' "$result" | grep -q '^Status: ok[[:space:]]*$'; then
    printf '%s\n' "$result" >&2
    printf 'Android could not confirm the launch. Check adb -s %s logcat -b crash -d.\n' "$serial" >&2
    exit 1
fi
printf '%s\n' "$result"
