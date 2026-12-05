package com.thedynamiclinker.yhwh.tenistime;

import android.app.AlarmManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.net.Uri;
import android.os.Build;
import android.util.Log;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.time.Instant;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

public final class AlarmClock {
    public static final String ACTION_RING_CHANGED =
            "com.thedynamiclinker.yhwh.tenistime.RING_CHANGED";
    public static final String ACTION_OPEN_RING =
            "com.thedynamiclinker.yhwh.tenistime.OPEN_RING";
    public static final String MATH_REBUKE =
            "Abe, 1 isn’t 10 in base 1. It’s just 1. I turned your damn alarms off.";
    public static final String MATH_CHANNEL = "yhwh";
    public static final String RING_CHANNEL = "alarms";

    private static final String TAG = "TenIsTime";
    private static final String STORE = "alarms";
    private static final String ALARMS = "alarms";
    private static final String NEXT_ID = "next_id";
    private static final String SCHEDULED_AT = "scheduled_at";
    private static final String ELARM = "elarm";
    private static final String SNOOZE_MINUTES = "snooze_minutes";
    private static final long DELIVERY_GRACE_MILLIS = 30_000;

    public static final class Alarm {
        public final int id;
        public final int hour;
        public final int minute;
        public final boolean enabled;
        final long snoozedUntil;

        Alarm(int id, int hour, int minute, boolean enabled) {
            this(id, hour, minute, enabled, 0);
        }

        Alarm(int id, int hour, int minute, boolean enabled, long snoozedUntil) {
            this.id = id;
            this.hour = hour;
            this.minute = minute;
            this.enabled = enabled;
            this.snoozedUntil = snoozedUntil;
        }

        Alarm withSnooze(long when) {
            return new Alarm(id, hour, minute, enabled, when);
        }
    }

    private final Context context;
    private final SharedPreferences store;
    private final AlarmManager systemAlarms;

    public AlarmClock(Context context) {
        this.context = context.getApplicationContext();
        store = this.context.createDeviceProtectedStorageContext()
                .getSharedPreferences(STORE, Context.MODE_PRIVATE);
        systemAlarms = this.context.getSystemService(AlarmManager.class);
    }

    public List<Alarm> alarms() {
        List<Alarm> alarms = new ArrayList<>();
        try {
            JSONArray saved = new JSONArray(store.getString(ALARMS, "[]"));
            for (int index = 0; index < saved.length(); index++) {
                JSONObject record = saved.optJSONObject(index);
                if (record == null) {
                    continue;
                }
                int id = record.optInt("id", 0);
                int hour = record.optInt("hour", -1);
                int minute = record.optInt("minute", -1);
                if (id > 0 && AlarmTime.isValid(hour, minute)) {
                    alarms.add(new Alarm(id, hour, minute, record.optBoolean("enabled"),
                            record.optLong("snoozed_until", 0)));
                }
            }
        } catch (JSONException exception) {
            Log.e(TAG, "Alarm storage is unreadable", exception);
        }
        return alarms;
    }

    public Alarm save(int id, int hour, int minute, boolean enabled) {
        if (!AlarmTime.isValid(hour, minute)) {
            throw new IllegalArgumentException("Unsupported alarm time");
        }
        List<Alarm> alarms = alarms();
        SharedPreferences.Editor editor = store.edit();
        boolean inserting = id == 0;
        if (inserting) {
            id = store.getInt(NEXT_ID, 1);
            editor.putInt(NEXT_ID, id + 1);
        }
        Alarm alarm = new Alarm(id, hour, minute, enabled);
        if (inserting) {
            alarms.add(alarm);
        } else {
            int index = indexOf(alarms, id);
            Alarm previous = alarms.get(index);
            if (enabled && hour == previous.hour && minute == previous.minute) {
                alarm = alarm.withSnooze(previous.snoozedUntil);
            } else if (RingService.ringingId() == id) {
                dismiss();
            }
            alarms.set(index, alarm);
        }
        persist(alarms, editor, true);
        return alarm;
    }

    public void delete(int id) {
        List<Alarm> alarms = alarms();
        Iterator<Alarm> entries = alarms.iterator();
        while (entries.hasNext()) {
            if (entries.next().id == id) {
                entries.remove();
                persist(alarms, store.edit(), true);
                if (RingService.ringingId() == id) {
                    dismiss();
                }
                return;
            }
        }
    }

    public void correctMath() {
        if (isElarm()) return;
        List<Alarm> disabled = new ArrayList<>();
        for (Alarm alarm : alarms()) {
            disabled.add(new Alarm(alarm.id, alarm.hour, alarm.minute, false));
        }
        persist(disabled, store.edit(), true);
        dismiss();
        new AlarmNotifications(context).postMathRebuke();
    }

    boolean isElarm() {
        return store.getBoolean(ELARM, false);
    }

    void setElarm(boolean enabled) {
        store.edit().putBoolean(ELARM, enabled).apply();
        if (enabled) {
            clearSnoozes(store.edit());
            dismiss();
            new AlarmNotifications(context).dismissMathRebuke();
        } else {
            reschedule();
        }
    }

    int snoozeMinutes() {
        return store.getInt(SNOOZE_MINUTES, 10);
    }

    void setSnoozeMinutes(int minutes) {
        SharedPreferences.Editor editor = store.edit().putInt(SNOOZE_MINUTES, minutes);
        if (minutes == 0) clearSnoozes(editor);
        else editor.apply();
    }

    boolean snooze(long occurrence) {
        int minutes = snoozeMinutes();
        if (occurrence <= 0 || occurrence != ringingAt() || minutes == 0 || !canSchedule()) {
            return false;
        }
        int id = RingService.ringingId();
        long now = System.currentTimeMillis();
        List<Alarm> alarms = alarms();
        for (int index = 0; index < alarms.size(); index++) {
            Alarm alarm = alarms.get(index);
            if (alarm.id != id || !alarm.enabled) continue;
            if (alarm.snoozedUntil <= now) {
                alarms.set(index, alarm.withSnooze(now + minutes * 60_000L));
                if (!persist(alarms, store.edit(), true)) {
                    alarms.set(index, alarm);
                    persist(alarms, store.edit(), true);
                    return false;
                }
            }
            dismiss();
            return true;
        }
        return false;
    }

    private void clearSnoozes(SharedPreferences.Editor editor) {
        List<Alarm> alarms = alarms();
        alarms.replaceAll(alarm -> alarm.snoozedUntil == 0 ? alarm : alarm.withSnooze(0));
        persist(alarms, editor, true);
    }

    public boolean canSchedule() {
        return Build.VERSION.SDK_INT < 31 || systemAlarms.canScheduleExactAlarms();
    }

    public boolean canNotifyMath() {
        return new AlarmNotifications(context).canNotify(MATH_CHANNEL);
    }

    public boolean canNotifyAlarm() {
        return new AlarmNotifications(context).canNotify(RING_CHANNEL);
    }

    public boolean canUseFullScreenIntent() {
        return new AlarmNotifications(context).canUseFullScreenIntent();
    }

    public void reschedule() {
        schedule(alarms(), store.edit(), true);
    }

    void systemTimeChanged() {
        schedule(alarms(), store.edit(), false);
    }

    long ringingAt() {
        return isElarm() ? 0 : RingService.ringingAt();
    }

    public void dismiss() {
        context.stopService(new Intent(context, RingService.class));
        new AlarmNotifications(context).dismissAlarm();
    }

    Alarm due(long when) {
        if (when <= 0 || isElarm() || when != store.getLong(SCHEDULED_AT, 0)) {
            return null;
        }
        List<Alarm> alarms = alarms();
        Alarm due = alarmDueAt(alarms, when, ZoneId.systemDefault());
        alarms.replaceAll(alarm -> alarm.snoozedUntil == when ? alarm.withSnooze(0) : alarm);
        persist(alarms, store.edit(), false);
        return due;
    }

    Alarm activeAlarm(int id) {
        if (isElarm()) return null;
        for (Alarm alarm : alarms()) {
            if (alarm.id == id && alarm.enabled) {
                return alarm;
            }
        }
        return null;
    }

    private boolean persist(List<Alarm> alarms, SharedPreferences.Editor editor, boolean preserveDue) {
        JSONArray saved = new JSONArray();
        for (Alarm alarm : alarms) {
            try {
                saved.put(new JSONObject().put("id", alarm.id).put("hour", alarm.hour)
                        .put("minute", alarm.minute).put("enabled", alarm.enabled)
                        .put("snoozed_until", alarm.snoozedUntil));
            } catch (JSONException exception) {
                throw new IllegalStateException("Could not encode alarm", exception);
            }
        }
        return schedule(alarms, editor.putString(ALARMS, saved.toString()), preserveDue);
    }

    private boolean schedule(List<Alarm> alarms, SharedPreferences.Editor editor, boolean preserveDue) {
        long previous = store.getLong(SCHEDULED_AT, 0);
        Instant now = Instant.now();
        ZoneId zone = ZoneId.systemDefault();
        long next = 0;
        if (!isElarm() && canSchedule()) {
            if (preserveDue && previous <= now.toEpochMilli()
                    && previous > now.toEpochMilli() - DELIVERY_GRACE_MILLIS
                    && alarmDueAt(alarms, previous, zone) != null) {
                // An exact delivery can be waiting on the same main thread as an edit.
                next = previous;
            } else {
                for (Alarm alarm : alarms) {
                    if (alarm.enabled) {
                        long candidate = AlarmTime.nextDelivery(alarm.hour, alarm.minute,
                                alarm.snoozedUntil, now, zone);
                        next = next == 0 ? candidate : Math.min(next, candidate);
                    }
                }
            }
        }

        if (previous != 0 && previous != next) {
            PendingIntent old = pendingDelivery(previous, PendingIntent.FLAG_NO_CREATE);
            if (old != null) {
                systemAlarms.cancel(old);
                old.cancel();
            }
        }
        if (next != 0) {
            try {
                PendingIntent show = AlarmNotifications.openApp(context);
                systemAlarms.setAlarmClock(new AlarmManager.AlarmClockInfo(next, show),
                        pendingDelivery(next, 0));
            } catch (SecurityException exception) {
                Log.w(TAG, "Exact alarm access changed before scheduling", exception);
                next = 0;
            }
        }
        editor.putLong(SCHEDULED_AT, next).apply();
        return next != 0;
    }

    private PendingIntent pendingDelivery(long when, int flags) {
        Intent intent = new Intent(context, AlarmReceiver.class)
                .setAction(AlarmReceiver.ACTION_FIRE)
                .setData(Uri.fromParts("ten-is-time", Long.toString(when), null))
                .putExtra(AlarmReceiver.EXTRA_WHEN, when);
        return PendingIntent.getBroadcast(context, 0, intent, flags | PendingIntent.FLAG_IMMUTABLE);
    }

    private static Alarm alarmDueAt(List<Alarm> alarms, long when, ZoneId zone) {
        Instant immediatelyBefore = Instant.ofEpochMilli(when).minusMillis(1);
        for (Alarm alarm : alarms) {
            if (alarm.enabled && AlarmTime.nextDelivery(alarm.hour, alarm.minute,
                    alarm.snoozedUntil, immediatelyBefore, zone) == when) {
                return alarm;
            }
        }
        return null;
    }

    private static int indexOf(List<Alarm> alarms, int id) {
        for (int index = 0; index < alarms.size(); index++) {
            if (alarms.get(index).id == id) {
                return index;
            }
        }
        throw new IllegalArgumentException("Unknown alarm " + id);
    }
}
