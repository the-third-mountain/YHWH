package com.thedynamiclinker.yhwh.tenistime;

import android.app.Service;
import android.content.Intent;
import android.media.AudioAttributes;
import android.media.AudioManager;
import android.media.MediaPlayer;
import android.media.RingtoneManager;
import android.media.ToneGenerator;
import android.net.Uri;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.PowerManager;
import android.util.Log;

import java.io.IOException;

public final class RingService extends Service {
    static final String EXTRA_ID = "id";
    static final String EXTRA_HOUR = "hour";
    static final String EXTRA_MINUTE = "minute";

    private static final long MAX_RING_MILLIS = 5 * 60_000;
    private static final long TONE_INTERVAL_MILLIS = 1_500;
    private static int ringingId;
    private static long ringingAt;

    private final Handler handler = new Handler(Looper.getMainLooper());
    private final Runnable timeout = this::stopSelf;
    private final Runnable repeatTone = this::playFallbackTone;
    private MediaPlayer player;
    private ToneGenerator fallbackTone;
    private PowerManager.WakeLock wakeLock;

    static int ringingId() {
        return ringingId;
    }

    static long ringingAt() {
        return ringingAt;
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        AlarmClock clock = new AlarmClock(this);
        long when = intent == null ? 0 : intent.getLongExtra(AlarmReceiver.EXTRA_WHEN, 0);
        AlarmClock.Alarm alarm = when <= 0 ? null : clock.activeAlarm(intent.getIntExtra(EXTRA_ID, 0));
        if (alarm == null || alarm.hour != intent.getIntExtra(EXTRA_HOUR, -1)
                || alarm.minute != intent.getIntExtra(EXTRA_MINUTE, -1)) {
            if (ringingId == 0) {
                stopSelf(startId);
            }
            return START_NOT_STICKY;
        }

        AlarmNotifications notifications = new AlarmNotifications(this);
        try {
            startForeground(AlarmNotifications.RING_ID, notifications.ringing(alarm, when, clock.snoozeMinutes() > 0));
        } catch (IllegalStateException | SecurityException exception) {
            Log.e("TenIsTime", "Android blocked foreground alarm playback", exception);
            notifications.postPlaybackFallback(alarm);
            stopSelf(startId);
            return START_NOT_STICKY;
        }

        ringingId = alarm.id;
        ringingAt = when;
        notifyActivity();
        handler.removeCallbacks(timeout);
        handler.postDelayed(timeout, MAX_RING_MILLIS);
        if (wakeLock == null) {
            wakeLock = getSystemService(PowerManager.class)
                    .newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "TenIsTime:Alarm");
            wakeLock.setReferenceCounted(false);
        }
        wakeLock.acquire(MAX_RING_MILLIS + 1_000);
        if (player == null && fallbackTone == null) {
            playAlarm();
        }
        return START_NOT_STICKY;
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }

    @Override
    public void onDestroy() {
        handler.removeCallbacksAndMessages(null);
        releasePlayer();
        if (fallbackTone != null) {
            fallbackTone.release();
            fallbackTone = null;
        }
        if (wakeLock != null && wakeLock.isHeld()) {
            wakeLock.release();
        }
        if (ringingId != 0) {
            ringingId = 0;
            ringingAt = 0;
            stopForeground(STOP_FOREGROUND_REMOVE);
            notifyActivity();
        }
        super.onDestroy();
    }

    private void playAlarm() {
        try {
            Uri alarmTone = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM);
            player = new MediaPlayer();
            player.setDataSource(this, alarmTone);
            player.setAudioAttributes(new AudioAttributes.Builder()
                    .setUsage(AudioAttributes.USAGE_ALARM)
                    .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build());
            player.setOnPreparedListener(prepared -> {
                prepared.setLooping(true);
                prepared.start();
            });
            player.setOnErrorListener((failed, what, extra) -> {
                releasePlayer();
                startFallbackTone();
                return true;
            });
            player.prepareAsync();
        } catch (IOException | RuntimeException exception) {
            Log.w("TenIsTime", "Default alarm tone unavailable", exception);
            releasePlayer();
            startFallbackTone();
        }
    }

    private void releasePlayer() {
        if (player != null) {
            player.release();
            player = null;
        }
    }

    private void startFallbackTone() {
        try {
            fallbackTone = new ToneGenerator(AudioManager.STREAM_ALARM, 100);
            playFallbackTone();
        } catch (RuntimeException exception) {
            Log.w("TenIsTime", "Fallback alarm tone unavailable", exception);
        }
    }

    private void playFallbackTone() {
        if (fallbackTone != null) {
            fallbackTone.startTone(ToneGenerator.TONE_CDMA_ALERT_CALL_GUARD, 700);
            handler.postDelayed(repeatTone, TONE_INTERVAL_MILLIS);
        }
    }

    private void notifyActivity() {
        sendBroadcast(new Intent(AlarmClock.ACTION_RING_CHANGED).setPackage(getPackageName()));
    }
}
