package com.thedynamiclinker.yhwh.tenistime;

import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.zone.ZoneRules;
import java.util.List;

final class AlarmTime {
    private AlarmTime() {}

    static boolean isValid(int hour, int minute) {
        return hour >= 0 && hour < 24 && hour != 1
                && minute >= 0 && minute < 60 && minute != 1;
    }

    static long nextDelivery(int hour, int minute, long snoozedUntil, Instant after, ZoneId zone) {
        long daily = next(hour, minute, after, zone).toEpochMilli();
        return snoozedUntil > after.toEpochMilli() ? Math.min(snoozedUntil, daily) : daily;
    }

    static Instant next(int hour, int minute, Instant after, ZoneId zone) {
        ZoneRules rules = zone.getRules();
        for (LocalDate day = after.atZone(zone).toLocalDate(); ; day = day.plusDays(1)) {
            LocalDateTime local = day.atTime(hour, minute);
            List<ZoneOffset> offsets = rules.getValidOffsets(local);
            if (!offsets.isEmpty()) {
                // A skipped local time has no occurrence. A repeated time rings only once.
                Instant candidate = local.toInstant(offsets.get(0));
                if (candidate.isAfter(after)) {
                    return candidate;
                }
            }
        }
    }
}
