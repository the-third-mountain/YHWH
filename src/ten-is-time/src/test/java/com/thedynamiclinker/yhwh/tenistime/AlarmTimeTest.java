package com.thedynamiclinker.yhwh.tenistime;

import org.junit.Test;

import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

public final class AlarmTimeTest {
    @Test
    public void acceptsZeroAndOtherClockValuesButNeverOne() {
        assertTrue(AlarmTime.isValid(0, 0));
        assertTrue(AlarmTime.isValid(2, 2));
        assertTrue(AlarmTime.isValid(23, 59));
        assertFalse(AlarmTime.isValid(1, 0));
        assertFalse(AlarmTime.isValid(5, 1));
        assertFalse(AlarmTime.isValid(24, 0));
        assertFalse(AlarmTime.isValid(10, 60));
        assertFalse(AlarmTime.isValid(-1, 0));
    }

    @Test
    public void nextAlarmIsStrictlyLaterAndCanCrossMidnight() {
        Instant time = Instant.parse("2026-12-04T23:59:59.999Z");
        Instant midnight = Instant.parse("2026-12-05T00:00:00Z");
        assertEquals(midnight, AlarmTime.next(0, 0, time, ZoneOffset.UTC));
        assertEquals(Instant.parse("2026-12-06T00:00:00Z"),
                AlarmTime.next(0, 0, midnight, ZoneOffset.UTC));
    }

    @Test
    public void snoozeIsOneOccurrenceAlongsideTheDailyAlarm() {
        Instant after = Instant.parse("2026-12-05T00:00:00Z");
        Instant snooze = Instant.parse("2026-12-05T00:10:37Z");
        assertEquals(snooze.toEpochMilli(),
                AlarmTime.nextDelivery(0, 0, snooze.toEpochMilli(), after, ZoneOffset.UTC));
        assertEquals(Instant.parse("2026-12-06T00:00:00Z").toEpochMilli(),
                AlarmTime.nextDelivery(0, 0, snooze.toEpochMilli(), snooze, ZoneOffset.UTC));
        assertEquals(Instant.parse("2026-12-05T00:05:00Z").toEpochMilli(),
                AlarmTime.nextDelivery(0, 5, snooze.toEpochMilli(), after, ZoneOffset.UTC));
    }

    @Test
    public void skipsLocalTimesThatDoNotOccurOnTheSpringTransitionDay() {
        ZoneId chicago = ZoneId.of("America/Chicago");
        assertEquals(Instant.parse("2026-03-09T07:30:00Z"),
                AlarmTime.next(2, 30, Instant.parse("2026-03-08T05:00:00Z"), chicago));
    }

    @Test
    public void choosesTheFirstOfTwoFallBackOccurrences() {
        ZoneId berlin = ZoneId.of("Europe/Berlin");
        Instant first = Instant.parse("2026-10-25T00:30:00Z");
        assertEquals(first,
                AlarmTime.next(2, 30, Instant.parse("2026-10-24T22:00:00Z"), berlin));
        assertEquals(Instant.parse("2026-10-26T01:30:00Z"),
                AlarmTime.next(2, 30, first, berlin));
    }
}
