# YHWH Health

The Android walking app shows today’s steps and estimated distance alongside
YHWH’s latest message. Tap **Start tracking** and allow physical activity and
notifications. The phone needs a hardware step counter or step detector.

Distance uses 0.75 metres per step. The daily count rolls over at local midnight.
Tracking continues with the screen off and resumes after a reboot while enabled.
Some phones batch step readings until the device wakes, which can delay updates.
Use **Stop tracking** in the app or in the ongoing Android notification to stop
the sensor and reminders. The day’s count stays on the device.

At rest, YHWH alternates his two commands about every ten minutes. Android can
delay these alerts while idle. During a walk he makes his first promise as soon
as the phone reports movement and repeats about once a minute. From 8 p.m.
through 5:59 a.m. local time, he starts with the stars and alternates that line
with the land promise. The app determines night by the phone’s clock.

## Build

From the YHWH root, run `make health-apk` for
`var/tmp/yhwh/health/yhwh-health-debug.apk`. Install it on an Android 8.0+ phone
with `adb install -r var/tmp/yhwh/health/yhwh-health-debug.apk` or open the APK on
the phone. `make health-check` runs the cadence tests. The build uses the shared
Android Gradle wrapper and SDK 36. The YHWH Nix shell supplies the toolchain on
NixOS when an SDK path is unset.

## Backdrop

The built-in ImageGen tool created the
[desert-night backdrop](src/main/res/drawable-nodpi/night_walk.webp) from this prompt.

> Create a portrait 4:5 photographic background for a minimalist walking app. A quiet path winds through a rocky desert in the southern Levant at night, with layered mountain silhouettes and a soft Milky Way fading into ink-purple sky. Keep the top third very dark and quiet for white text. Set the horizon low, with subdued lilac highlights on the stone and the path legible near the bottom. Realistic night photography, restrained contrast, subtle grain. No people, lettering, symbols, or UI.
