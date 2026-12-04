package com.thedynamiclinker.yhwh.health;

import android.Manifest;
import android.app.Activity;
import android.app.NotificationManager;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.provider.Settings;
import android.text.SpannableStringBuilder;
import android.text.Spanned;
import android.text.style.ForegroundColorSpan;
import android.text.style.RelativeSizeSpan;
import android.text.style.TypefaceSpan;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.TextView;
import java.text.NumberFormat;
import java.util.ArrayList;
import java.util.Locale;

public final class MainActivity extends Activity {
    private static final int SETUP_PERMISSIONS = 1;
    private static final String ASKED_MOTION = "asked_motion";

    private final SharedPreferences.OnSharedPreferenceChangeListener changes = (prefs, key) -> render();
    private final BroadcastReceiver dateChanges = new BroadcastReceiver() {
        @Override public void onReceive(Context context, Intent intent) { render(); }
    };

    private WalkStore store;
    private boolean supportsSteps;
    private TextView distance;
    private TextView steps;
    private TextView message;
    private TextView status;
    private Button tracking;
    private Button notifications;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        store = new WalkStore(this);
        supportsSteps = TrackingService.supportsSteps(this);
        setContentView(R.layout.health);

        distance = findViewById(R.id.distance);
        steps = findViewById(R.id.steps);
        message = findViewById(R.id.message);
        status = findViewById(R.id.status);
        tracking = findViewById(R.id.tracking);
        notifications = findViewById(R.id.notifications);
        findViewById(R.id.walk_panel).setClipToOutline(true);
        findViewById(R.id.yhwh_avatar).setClipToOutline(true);

        View viewport = findViewById(R.id.viewport);
        View page = findViewById(R.id.page);
        int maxWidth = Math.round(528 * getResources().getDisplayMetrics().density);
        viewport.addOnLayoutChangeListener((view, left, top, right, bottom, oldLeft, oldTop, oldRight, oldBottom) -> {
            int width = Math.min(maxWidth, right - left - view.getPaddingLeft() - view.getPaddingRight());
            ViewGroup.LayoutParams params = page.getLayoutParams();
            if (width > 0 && params.width != width) {
                params.width = width;
                page.setLayoutParams(params);
            }
        });

        tracking.setOnClickListener(view -> {
            if (store.enabled()) TrackingService.stop(this);
            else enableTracking();
        });
        notifications.setOnClickListener(view -> openNotificationSettings());
    }

    @Override protected void onStart() {
        super.onStart();
        store.preferences.registerOnSharedPreferenceChangeListener(changes);
        IntentFilter filter = new IntentFilter(Intent.ACTION_DATE_CHANGED);
        filter.addAction(Intent.ACTION_TIME_CHANGED);
        filter.addAction(Intent.ACTION_TIMEZONE_CHANGED);
        if (Build.VERSION.SDK_INT >= 33) registerReceiver(dateChanges, filter, RECEIVER_NOT_EXPORTED);
        else registerReceiver(dateChanges, filter);

        if (store.enabled()) {
            if (!supportsSteps || !TrackingService.motionAllowed(this)) TrackingService.stop(this);
            else if (!TrackingService.start(this, false)) store.markTrackingFailed();
        }
    }

    @Override protected void onResume() {
        super.onResume();
        render();
    }

    @Override protected void onStop() {
        unregisterReceiver(dateChanges);
        store.preferences.unregisterOnSharedPreferenceChangeListener(changes);
        super.onStop();
    }

    private void render() {
        int total = store.stepsToday();
        Locale locale = getResources().getConfiguration().getLocales().get(0);
        boolean miles = "US".equals(locale.getCountry()) || "GB".equals(locale.getCountry());
        NumberFormat decimals = NumberFormat.getNumberInstance(locale);
        decimals.setMinimumFractionDigits(2);
        decimals.setMaximumFractionDigits(2);
        SpannableStringBuilder reading = new SpannableStringBuilder(decimals.format(WalkStore.distance(total, miles)));
        int unitStart = reading.length();
        reading.append(' ').append(getString(miles ? R.string.miles : R.string.kilometers));
        reading.setSpan(new RelativeSizeSpan(0.29f), unitStart, reading.length(), Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        reading.setSpan(new TypefaceSpan("sans-serif-medium"), unitStart, reading.length(), Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        reading.setSpan(new ForegroundColorSpan(getColor(R.color.accent)), unitStart, reading.length(),
                Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        distance.setText(reading);
        steps.setText(getResources().getQuantityString(R.plurals.steps, total,
                NumberFormat.getIntegerInstance(locale).format(total)));
        message.setText(store.message(getString(R.string.get_up)));

        boolean enabled = store.enabled();
        tracking.setVisibility(supportsSteps ? View.VISIBLE : View.GONE);
        tracking.setText(enabled ? R.string.stop_tracking : needsActivitySettings()
                ? R.string.allow_activity : R.string.start_tracking);
        tracking.setBackgroundResource(enabled ? R.drawable.stop_button : R.drawable.start_button);
        tracking.setTextColor(getColor(enabled ? R.color.accent : R.color.background));
        notifications.setVisibility(enabled && !WalkNotifications.messagesEnabled(this) ? View.VISIBLE : View.GONE);
        status.setText(supportsSteps ? R.string.tracking_failed : R.string.sensor_missing);
        status.setVisibility(!supportsSteps || store.trackingFailed() ? View.VISIBLE : View.GONE);
    }

    private boolean needsActivitySettings() {
        return !TrackingService.motionAllowed(this) && store.preferences.getBoolean(ASKED_MOTION, false)
                && !shouldShowRequestPermissionRationale(Manifest.permission.ACTIVITY_RECOGNITION);
    }

    private void enableTracking() {
        if (needsActivitySettings()) {
            startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", getPackageName(), null)));
            return;
        }

        ArrayList<String> permissions = new ArrayList<>();
        if (!TrackingService.motionAllowed(this)) {
            permissions.add(Manifest.permission.ACTIVITY_RECOGNITION);
            store.preferences.edit().putBoolean(ASKED_MOTION, true).apply();
        }
        if (Build.VERSION.SDK_INT >= 33
                && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            permissions.add(Manifest.permission.POST_NOTIFICATIONS);
        }
        if (permissions.isEmpty()) beginTracking();
        else requestPermissions(permissions.toArray(new String[0]), SETUP_PERMISSIONS);
    }

    @Override public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] results) {
        super.onRequestPermissionsResult(requestCode, permissions, results);
        if (requestCode != SETUP_PERMISSIONS) return;

        if (TrackingService.motionAllowed(this)) beginTracking();
        else render();
    }

    private void beginTracking() {
        store.setEnabled(true);
        if (!TrackingService.start(this, true)) store.markTrackingFailed();
    }

    private void openNotificationSettings() {
        if (Build.VERSION.SDK_INT >= 33 && shouldShowRequestPermissionRationale(Manifest.permission.POST_NOTIFICATIONS)) {
            requestPermissions(new String[] { Manifest.permission.POST_NOTIFICATIONS }, SETUP_PERMISSIONS);
            return;
        }
        Intent settings = new Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS)
                .putExtra(Settings.EXTRA_APP_PACKAGE, getPackageName());
        if (getSystemService(NotificationManager.class).areNotificationsEnabled()) {
            settings.setAction(Settings.ACTION_CHANNEL_NOTIFICATION_SETTINGS)
                    .putExtra(Settings.EXTRA_CHANNEL_ID, WalkNotifications.MESSAGES_CHANNEL);
        }
        startActivity(settings);
    }
}
