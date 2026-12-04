# Mobile application invariants

Android and iOS are native Capacitor shells around the shared YHWH renderer,
editor and models. Shared UI, Inbox logic, letter text, and attachments flow into
both mobile builds from the same sources as the desktop app.

All new features must reach all app versions to the extent possible and
practical. Platform-specific exceptions must be documented in
`src/yhwh-mobile/README.md` and surfaced as unavailable, never as a
successful no-op. The source-level requirement also lives in `src/AGENTS.md`.

Mobile documents remain ordinary files, autosave defaults on with explicit Save/Save as retained, concurrent file
changes pause saving for review, and trash remains recoverable. Mobile uses app-owned
storage and platform import/share interfaces. It must not assume that a phone
has the desktop filesystem, shell, agent executable or Bash configuration.
On Android, opening a saved document externally gives a system viewer
read access to that file. If Android has no viewer, YHWH opens the share
sheet. The explicit Export or share action always opens the share sheet.
iOS uses its share sheet to open saved documents in other apps.
Android and iOS use Samuel mode and address the reader as Dave because the OS
confines the app to its sandbox. The browser preview offers the shared levels.

Feature inheritance means rebuilding and distributing a new mobile release.
It does not imply automatic application updates or file synchronization.

`make android-apk` builds, syncs, and verifies the current shared UI before
compiling and copying the debug APK to `var/tmp/yhwh/mobile/yhwh-debug.apk`. On
NixOS it supplies the repository's mobile Nix toolchain, including native
aapt2, when the caller has no configured SDK. A failed
native build must fail the target before copying an APK from an earlier build.

`make android-run` is the regular connected-device workflow: check adb before
building, build the current APK, install with data retained, then restart the
app to load the new code. Each step must succeed before the next runs. Respect
adb's `ANDROID_SERIAL` selection and keep that device for install and launch.
With no explicit serial, select the sole online authorized device.
This workflow needs no Android Studio, emulator or store account. It must not
uninstall the app or clear the phone's workspace to deploy an update.
On a signature mismatch, the target builds and opens YHWH Dev alongside the
original installation. The two package IDs have separate workspaces. Set
`YHWH_ANDROID_SIDE_BY_SIDE=1` to deploy directly to YHWH Dev.

Use logos → Open Initial to open the mobile in-app command environment. Its runtime and touch UI
are shared with desktop/Three; aliases and gestures are readable `.initialrc`
text, Words are ordinary `~/bin` files, and disk writes retain version checks.
Use [initial.md](initial.md) for its syntax and invariants. Mobile pseudo chroot
is per-tab navigation into an app-owned folder, never a privilege boundary.
Codex connection UI remains an honest setup guide until a service is connected.
