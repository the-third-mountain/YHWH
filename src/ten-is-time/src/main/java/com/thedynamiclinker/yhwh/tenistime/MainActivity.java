package com.thedynamiclinker.yhwh.tenistime;

import android.Manifest;
import android.annotation.SuppressLint;
import android.annotation.TargetApi;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.content.res.ColorStateList;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.RippleDrawable;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.provider.Settings;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.view.WindowManager;
import android.window.OnBackInvokedDispatcher;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.ImageButton;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.NumberPicker;
import android.widget.ScrollView;
import android.widget.Switch;
import android.widget.TextView;
import android.widget.Toast;

import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.util.List;
import java.util.Locale;

public final class MainActivity extends Activity {
    private static final int INK = 0xff11100f;
    private static final int CARD = 0xff1b1816;
    private static final int BORDER = 0xff3e342c;
    private static final int CREAM = 0xfff8ebdc;
    private static final int MUTED = 0xffc6b09a;
    private static final int SAND = 0xffe7bb82;
    private static final Typeface SERIF = Typeface.create("serif", Typeface.NORMAL);
    private static final Typeface SERIF_ITALIC = Typeface.create("serif", Typeface.ITALIC);
    private static final Typeface MEDIUM = Typeface.create("sans-serif-medium", Typeface.NORMAL);
    private static final String SUBSCRIPTS = "₀₁₂₃₄₅₆₇₈₉";
    private static final String SHI = "shi";
    private static final String HOURGLASS = "hourglass";
    private static final String ASKED_NOTIFICATIONS = "asked_notifications";
    private static final int[] SNOOZE_DURATIONS = { 0, 5, 10, 15, 20, 30 };
    private static final int ASK_NOTIFICATIONS = 1;
    private static final int ASK_CORRECTION_NOTIFICATION = 2;
    private static final int MATCH = ViewGroup.LayoutParams.MATCH_PARENT;
    private static final int WRAP = ViewGroup.LayoutParams.WRAP_CONTENT;

    private enum Page { ALARMS, SETTINGS, ADVANCED }

    private final Handler handler = new Handler(Looper.getMainLooper());
    private final Runnable showSleepy = this::revealSleepy;
    private final Runnable hideSleepy = this::fadeSleepy;
    private final BroadcastReceiver ringingChanges = new BroadcastReceiver() {
        @Override public void onReceive(Context context, Intent intent) { syncRinging(); }
    };

    private AlarmClock alarmClock;
    private SharedPreferences appearance;
    private ScrollView scroll;
    private LinearLayout content;
    private LinearLayout alarmList;
    private LinearLayout heroCopy;
    private TextView title;
    private TextView pronunciation;
    private TextView translation;
    private TextView languages;
    private TextView sleepy;
    private Page page = Page.ALARMS;
    private long ringingAt;
    private boolean resumed;

    private AlertDialog editor;
    private AlertDialog secondaryDialog;
    private Object backCallback;
    private NumberPicker hourPicker;
    private NumberPicker minutePicker;
    private int editingId;
    private boolean editingEnabled;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        alarmClock = new AlarmClock(this);
        appearance = getSharedPreferences("appearance", MODE_PRIVATE);
        if (state != null) page = Page.valueOf(state.getString("page", Page.ALARMS.name()));

        if (Build.VERSION.SDK_INT >= 30) getWindow().setDecorFitsSystemWindows(false);
        else getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);

        scroll = new ScrollView(this);
        scroll.setBackgroundColor(INK);
        scroll.setFillViewport(true);
        scroll.setVerticalScrollBarEnabled(false);
        scroll.setLayoutDirection(View.LAYOUT_DIRECTION_LTR);
        scroll.setOnApplyWindowInsetsListener((view, insets) -> {
            if (Build.VERSION.SDK_INT >= 30) {
                android.graphics.Insets bars = insets.getInsets(
                        WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
                view.setPadding(bars.left, bars.top, bars.right, bars.bottom);
            } else {
                view.setPadding(insets.getSystemWindowInsetLeft(), insets.getSystemWindowInsetTop(),
                        insets.getSystemWindowInsetRight(), insets.getSystemWindowInsetBottom());
            }
            return insets;
        });

        FrameLayout viewport = new FrameLayout(this);
        scroll.addView(viewport, new ScrollView.LayoutParams(MATCH, WRAP));
        content = column();
        content.setPadding(dp(20), dp(4), dp(20), dp(28));
        viewport.addView(content, new FrameLayout.LayoutParams(MATCH, WRAP, Gravity.TOP | Gravity.CENTER_HORIZONTAL));
        viewport.addOnLayoutChangeListener((view, left, top, right, bottom, oldLeft, oldTop, oldRight, oldBottom) -> {
            int width = Math.min(dp(540), right - left);
            if (width > 0 && content.getLayoutParams().width != width) {
                ViewGroup.LayoutParams params = content.getLayoutParams();
                params.width = width;
                content.setLayoutParams(params);
            }
        });

        setContentView(scroll);
        renderPage();
        syncRinging();
        if (ringingAt == 0 && state != null && state.containsKey("editor_id")) {
            openEditor(state.getInt("editor_id"), state.getInt("editor_hour"),
                    state.getInt("editor_minute"), state.getBoolean("editor_enabled"));
        }
    }

    @Override protected void onStart() {
        super.onStart();
        IntentFilter filter = new IntentFilter(AlarmClock.ACTION_RING_CHANGED);
        if (Build.VERSION.SDK_INT >= 33) registerReceiver(ringingChanges, filter, RECEIVER_NOT_EXPORTED);
        else registerLegacyRingReceiver(filter);
    }

    @SuppressLint("UnspecifiedRegisterReceiverFlag")
    private void registerLegacyRingReceiver(IntentFilter filter) {
        // Before API 33, the signature permission restricts who can send ring updates.
        registerReceiver(ringingChanges, filter, getPackageName() + ".RING_STATE", null);
    }

    @Override protected void onResume() {
        super.onResume();
        resumed = true;
        alarmClock.reschedule();
        syncRinging();
        renderAlarmList();
        queueSleepy(26_000);
    }

    @Override protected void onPause() {
        super.onPause();
        resumed = false;
        clearSleepy();
    }

    @Override protected void onStop() {
        unregisterReceiver(ringingChanges);
        super.onStop();
    }

    @Override protected void onDestroy() {
        if (secondaryDialog != null) secondaryDialog.dismiss();
        if (editor != null) editor.dismiss();
        super.onDestroy();
    }

    @Override protected void onSaveInstanceState(Bundle state) {
        super.onSaveInstanceState(state);
        state.putString("page", page.name());
        if (editor != null) {
            state.putInt("editor_id", editingId);
            state.putInt("editor_hour", pickerValue(hourPicker));
            state.putInt("editor_minute", pickerValue(minutePicker));
            state.putBoolean("editor_enabled", editingEnabled);
        }
    }

    @SuppressLint("GestureBackNavigation")
    @SuppressWarnings("deprecation")
    @Override public void onBackPressed() {
        if (page == Page.ALARMS || ringingAt != 0) super.onBackPressed();
        else navigateBack();
    }

    private void navigateBack() {
        openPage(page == Page.ADVANCED ? Page.SETTINGS : Page.ALARMS);
    }

    private void openPage(Page nextPage) {
        page = nextPage;
        renderPage();
        queueSleepy(26_000);
    }

    private void syncRinging() {
        long occurrence = alarmClock.ringingAt();
        if (ringingAt == occurrence) return;
        ringingAt = occurrence;
        boolean active = ringingAt != 0;
        if (Build.VERSION.SDK_INT >= 27) {
            setShowWhenLocked(active);
            setTurnScreenOn(active);
        } else {
            int flags = WindowManager.LayoutParams.FLAG_SHOW_WHEN_LOCKED
                    | WindowManager.LayoutParams.FLAG_TURN_SCREEN_ON;
            if (active) getWindow().addFlags(flags);
            else getWindow().clearFlags(flags);
        }
        if (active && secondaryDialog != null) secondaryDialog.dismiss();
        if (active && editor != null) editor.dismiss();
        renderPage();
        queueSleepy(26_000);
    }

    private void renderPage() {
        clearSleepy();
        sleepy = null;
        alarmList = null;
        content.removeAllViews();
        scroll.scrollTo(0, 0);
        if (ringingAt != 0) renderRinging();
        else if (page == Page.ALARMS) renderHome();
        else renderSettings();

        if (Build.VERSION.SDK_INT >= 33) updateBackCallback();
    }

    @TargetApi(33)
    private void updateBackCallback() {
        if (backCallback != null) {
            getOnBackInvokedDispatcher().unregisterOnBackInvokedCallback(
                    (android.window.OnBackInvokedCallback) backCallback);
            backCallback = null;
        }
        if (page != Page.ALARMS && ringingAt == 0) {
            android.window.OnBackInvokedCallback callback = this::navigateBack;
            backCallback = callback;
            getOnBackInvokedDispatcher().registerOnBackInvokedCallback(
                    OnBackInvokedDispatcher.PRIORITY_DEFAULT, callback);
        }
    }

    private void renderHome() {
        boolean elarm = alarmClock.isElarm();
        LinearLayout header = row();
        LinearLayout.LayoutParams name = new LinearLayout.LayoutParams(0, WRAP, 1);
        if (elarm) {
            TextView title = label(R.string.elarm, 34, CREAM, SERIF);
            if (Build.VERSION.SDK_INT >= 28) title.setAccessibilityHeading(true);
            header.addView(title, name);
        } else {
            ImageView mark = icon(R.drawable.ui_hourglass);
            header.addView(mark, new LinearLayout.LayoutParams(dp(17), dp(18)));
            TextView wordmark = label(R.string.brand, 11, SAND, MEDIUM);
            wordmark.setLetterSpacing(.22f);
            name.setMarginStart(dp(9));
            header.addView(wordmark, name);
        }
        header.addView(iconButton(R.drawable.ui_gear, R.string.settings, () -> openPage(Page.SETTINGS)),
                new LinearLayout.LayoutParams(dp(48), dp(48)));
        content.addView(header, full());

        if (elarm) {
            content.addView(label(R.string.elarm_active, 15, MUTED, Typeface.DEFAULT), marginTop(4));
        } else {
            buildHero();
            languages = label(R.string.languages, 14, MUTED, SERIF_ITALIC);
            languages.setLineSpacing(dp(2), 1);
            languages.setPadding(dp(4), 0, dp(4), 0);
            content.addView(languages, marginTop(12));
            applyMode(appearance.getBoolean(SHI, false));
        }

        LinearLayout actions = row();
        TextView heading = label(R.string.alarms, 30, CREAM, SERIF);
        if (Build.VERSION.SDK_INT >= 28) heading.setAccessibilityHeading(true);
        actions.addView(heading, new LinearLayout.LayoutParams(0, WRAP, 1));
        Button add = button(R.string.add_alarm_button, true);
        add.setContentDescription(getString(R.string.add_alarm));
        add.setOnClickListener(view -> openEditor(0, 7, 0, true));
        actions.addView(add, new LinearLayout.LayoutParams(WRAP, WRAP));
        content.addView(actions, marginTop(20));

        alarmList = column();
        content.addView(alarmList, marginTop(10));
        renderAlarmList();
    }

    private void buildHero() {
        boolean hourglass = appearance.getBoolean(HOURGLASS, true);
        FrameLayout hero = new FrameLayout(this);
        hero.setBackground(shape(0xff171411, BORDER, 24));
        hero.setClipToOutline(true);
        int height = Math.round(290 * Math.max(1f, getResources().getConfiguration().fontScale));
        if (hourglass) {
            ImageView artwork = icon(R.drawable.hourglass);
            artwork.setScaleType(ImageView.ScaleType.CENTER_CROP);
            artwork.setAlpha(.83f);
            hero.addView(artwork, new FrameLayout.LayoutParams(MATCH, MATCH));
        }

        heroCopy = column();
        heroCopy.setPadding(dp(22), dp(43), dp(18), dp(24));
        heroCopy.setGravity(Gravity.BOTTOM);
        pronunciation = label(R.string.title_pronunciation, 15, SAND, SERIF_ITALIC);
        pronunciation.setLetterSpacing(.1f);
        heroCopy.addView(pronunciation);
        title = label(R.string.title_shaddai, 94, CREAM, SERIF);
        title.setIncludeFontPadding(false);
        if (Build.VERSION.SDK_INT >= 28) title.setAccessibilityHeading(true);
        heroCopy.addView(title, full());
        translation = label(R.string.title_translation, 15, SAND, SERIF_ITALIC);
        heroCopy.addView(translation, marginTop(4));

        View divider = new View(this);
        divider.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        divider.setBackgroundColor(SAND);
        LinearLayout.LayoutParams rule = new LinearLayout.LayoutParams(dp(28), dp(1));
        rule.topMargin = dp(18);
        rule.bottomMargin = dp(12);
        heroCopy.addView(divider, rule);
        heroCopy.addView(label(R.string.premise, 17, CREAM, MEDIUM));
        heroCopy.addView(label(R.string.premise_answer, 15, MUTED, SERIF_ITALIC), marginTop(4));
        hero.addView(heroCopy, new FrameLayout.LayoutParams(MATCH, MATCH));

        if (hourglass) {
            sleepy = label(R.string.sleepy, 16, CREAM, SERIF_ITALIC);
            sleepy.setGravity(Gravity.CENTER_VERTICAL);
            sleepy.setLineSpacing(dp(3), 1);
            sleepy.setPadding(dp(16), dp(8), dp(16), dp(8));
            sleepy.setBackground(shape(0xb0100c09, 0, 17));
            sleepy.setVisibility(View.INVISIBLE);
            FrameLayout.LayoutParams quote = new FrameLayout.LayoutParams(MATCH, MATCH);
            quote.setMargins(dp(10), dp(66), dp(10), dp(10));
            hero.addView(sleepy, quote);
        }

        Switch mode = toggle(appearance.getBoolean(SHI, false));
        mode.setTextColor(CREAM);
        mode.setTypeface(MEDIUM);
        mode.setTextSize(12);
        mode.setTextDirection(View.TEXT_DIRECTION_LTR);
        mode.setSwitchPadding(dp(7));
        mode.setMinHeight(dp(48));
        mode.setPadding(dp(11), 0, dp(9), 0);
        mode.setBackground(pressable(0xe8221c18, BORDER, 22, 0x30ffffff));
        setModeLabel(mode);
        mode.setOnCheckedChangeListener((control, checked) -> {
            appearance.edit().putBoolean(SHI, checked).apply();
            clearSleepy();
            setModeLabel(mode);
            applyMode(checked);
            queueSleepy(26_000);
        });
        FrameLayout.LayoutParams toggle = new FrameLayout.LayoutParams(WRAP, dp(48), Gravity.TOP | Gravity.END);
        toggle.topMargin = dp(12);
        toggle.setMarginEnd(dp(12));
        hero.addView(mode, toggle);

        View frame = new View(this);
        frame.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        frame.setBackground(shape(0, BORDER, 24));
        hero.addView(frame, new FrameLayout.LayoutParams(MATCH, MATCH));

        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(MATCH, dp(height));
        params.topMargin = dp(8);
        content.addView(hero, params);
    }

    private void setModeLabel(Switch mode) {
        String name = getString(mode.isChecked() ? R.string.mode_shi : R.string.mode_shaddai);
        mode.setText("\u200e" + name);
        mode.setContentDescription(name);
    }

    private void applyMode(boolean shi) {
        title.setText(shi ? R.string.title_shi : R.string.title_shaddai);
        title.setTextSize(shi ? 56 : 94);
        title.setLetterSpacing(shi ? .015f : -.075f);
        pronunciation.setVisibility(shi ? View.VISIBLE : View.GONE);
        translation.setVisibility(shi ? View.VISIBLE : View.GONE);
        languages.setVisibility(shi ? View.VISIBLE : View.GONE);
    }

    private void queueSleepy(long delay) {
        handler.removeCallbacks(showSleepy);
        if (resumed && sleepy != null && editor == null && secondaryDialog == null) handler.postDelayed(showSleepy, delay);
    }

    private void revealSleepy() {
        if (sleepy == null || editor != null || !resumed) return;
        heroCopy.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS);
        heroCopy.animate().alpha(0f).setDuration(1_300).start();
        sleepy.setVisibility(View.VISIBLE);
        sleepy.setAlpha(0f);
        sleepy.animate().alpha(1f).setDuration(3_400).start();
        handler.postDelayed(hideSleepy, 38_000);
    }

    private void fadeSleepy() {
        final TextView quote = sleepy;
        if (quote == null) return;
        quote.animate().alpha(0f).setDuration(2_600).withEndAction(() -> {
            quote.setVisibility(View.INVISIBLE);
            heroCopy.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_AUTO);
            heroCopy.animate().alpha(1f).setDuration(950).start();
        }).start();
        queueSleepy(150_000);
    }

    private void clearSleepy() {
        handler.removeCallbacks(showSleepy);
        handler.removeCallbacks(hideSleepy);
        if (sleepy == null) return;
        sleepy.animate().cancel();
        sleepy.setVisibility(View.INVISIBLE);
        heroCopy.animate().cancel();
        heroCopy.setAlpha(1f);
        heroCopy.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_AUTO);
    }

    private void renderAlarmList() {
        if (alarmList == null) return;
        alarmList.removeAllViews();
        List<AlarmClock.Alarm> alarms = alarmClock.alarms();
        boolean enabled = !alarmClock.isElarm() && alarms.stream().anyMatch(alarm -> alarm.enabled);
        if (enabled && !alarmClock.canSchedule()) {
            alarmList.addView(accessCard(R.string.allow_exact_title, R.string.allow_exact_hint,
                    R.string.allow_exact, this::openExactAlarmSettings));
        } else if (enabled && !alarmClock.canNotifyAlarm()) {
            Button notifications = button(R.string.allow_notifications, false);
            notifications.setOnClickListener(view -> offerNotifications());
            alarmList.addView(notifications, full());
        }

        if (alarms.isEmpty()) alarmList.addView(emptyState(), full());
        for (AlarmClock.Alarm alarm : alarms) {
            LinearLayout.LayoutParams params = full();
            if (alarmList.getChildCount() > 0) params.topMargin = dp(8);
            alarmList.addView(alarmCard(alarm), params);
        }
    }

    private View emptyState() {
        LinearLayout panel = row();
        panel.setPadding(dp(16), dp(17), dp(14), dp(17));
        panel.setMinimumHeight(dp(92));
        panel.setBackground(shape(CARD, BORDER, 20));
        FrameLayout emblem = new FrameLayout(this);
        emblem.setBackground(shape(0xff2b2119, BORDER, 30));
        emblem.addView(icon(R.drawable.ui_bell),
                new FrameLayout.LayoutParams(dp(23), dp(23), Gravity.CENTER));
        panel.addView(emblem, new LinearLayout.LayoutParams(dp(46), dp(46)));

        LinearLayout copy = column();
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(0, WRAP, 1);
        params.setMarginStart(dp(13));
        copy.addView(label(R.string.empty, 17, CREAM, MEDIUM));
        copy.addView(label(R.string.empty_hint, 14, MUTED, Typeface.DEFAULT), marginTop(4));
        panel.addView(copy, params);
        return panel;
    }

    private View alarmCard(AlarmClock.Alarm alarm) {
        LinearLayout card = row();
        card.setPadding(dp(5), 0, dp(16), 0);
        card.setBackground(shape(CARD, BORDER, 20));
        String time = decimalTime(alarm.hour, alarm.minute);
        LinearLayout tap = column();
        tap.setPadding(dp(13), dp(12), dp(6), dp(12));
        tap.setBackground(pressable(0, 0, 18, 0x20ffffff));
        tap.addView(label(baseDigits(alarm.hour) + ":" + baseDigits(alarm.minute),
                33, alarm.enabled ? CREAM : MUTED, SERIF));
        tap.addView(label(getString(R.string.daily_time, time), 13, MUTED, Typeface.DEFAULT), marginTop(2));
        String description = getString(R.string.edit_time, time);
        if (alarm.enabled && alarm.snoozedUntil > System.currentTimeMillis()) {
            ZonedDateTime until = Instant.ofEpochMilli(alarm.snoozedUntil).atZone(ZoneId.systemDefault());
            String snooze = getString(R.string.snoozed_until, decimalTime(until.getHour(), until.getMinute()));
            tap.addView(label(snooze, 13, SAND, Typeface.DEFAULT), marginTop(2));
            description += ". " + snooze;
        }
        tap.setContentDescription(description);
        tap.setFocusable(true);
        tap.setOnClickListener(view -> openEditor(alarm.id, alarm.hour, alarm.minute, alarm.enabled));
        card.addView(tap, new LinearLayout.LayoutParams(0, WRAP, 1));

        Switch on = toggle(alarm.enabled);
        on.setMinimumHeight(dp(48));
        on.setMinimumWidth(dp(48));
        on.setContentDescription(getString(R.string.alarm_switch, time));
        on.setOnCheckedChangeListener((control, checked) -> {
            alarmClock.save(alarm.id, alarm.hour, alarm.minute, checked);
            renderAlarmList();
            if (checked) requestInitialNotifications();
        });
        card.addView(on, new LinearLayout.LayoutParams(WRAP, WRAP));
        return card;
    }

    private void openEditor(int id, int hour, int minute, boolean enabled) {
        clearSleepy();
        editingId = id;
        editingEnabled = enabled;
        LinearLayout form = column();
        form.setPadding(dp(24), dp(8), dp(24), dp(16));
        LinearLayout wheels = row();
        hourPicker = picker(23, hour, R.string.hour_base);
        minutePicker = picker(59, minute, R.string.minute_base);
        TextView preview = label(editorPreview(), 23, SAND, SERIF);
        preview.setGravity(Gravity.CENTER);
        preview.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        Runnable updatePreview = () -> preview.setText(editorPreview());
        addPickerColumn(wheels, hourPicker, R.string.hour_base_label, R.string.hour_base, updatePreview);
        addPickerColumn(wheels, minutePicker, R.string.minute_base_label, R.string.minute_base, updatePreview);
        form.addView(wheels, full());
        form.addView(preview, marginTop(12));
        NumberPicker.OnValueChangeListener update = (picker, old, value) -> updatePreview.run();
        hourPicker.setOnValueChangedListener(update);
        minutePicker.setOnValueChangedListener(update);
        if (!alarmClock.isElarm()) {
            form.addView(label(R.string.base_one, 14, MUTED, SERIF_ITALIC), marginTop(11));
        }

        ScrollView body = new ScrollView(this);
        body.addView(form, new ScrollView.LayoutParams(MATCH, WRAP));
        AlertDialog.Builder dialog = new AlertDialog.Builder(this)
                .setTitle(id == 0 ? R.string.add_alarm : R.string.edit_alarm)
                .setView(body)
                .setNegativeButton(android.R.string.cancel, null)
                .setPositiveButton(R.string.save_alarm, (view, action) -> {
                    alarmClock.save(id, pickerValue(hourPicker), pickerValue(minutePicker), enabled);
                    renderAlarmList();
                    if (enabled) requestInitialNotifications();
                });
        if (id != 0) dialog.setNeutralButton(R.string.delete_alarm, (view, action) -> confirmDelete(id, hour, minute));

        editor = dialog.create();
        editor.setOnDismissListener(view -> {
            editor = null;
            queueSleepy(26_000);
        });
        editor.show();
    }

    private NumberPicker picker(int maximum, int value, int field) {
        NumberPicker picker = new NumberPicker(this);
        picker.setDescendantFocusability(NumberPicker.FOCUS_BLOCK_DESCENDANTS);
        picker.setMinValue(0);
        picker.setMaxValue(maximum - 1);
        String[] labels = new String[maximum];
        for (int index = 0; index < labels.length; index++) labels[index] = baseDigits(index == 0 ? 0 : index + 1);
        picker.setDisplayedValues(labels);
        picker.setValue(value == 0 ? 0 : value - 1);
        picker.setContentDescription(getString(field));
        if (Build.VERSION.SDK_INT >= 29) {
            picker.setTextColor(CREAM);
            picker.setTextSize(TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_SP, 25, getResources().getDisplayMetrics()));
            picker.setSelectionDividerHeight(dp(1));
        }
        return picker;
    }

    private void addPickerColumn(LinearLayout wheels, NumberPicker picker, int caption, int field,
                                 Runnable updatePreview) {
        LinearLayout column = column();
        column.setGravity(Gravity.CENTER);
        TextView label = label(caption, 11, MUTED, MEDIUM);
        label.setGravity(Gravity.CENTER);
        label.setLetterSpacing(.12f);
        column.addView(label, full());
        column.addView(picker, new LinearLayout.LayoutParams(MATCH, dp(124)));
        Button choose = button(getString(R.string.choose_base, getString(field)), false);
        choose.setTextSize(12);
        choose.setPadding(dp(6), 0, dp(6), 0);
        choose.setOnClickListener(view -> chooseBase(picker, field, updatePreview));
        LinearLayout.LayoutParams button = full();
        button.setMargins(dp(4), 0, dp(4), 0);
        column.addView(choose, button);
        wheels.addView(column, new LinearLayout.LayoutParams(0, WRAP, 1));
    }

    private void chooseBase(NumberPicker picker, int field, Runnable updatePreview) {
        String[] choices = new String[picker.getMaxValue() + 1];
        choices[0] = getString(R.string.zero_choice);
        for (int index = 1; index < choices.length; index++) {
            int base = index + 1;
            choices[index] = getString(R.string.base_choice, base, baseDigits(base));
        }
        showSecondary(new AlertDialog.Builder(this)
                .setTitle(getString(R.string.choose_base, getString(field)))
                .setSingleChoiceItems(choices, picker.getValue(), (dialog, selected) -> {
                    picker.setValue(selected);
                    updatePreview.run();
                    dialog.dismiss();
                })
                .setNegativeButton(android.R.string.cancel, null));
    }

    private void showSecondary(AlertDialog.Builder builder) {
        clearSleepy();
        secondaryDialog = builder.create();
        secondaryDialog.setOnDismissListener(dialog -> {
            secondaryDialog = null;
            queueSleepy(26_000);
        });
        secondaryDialog.show();
    }

    private static int pickerValue(NumberPicker picker) {
        int index = picker.getValue();
        return index == 0 ? 0 : index + 1;
    }

    private String editorPreview() {
        return getString(R.string.local_time, decimalTime(pickerValue(hourPicker), pickerValue(minutePicker)));
    }

    private void confirmDelete(int id, int hour, int minute) {
        showSecondary(new AlertDialog.Builder(this)
                .setMessage(getString(R.string.delete_alarm_prompt, decimalTime(hour, minute)))
                .setNegativeButton(android.R.string.cancel, null)
                .setPositiveButton(R.string.delete_alarm, (view, action) -> {
                    alarmClock.delete(id);
                    renderAlarmList();
                }));
    }

    private void renderSettings() {
        boolean elarm = alarmClock.isElarm();
        if (elarm && page == Page.ADVANCED) page = Page.SETTINGS;
        LinearLayout header = row();
        header.addView(iconButton(R.drawable.ui_back, R.string.back, this::navigateBack),
                new LinearLayout.LayoutParams(dp(48), dp(48)));
        TextView heading = label(page == Page.SETTINGS ? R.string.settings : R.string.advanced, 29, CREAM, SERIF);
        if (Build.VERSION.SDK_INT >= 28) heading.setAccessibilityHeading(true);
        LinearLayout.LayoutParams title = new LinearLayout.LayoutParams(0, WRAP, 1);
        title.setMarginStart(dp(12));
        header.addView(heading, title);
        content.addView(header, full());
        if (page == Page.ADVANCED) {
            content.addView(accessCard(R.string.advanced_hint, R.string.correction_promises,
                    R.string.correction, this::beginCorrection), marginTop(18));
            return;
        }

        Switch mode = toggle(elarm);
        mode.setOnCheckedChangeListener((view, enabled) -> {
            if (enabled) {
                view.setChecked(false);
                showSecondary(new AlertDialog.Builder(this)
                        .setTitle(R.string.elarm)
                        .setMessage(R.string.elarm_warning)
                        .setNegativeButton(android.R.string.cancel, null)
                        .setPositiveButton(R.string.enable_elarm, (dialog, action) -> changeElarm(true)));
            } else {
                changeElarm(false);
            }
        });
        content.addView(settingsSwitch(R.string.elarm, R.string.elarm_hint, mode), marginTop(18));
        content.addView(settingsRow(R.string.mo_sleep, snoozeDuration(alarmClock.snoozeMinutes()),
                this::chooseSnooze), marginTop(8));
        if (elarm) return;

        Switch hourglass = toggle(appearance.getBoolean(HOURGLASS, true));
        hourglass.setOnCheckedChangeListener((view, value) -> appearance.edit().putBoolean(HOURGLASS, value).apply());
        content.addView(settingsSwitch(R.string.background_setting, R.string.background_setting_hint, hourglass),
                marginTop(8));
        content.addView(settingsRow(R.string.notification_setting, getString(R.string.notification_setting_hint),
                this::offerNotifications), marginTop(8));
        if (Build.VERSION.SDK_INT >= 34 && !alarmClock.canUseFullScreenIntent()) {
            content.addView(settingsRow(R.string.lock_screen_setting, getString(R.string.lock_screen_hint),
                    () -> startActivity(systemSettings(Settings.ACTION_MANAGE_APP_USE_FULL_SCREEN_INTENT))), marginTop(8));
        }
        content.addView(settingsRow(R.string.advanced, getString(R.string.advanced_hint),
                () -> openPage(Page.ADVANCED)), marginTop(8));
    }

    private void changeElarm(boolean enabled) {
        alarmClock.setElarm(enabled);
        openPage(Page.SETTINGS);
    }

    private String snoozeDuration(int minutes) {
        return minutes == 0 ? getString(R.string.snooze_off)
                : getResources().getQuantityString(R.plurals.snooze_duration, minutes, minutes);
    }

    private void chooseSnooze() {
        int current = alarmClock.snoozeMinutes();
        int selected = -1;
        String[] choices = new String[SNOOZE_DURATIONS.length];
        for (int index = 0; index < choices.length; index++) {
            int duration = SNOOZE_DURATIONS[index];
            choices[index] = snoozeDuration(duration);
            if (current == duration) selected = index;
        }
        showSecondary(new AlertDialog.Builder(this)
                .setTitle(R.string.mo_sleep)
                .setSingleChoiceItems(choices, selected, (dialog, index) -> {
                    alarmClock.setSnoozeMinutes(SNOOZE_DURATIONS[index]);
                    dialog.dismiss();
                    renderPage();
                })
                .setNegativeButton(android.R.string.cancel, null));
    }

    private View settingsSwitch(int title, int hint, Switch control) {
        LinearLayout row = row();
        row.setPadding(dp(16), dp(12), dp(16), dp(12));
        row.setBackground(shape(CARD, BORDER, 18));
        row.addView(settingsCopy(title, getString(hint)), new LinearLayout.LayoutParams(0, WRAP, 1));
        control.setMinHeight(dp(48));
        control.setContentDescription(getString(title));
        row.addView(control, new LinearLayout.LayoutParams(WRAP, WRAP));
        return row;
    }

    private View settingsRow(int title, String hint, Runnable open) {
        LinearLayout row = row();
        row.setPadding(dp(16), dp(14), dp(16), dp(14));
        row.setBackground(pressable(CARD, BORDER, 18, 0x25ffffff));
        row.setFocusable(true);
        row.setOnClickListener(view -> open.run());
        row.addView(settingsCopy(title, hint), new LinearLayout.LayoutParams(0, WRAP, 1));
        TextView arrow = label("›", 27, SAND, Typeface.DEFAULT);
        arrow.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        row.addView(arrow);
        return row;
    }

    private LinearLayout settingsCopy(int title, String hint) {
        LinearLayout copy = column();
        copy.addView(label(title, 17, CREAM, MEDIUM));
        copy.addView(label(hint, 14, MUTED, Typeface.DEFAULT), marginTop(4));
        return copy;
    }

    private View accessCard(int title, int hint, int cta, Runnable action) {
        LinearLayout card = settingsCopy(title, getString(hint));
        card.setPadding(dp(16), dp(14), dp(16), dp(14));
        card.setBackground(shape(CARD, BORDER, 18));
        Button button = button(cta, false);
        button.setOnClickListener(view -> action.run());
        card.addView(button, marginTop(10));
        return card;
    }

    private void renderRinging() {
        LinearLayout ring = column();
        ring.setGravity(Gravity.CENTER);
        ring.setPadding(dp(24), dp(32), dp(24), dp(28));
        ring.setBackground(shape(CARD, BORDER, 24));
        ring.addView(icon(R.drawable.ui_bell), new LinearLayout.LayoutParams(dp(48), dp(48)));
        TextView wake = label(R.string.ringing, 49, CREAM, SERIF);
        wake.setGravity(Gravity.CENTER);
        if (Build.VERSION.SDK_INT >= 28) wake.setAccessibilityHeading(true);
        ring.addView(wake, marginTop(22));
        Button dismiss = button(R.string.dismiss_alarm, true);
        dismiss.setOnClickListener(view -> {
            alarmClock.dismiss();
            syncRinging();
        });
        ring.addView(dismiss, marginTop(24));
        if (alarmClock.snoozeMinutes() > 0) {
            long occurrence = ringingAt;
            Button snooze = button(R.string.mo_sleep, false);
            snooze.setOnClickListener(view -> {
                if (!alarmClock.snooze(occurrence) && alarmClock.ringingAt() == occurrence) {
                    Toast.makeText(this, R.string.snooze_failed, Toast.LENGTH_SHORT).show();
                }
                syncRinging();
            });
            ring.addView(snooze, marginTop(10));
        }
        content.addView(ring, marginTop(28));
    }

    private void openExactAlarmSettings() {
        if (Build.VERSION.SDK_INT >= 31) startActivity(systemSettings(Settings.ACTION_REQUEST_SCHEDULE_EXACT_ALARM));
    }

    private Intent systemSettings(String action) {
        return new Intent(action, Uri.fromParts("package", getPackageName(), null));
    }

    private boolean missingRuntimeNotificationPermission() {
        return Build.VERSION.SDK_INT >= 33
                && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED;
    }

    private boolean canPromptNotifications() {
        return Build.VERSION.SDK_INT >= 33 && missingRuntimeNotificationPermission()
                && (!appearance.getBoolean(ASKED_NOTIFICATIONS, false)
                    || shouldShowRequestPermissionRationale(Manifest.permission.POST_NOTIFICATIONS));
    }

    private void requestInitialNotifications() {
        if (!alarmClock.isElarm() && missingRuntimeNotificationPermission()
                && !appearance.getBoolean(ASKED_NOTIFICATIONS, false)) {
            requestNotificationPermission(ASK_NOTIFICATIONS);
        }
    }

    private void offerNotifications() {
        if (canPromptNotifications()) {
            requestNotificationPermission(ASK_NOTIFICATIONS);
        } else {
            startActivity(new Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS)
                    .putExtra(Settings.EXTRA_APP_PACKAGE, getPackageName()));
        }
    }

    private void requestNotificationPermission(int request) {
        if (Build.VERSION.SDK_INT < 33) return;
        appearance.edit().putBoolean(ASKED_NOTIFICATIONS, true).apply();
        requestPermissions(new String[] { Manifest.permission.POST_NOTIFICATIONS }, request);
    }

    private void beginCorrection() {
        if (canPromptNotifications()) requestNotificationPermission(ASK_CORRECTION_NOTIFICATION);
        else correctMath();
    }

    private void correctMath() {
        if (alarmClock.isElarm()) return;
        alarmClock.correctMath();
        openPage(Page.ALARMS);
        if (alarmClock.canNotifyMath()) {
            Toast.makeText(this, R.string.correction_result, Toast.LENGTH_SHORT).show();
        } else {
            showSecondary(new AlertDialog.Builder(this)
                    .setTitle(R.string.correction_result)
                    .setMessage(AlarmClock.MATH_REBUKE)
                    .setPositiveButton(android.R.string.ok, null));
        }
    }

    @Override public void onRequestPermissionsResult(int request, String[] permissions, int[] results) {
        super.onRequestPermissionsResult(request, permissions, results);
        if (request == ASK_CORRECTION_NOTIFICATION) correctMath();
        else if (request == ASK_NOTIFICATIONS) renderAlarmList();
    }

    private static String decimalTime(int hour, int minute) {
        return String.format(Locale.ROOT, "%02d:%02d", hour, minute);
    }

    private static String baseDigits(int value) {
        if (value == 0) return "00";
        StringBuilder result = new StringBuilder("10");
        if (value >= 10) result.append(SUBSCRIPTS.charAt(value / 10));
        return result.append(SUBSCRIPTS.charAt(value % 10)).toString();
    }

    private int dp(float amount) {
        return Math.round(amount * getResources().getDisplayMetrics().density);
    }

    private GradientDrawable shape(int fill, int stroke, int corners) {
        GradientDrawable background = new GradientDrawable();
        background.setColor(fill);
        if (stroke != 0) background.setStroke(dp(1), stroke);
        background.setCornerRadius(dp(corners));
        return background;
    }

    private RippleDrawable pressable(int fill, int stroke, int corners, int ripple) {
        return new RippleDrawable(ColorStateList.valueOf(ripple), shape(fill, stroke, corners),
                shape(0xffffffff, 0, corners));
    }

    private LinearLayout column() {
        LinearLayout layout = new LinearLayout(this);
        layout.setOrientation(LinearLayout.VERTICAL);
        return layout;
    }

    private LinearLayout row() {
        LinearLayout layout = new LinearLayout(this);
        layout.setOrientation(LinearLayout.HORIZONTAL);
        layout.setGravity(Gravity.CENTER_VERTICAL);
        return layout;
    }

    private LinearLayout.LayoutParams full() {
        return new LinearLayout.LayoutParams(MATCH, WRAP);
    }

    private LinearLayout.LayoutParams marginTop(int margin) {
        LinearLayout.LayoutParams params = full();
        params.topMargin = dp(margin);
        return params;
    }

    private TextView label(int text, float size, int color, Typeface typeface) {
        return label(getString(text), size, color, typeface);
    }

    private TextView label(String text, float size, int color, Typeface typeface) {
        TextView label = new TextView(this);
        label.setText(text);
        label.setTextSize(size);
        label.setTextColor(color);
        label.setTypeface(typeface);
        return label;
    }

    private ImageView icon(int resource) {
        ImageView view = new ImageView(this);
        view.setImageResource(resource);
        view.setScaleType(ImageView.ScaleType.CENTER_INSIDE);
        view.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        return view;
    }

    private ImageButton iconButton(int resource, int description, Runnable click) {
        ImageButton view = new ImageButton(this);
        view.setImageResource(resource);
        view.setScaleType(ImageView.ScaleType.CENTER_INSIDE);
        view.setBackground(pressable(CARD, BORDER, 24, 0x25ffffff));
        view.setContentDescription(getString(description));
        view.setOnClickListener(button -> click.run());
        return view;
    }

    private Button button(int text, boolean accent) {
        return button(getString(text), accent);
    }

    private Button button(String text, boolean accent) {
        Button button = new Button(this);
        button.setText(text);
        button.setAllCaps(false);
        button.setTypeface(MEDIUM);
        button.setTextSize(14);
        button.setTextColor(accent ? 0xff24180d : SAND);
        button.setPadding(dp(15), 0, dp(15), 0);
        button.setMinWidth(0);
        button.setMinHeight(dp(48));
        button.setMinimumHeight(dp(48));
        button.setStateListAnimator(null);
        button.setBackground(pressable(accent ? SAND : 0xff2b2119, accent ? 0 : BORDER, 15,
                accent ? 0x3024180d : 0x30ffffff));
        return button;
    }

    private Switch toggle(boolean checked) {
        Switch toggle = new Switch(this);
        toggle.setShowText(false);
        toggle.setChecked(checked);
        int[][] states = { { android.R.attr.state_checked }, { } };
        toggle.setThumbTintList(new ColorStateList(states, new int[] { SAND, 0xffc0a88c }));
        toggle.setTrackTintList(new ColorStateList(states, new int[] { 0xff916840, 0xff5a4e43 }));
        return toggle;
    }
}
