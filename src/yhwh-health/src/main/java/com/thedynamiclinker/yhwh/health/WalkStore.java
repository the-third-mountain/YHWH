package com.thedynamiclinker.yhwh.health;

import android.content.Context;
import android.content.SharedPreferences;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

final class WalkStore {
    private static final String DAY = "day";
    private static final String STEPS = "steps";
    private static final String ENABLED = "enabled";
    private static final String FAILED = "failed";
    private static final String MESSAGE = "message";
    private static final String LEAVE_NEXT = "leave_next";
    private static final double METERS_PER_STEP = 0.75;

    final SharedPreferences preferences;

    WalkStore(Context context) {
        preferences = context.getSharedPreferences("walking", Context.MODE_PRIVATE);
    }

    int stepsToday() {
        return stepsOn(LocalDate.now().toEpochDay());
    }

    private int stepsOn(long day) {
        return preferences.getLong(DAY, Long.MIN_VALUE) == day ? preferences.getInt(STEPS, 0) : 0;
    }

    void addSteps(int steps, long lastStepMillis) {
        long today = LocalDate.now().toEpochDay();
        long day = Instant.ofEpochMilli(lastStepMillis).atZone(ZoneId.systemDefault())
                .toLocalDate().toEpochDay();
        if (day != today) return;

        preferences.edit().putLong(DAY, day).putInt(STEPS, stepsOn(day) + steps).apply();
    }

    static double distance(int steps, boolean miles) {
        return steps * METERS_PER_STEP / (miles ? 1_609.344 : 1_000.0);
    }

    boolean enabled() {
        return preferences.getBoolean(ENABLED, false);
    }

    void setEnabled(boolean enabled) {
        preferences.edit().putBoolean(ENABLED, enabled).remove(FAILED).apply();
    }

    void markTrackingFailed() {
        preferences.edit().putBoolean(ENABLED, false).putBoolean(FAILED, true).apply();
    }

    boolean trackingFailed() {
        return preferences.getBoolean(FAILED, false);
    }

    String message(String initial) {
        return preferences.getString(MESSAGE, initial);
    }

    void remember(String message, WalkingCadence.Line line) {
        SharedPreferences.Editor edit = preferences.edit().putString(MESSAGE, message);
        if (line == WalkingCadence.Line.GET_UP || line == WalkingCadence.Line.LEAVE_HOME) {
            edit.putBoolean(LEAVE_NEXT, line == WalkingCadence.Line.GET_UP);
        }
        edit.apply();
    }

    WalkingCadence.Line nextIdleLine() {
        return preferences.getBoolean(LEAVE_NEXT, false)
                ? WalkingCadence.Line.LEAVE_HOME : WalkingCadence.Line.GET_UP;
    }
}
