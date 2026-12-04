package com.thedynamiclinker.yhwh.health;

import android.Manifest;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.hardware.Sensor;
import android.hardware.SensorEvent;
import android.hardware.SensorEventListener;
import android.hardware.SensorManager;
import android.os.Build;
import android.os.IBinder;
import android.os.SystemClock;
import java.time.LocalTime;
import java.util.LinkedHashSet;
import java.util.Set;

public final class TrackingService extends Service implements SensorEventListener {
    private static final String ANNOUNCE = "announce";
    private static long lastStep = -1;
    private static boolean tracking;

    private final WalkingCadence cadence = new WalkingCadence();
    private WalkStore store;
    private SensorManager sensors;

    static boolean supportsSteps(Context context) {
        return !stepSensors(context.getSystemService(SensorManager.class)).isEmpty();
    }

    static boolean motionAllowed(Context context) {
        return Build.VERSION.SDK_INT < 29
                || context.checkSelfPermission(Manifest.permission.ACTIVITY_RECOGNITION)
                        == PackageManager.PERMISSION_GRANTED;
    }

    static boolean start(Context context, boolean announce) {
        if (tracking) return true;
        try {
            context.startForegroundService(new Intent(context, TrackingService.class).putExtra(ANNOUNCE, announce));
            return true;
        } catch (IllegalStateException | SecurityException failure) {
            return false;
        }
    }

    static void stop(Context context) {
        tracking = false;
        new WalkStore(context).setEnabled(false);
        WalkNotifications.clear(context);
        context.stopService(new Intent(context, TrackingService.class));
    }

    static void remind(Context context) {
        WalkStore store = new WalkStore(context);
        if (!tracking || !store.enabled() || !motionAllowed(context)) return;

        long elapsed = SystemClock.elapsedRealtime() - lastStep;
        if (lastStep >= 0 && elapsed < WalkingCadence.IDLE_INTERVAL) {
            WalkNotifications.scheduleIdle(context, WalkingCadence.IDLE_INTERVAL - elapsed);
        } else {
            WalkNotifications.speak(context, store, store.nextIdleLine());
            WalkNotifications.scheduleIdle(context, WalkingCadence.IDLE_INTERVAL);
        }
    }

    @Override public void onCreate() {
        super.onCreate();
        store = new WalkStore(this);
        sensors = getSystemService(SensorManager.class);
        WalkNotifications.createChannels(this);
    }

    @Override public int onStartCommand(Intent intent, int flags, int startId) {
        if (tracking) return START_STICKY;

        try {
            startForeground(WalkNotifications.TRACKING_ID, WalkNotifications.tracking(this));
            if (store.enabled() && motionAllowed(this)) {
                for (Sensor sensor : stepSensors(sensors)) {
                    if (sensors.registerListener(this, sensor, SensorManager.SENSOR_DELAY_NORMAL)) {
                        tracking = true;
                        break;
                    }
                }
            }
        } catch (SecurityException failure) {
            // Android may revoke physical activity access while the service is starting.
        }
        if (!tracking) {
            if (store.enabled()) store.markTrackingFailed();
            stopSelf();
            return START_NOT_STICKY;
        }

        lastStep = -1;
        if (intent != null && intent.getBooleanExtra(ANNOUNCE, false)) {
            WalkNotifications.speak(this, store, WalkingCadence.Line.GET_UP);
        }
        WalkNotifications.scheduleIdle(this, WalkingCadence.IDLE_INTERVAL);
        return START_STICKY;
    }

    private static Set<Sensor> stepSensors(SensorManager sensors) {
        Set<Sensor> choices = new LinkedHashSet<>();
        choices.add(sensors.getDefaultSensor(Sensor.TYPE_STEP_COUNTER, true));
        choices.add(sensors.getDefaultSensor(Sensor.TYPE_STEP_DETECTOR, true));
        choices.add(sensors.getDefaultSensor(Sensor.TYPE_STEP_COUNTER, false));
        choices.add(sensors.getDefaultSensor(Sensor.TYPE_STEP_DETECTOR, false));
        choices.remove(null);
        return choices;
    }

    @Override public void onSensorChanged(SensorEvent event) {
        if (!tracking || !store.enabled() || !motionAllowed(this)) return;

        int count = event.sensor.getType() == Sensor.TYPE_STEP_COUNTER
                ? cadence.counterDelta(Math.round(event.values[0])) : 1;
        if (count == 0) return;

        long now = SystemClock.elapsedRealtime();
        long stepTime = Math.min(now, event.timestamp / 1_000_000L);
        store.addSteps(count, System.currentTimeMillis() - (now - stepTime));
        lastStep = Math.max(lastStep, stepTime);
        WalkingCadence.Line line = cadence.onSteps(stepTime, now, LocalTime.now().getHour());
        if (line != null) WalkNotifications.speak(this, store, line);
    }

    @Override public void onAccuracyChanged(Sensor sensor, int accuracy) {}

    @Override public IBinder onBind(Intent intent) { return null; }

    @Override public void onDestroy() {
        tracking = false;
        sensors.unregisterListener(this);
        WalkNotifications.clear(this);
        stopForeground(STOP_FOREGROUND_REMOVE);
        super.onDestroy();
    }
}
