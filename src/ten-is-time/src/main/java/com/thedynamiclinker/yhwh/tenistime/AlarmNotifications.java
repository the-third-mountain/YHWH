package com.thedynamiclinker.yhwh.tenistime;

import android.app.ActivityOptions;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.graphics.drawable.Icon;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.UserManager;

import java.util.Locale;

final class AlarmNotifications {
    static final int RING_ID = 10;
    private static final int MATH_ID = 11;

    private final Context context;
    private final NotificationManager manager;

    AlarmNotifications(Context context) {
        this.context = context;
        manager = context.getSystemService(NotificationManager.class);
        NotificationChannel alarms = new NotificationChannel(AlarmClock.RING_CHANNEL, "Alarms",
                NotificationManager.IMPORTANCE_HIGH);
        alarms.setSound(null, null); // RingService owns the alarm-stream audio.
        manager.createNotificationChannel(alarms);
        manager.createNotificationChannel(new NotificationChannel(AlarmClock.MATH_CHANNEL,
                "YHWH", NotificationManager.IMPORTANCE_DEFAULT));
    }

    boolean canNotify(String channel) {
        NotificationChannel settings = manager.getNotificationChannel(channel);
        return manager.areNotificationsEnabled() && settings != null
                && settings.getImportance() != NotificationManager.IMPORTANCE_NONE;
    }

    boolean canUseFullScreenIntent() {
        return Build.VERSION.SDK_INT < 34 || manager.canUseFullScreenIntent();
    }

    void postMathRebuke() {
        if (canNotify(AlarmClock.MATH_CHANNEL)) {
            manager.notify(MATH_ID, new Notification.Builder(context, AlarmClock.MATH_CHANNEL)
                    .setSmallIcon(R.drawable.ic_notification)
                    .setContentTitle("YHWH turned your alarms off")
                    .setContentText(AlarmClock.MATH_REBUKE)
                    .setStyle(new Notification.BigTextStyle().bigText(AlarmClock.MATH_REBUKE))
                    .setContentIntent(openApp(context))
                    .setAutoCancel(true)
                    .build());
        }
    }

    void dismissMathRebuke() {
        manager.cancel(MATH_ID);
    }

    Notification ringing(AlarmClock.Alarm alarm, long when, boolean canSnooze) {
        PendingIntent dismiss = dismissIntent();
        PendingIntent open = activity(context, AlarmClock.ACTION_OPEN_RING, 1, false);
        Icon actionIcon = Icon.createWithResource(context, R.drawable.ic_notification);
        Notification.Builder notification = alarmBuilder(alarm)
                .setContentText("Abe. It’s ten. Get up.")
                .setContentIntent(open)
                .setDeleteIntent(dismiss)
                .setOngoing(true)
                .setOnlyAlertOnce(true);
        if (canSnooze) {
            notification.addAction(new Notification.Action.Builder(actionIcon,
                    context.getString(R.string.mo_sleep), snoozeIntent(when)).build());
        }
        notification.addAction(new Notification.Action.Builder(actionIcon, "Dismiss", dismiss).build());
        if (context.getSystemService(UserManager.class).isUserUnlocked()) {
            notification.setFullScreenIntent(
                    activity(context, AlarmClock.ACTION_OPEN_RING, 2, true), true);
        }
        if (Build.VERSION.SDK_INT >= 31) {
            notification.setForegroundServiceBehavior(Notification.FOREGROUND_SERVICE_IMMEDIATE);
        }
        return notification.build();
    }

    void postPlaybackFallback(AlarmClock.Alarm alarm) {
        if (canNotify(AlarmClock.RING_CHANNEL)) {
            manager.notify(RING_ID, alarmBuilder(alarm)
                    .setContentText("Android blocked alarm audio. Tap to open Ten Is Time.")
                    .setContentIntent(openApp(context))
                    .setAutoCancel(true)
                    .build());
        }
    }

    void dismissAlarm() {
        manager.cancel(RING_ID);
    }

    static PendingIntent openApp(Context context) {
        return activity(context, Intent.ACTION_MAIN, 0, false);
    }

    private Notification.Builder alarmBuilder(AlarmClock.Alarm alarm) {
        String time = String.format(Locale.getDefault(), "%02d:%02d", alarm.hour, alarm.minute);
        return new Notification.Builder(context, AlarmClock.RING_CHANNEL)
                .setSmallIcon(R.drawable.ic_notification)
                .setContentTitle("Ten Is Time · " + time)
                .setCategory(Notification.CATEGORY_ALARM)
                .setVisibility(Notification.VISIBILITY_PUBLIC);
    }

    private PendingIntent dismissIntent() {
        Intent intent = new Intent(context, AlarmReceiver.class).setAction(AlarmReceiver.ACTION_DISMISS);
        return PendingIntent.getBroadcast(context, 0, intent, PendingIntent.FLAG_IMMUTABLE);
    }

    private PendingIntent snoozeIntent(long when) {
        Intent intent = new Intent(context, AlarmReceiver.class)
                .setAction(AlarmReceiver.ACTION_SNOOZE)
                .setData(Uri.fromParts("ten-is-time-snooze", Long.toString(when), null))
                .putExtra(AlarmReceiver.EXTRA_WHEN, when);
        return PendingIntent.getBroadcast(context, 0, intent, PendingIntent.FLAG_IMMUTABLE);
    }

    private static PendingIntent activity(Context context, String action, int requestCode,
                                          boolean fullScreen) {
        Intent intent = new Intent(context, MainActivity.class).setAction(action)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        Bundle options = null;
        if (fullScreen && Build.VERSION.SDK_INT >= 35) {
            int mode = Build.VERSION.SDK_INT >= 36
                    ? ActivityOptions.MODE_BACKGROUND_ACTIVITY_START_ALLOW_ALWAYS
                    : ActivityOptions.MODE_BACKGROUND_ACTIVITY_START_ALLOWED;
            options = ActivityOptions.makeBasic()
                    .setPendingIntentCreatorBackgroundActivityStartMode(mode).toBundle();
        }
        return PendingIntent.getActivity(context, requestCode, intent, PendingIntent.FLAG_IMMUTABLE,
                options);
    }
}
