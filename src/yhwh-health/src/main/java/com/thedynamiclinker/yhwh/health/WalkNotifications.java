package com.thedynamiclinker.yhwh.health;

import android.app.AlarmManager;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.os.SystemClock;

final class WalkNotifications {
    static final String MESSAGES_CHANNEL = "messages";
    static final int TRACKING_ID = 1;
    private static final String TRACKING_CHANNEL = "tracking";
    private static final int MESSAGE_ID = 2;

    static void createChannels(Context context) {
        NotificationManager manager = context.getSystemService(NotificationManager.class);
        manager.createNotificationChannel(new NotificationChannel(TRACKING_CHANNEL,
                context.getString(R.string.tracking_channel), NotificationManager.IMPORTANCE_LOW));
        manager.createNotificationChannel(new NotificationChannel(MESSAGES_CHANNEL,
                context.getString(R.string.messages_channel), NotificationManager.IMPORTANCE_DEFAULT));
    }

    static Notification tracking(Context context) {
        return notification(context, TRACKING_CHANNEL)
                .setContentTitle(context.getString(R.string.app_name))
                .setContentText(context.getString(R.string.tracking_notification))
                .setOngoing(true)
                .setShowWhen(false)
                .addAction(new Notification.Action.Builder(null, context.getString(R.string.stop_tracking),
                        action(context, TrackingReceiver.STOP)).build())
                .build();
    }

    static void speak(Context context, WalkStore store, WalkingCadence.Line line) {
        String message = switch (line) {
            case GET_UP -> context.getString(R.string.get_up);
            case LEAVE_HOME -> context.getString(R.string.leave_home);
            case LAND -> BuildConfig.LAND_PROMISE;
            case STARS -> context.getString(R.string.stars);
        };
        store.remember(message, line);
        NotificationManager manager = context.getSystemService(NotificationManager.class);
        if (manager.areNotificationsEnabled()) {
            manager.notify(MESSAGE_ID, notification(context, MESSAGES_CHANNEL)
                    .setContentTitle(context.getString(R.string.yhwh))
                    .setContentText(message)
                    .setStyle(new Notification.BigTextStyle().bigText(message))
                    .setAutoCancel(true)
                    .build());
        }
    }

    static boolean messagesEnabled(Context context) {
        NotificationManager manager = context.getSystemService(NotificationManager.class);
        NotificationChannel channel = manager.getNotificationChannel(MESSAGES_CHANNEL);
        return manager.areNotificationsEnabled()
                && (channel == null || channel.getImportance() != NotificationManager.IMPORTANCE_NONE);
    }

    static void scheduleIdle(Context context, long delay) {
        context.getSystemService(AlarmManager.class).setAndAllowWhileIdle(
                AlarmManager.ELAPSED_REALTIME_WAKEUP, SystemClock.elapsedRealtime() + delay,
                action(context, TrackingReceiver.REMIND));
    }

    static void clear(Context context) {
        context.getSystemService(AlarmManager.class).cancel(action(context, TrackingReceiver.REMIND));
        context.getSystemService(NotificationManager.class).cancel(MESSAGE_ID);
    }

    private static Notification.Builder notification(Context context, String channel) {
        Intent view = new Intent(context, MainActivity.class)
                .addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        return new Notification.Builder(context, channel)
                .setSmallIcon(R.drawable.ic_notification)
                .setColor(context.getColor(R.color.accent))
                .setContentIntent(PendingIntent.getActivity(context, 0, view, PendingIntent.FLAG_IMMUTABLE));
    }

    private static PendingIntent action(Context context, String action) {
        return PendingIntent.getBroadcast(context, 0,
                new Intent(context, TrackingReceiver.class).setAction(action), PendingIntent.FLAG_IMMUTABLE);
    }
}
