package com.thedynamiclinker.yhwh.tenistime;

import android.app.AlarmManager;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.util.Log;

public final class AlarmReceiver extends BroadcastReceiver {
    static final String ACTION_FIRE = "com.thedynamiclinker.yhwh.tenistime.FIRE";
    static final String ACTION_DISMISS = "com.thedynamiclinker.yhwh.tenistime.DISMISS";
    static final String ACTION_SNOOZE = "com.thedynamiclinker.yhwh.tenistime.SNOOZE";
    static final String EXTRA_WHEN = "when";

    @Override
    public void onReceive(Context context, Intent intent) {
        AlarmClock alarmClock = new AlarmClock(context);
        String action = intent.getAction();
        if (ACTION_FIRE.equals(action)) {
            long when = intent.getLongExtra(EXTRA_WHEN, 0);
            AlarmClock.Alarm alarm = alarmClock.due(when);
            if (alarm != null) {
                try {
                    context.startForegroundService(new Intent(context, RingService.class)
                            .putExtra(EXTRA_WHEN, when)
                            .putExtra(RingService.EXTRA_ID, alarm.id)
                            .putExtra(RingService.EXTRA_HOUR, alarm.hour)
                            .putExtra(RingService.EXTRA_MINUTE, alarm.minute));
                } catch (IllegalStateException | SecurityException exception) {
                    Log.e("TenIsTime", "Android blocked background alarm playback", exception);
                    new AlarmNotifications(context).postPlaybackFallback(alarm);
                }
            }
        } else if (ACTION_DISMISS.equals(action)) {
            alarmClock.dismiss();
        } else if (ACTION_SNOOZE.equals(action)) {
            alarmClock.snooze(intent.getLongExtra(EXTRA_WHEN, 0));
        } else if (Intent.ACTION_BOOT_COMPLETED.equals(action)) {
            alarmClock.reschedule();
        } else if (Intent.ACTION_LOCKED_BOOT_COMPLETED.equals(action)
                || Intent.ACTION_TIME_CHANGED.equals(action)
                || Intent.ACTION_TIMEZONE_CHANGED.equals(action)
                || Intent.ACTION_MY_PACKAGE_REPLACED.equals(action)
                || AlarmManager.ACTION_SCHEDULE_EXACT_ALARM_PERMISSION_STATE_CHANGED.equals(action)) {
            alarmClock.systemTimeChanged();
        }
    }
}
