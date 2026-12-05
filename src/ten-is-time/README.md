# Ten Is Time

Open **YHWH Alarm** from the Android launcher. Inside, Ten Is Time is stuck on
ten. Choose an hour base and a minute base. For example, `10` in base 5 and
`10` in base 17 mean **05:17**. Choose
literal zero for midnight or an exact hour. Alarms repeat daily in local time.
Tap an alarm to edit or delete it, or use its switch to turn it on or off.
An alarm for a local time skipped by daylight saving returns the next day.
When the clock repeats an hour, the alarm uses the first occurrence.

Turn on **Settings → Elarm** for the sound of sheer silence. Confirm the
warning to silence the app and suspend alarm delivery. Turn Elarm back off to
resume your enabled alarms.

Set **Settings → Mo Sleep** to pick a snooze duration or turn snooze off.
The default is 10 minutes. Tap **Mo Sleep** on the ringing screen or in the
alarm notification to snooze that occurrence.

Allow notifications to see, snooze, and dismiss alarms from Android's notification
shade and to hear from YHWH when you correct his math. If Android asks for
precise alarm access, allow it to schedule the alarm. Android controls
lock-screen presentation through its full-screen notification setting.
Alarm audio stops after five minutes if nobody dismisses it.
After Android force-stops the app, open it again to restore scheduling.
See [Android's exact alarm documentation](https://developer.android.com/develop/background-work/services/alarms).

## Build and install

From the repository root, run `make ten-is-time-apk` for
`var/tmp/yhwh/ten-is-time/ten-is-time-debug.apk`. Open the APK on an Android
8.0+ device or run `make ten-is-time-install` with adb connected.
`make ten-is-time-check` runs the alarm tests and Android lint.
The build uses the shared Gradle wrapper and SDK 36. On NixOS the YHWH Android
shell provides the SDK when neither Android SDK environment variable is set.

## Hourglass

The [hourglass backdrop](src/main/res/drawable-nodpi/hourglass.webp) was
generated with the built-in ImageGen tool and exported as WebP. The final prompt
reframed the generated portrait for the clock's banner.

> Reframe this photograph as a landscape 3:2 backdrop for a phone alarm clock’s banner. Keep the quiet dark charcoal room, glass outline, pale amber falling sand, restrained realistic night photography and exact single antique bronze hourglass. Position the whole hourglass in the right third, with its center around 74% from the left and 56% from the top, taking about 65% of total image height. The left 55% should stay nearly black and empty for readable app text. Keep space above the hourglass. Dark edge falloff, dark shadows, softly lit glass and sand. No lettering, numerals, symbols, people, UI, borders, or other objects.
