package com.thedynamiclinker.yhwh.health;

import static com.thedynamiclinker.yhwh.health.WalkingCadence.Line.LAND;
import static com.thedynamiclinker.yhwh.health.WalkingCadence.Line.STARS;
import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNull;

import org.junit.Test;

public class WalkingCadenceTest {
    private final WalkingCadence cadence = new WalkingCadence();

    @Test public void countsNewStepsAfterTheHardwareBaselineAndRebasesAfterReset() {
        assertEquals(0, cadence.counterDelta(650));
        assertEquals(8, cadence.counterDelta(658));
        assertEquals(0, cadence.counterDelta(658));
        assertEquals(0, cadence.counterDelta(2));
        assertEquals(3, cadence.counterDelta(5));
    }

    @Test public void repeatsTheLandPromiseDuringTheWalkAndAfterAStop() {
        assertEquals(LAND, cadence.onSteps(10_000, 10_000, 14));
        assertNull(cadence.onSteps(39_000, 39_000, 14));
        assertNull(cadence.onSteps(68_000, 68_000, 14));
        assertEquals(LAND, cadence.onSteps(70_000, 70_000, 14));
        assertEquals(LAND, cadence.onSteps(101_000, 101_000, 14));
    }

    @Test public void mentionsTheStarsAsSoonAsItGetsDarkAndKeepsPromisingLand() {
        assertEquals(LAND, cadence.onSteps(10_000, 10_000, 19));
        assertEquals(STARS, cadence.onSteps(13_000, 13_000, 20));
        assertNull(cadence.onSteps(43_000, 43_000, 20));
        assertEquals(LAND, cadence.onSteps(73_000, 73_000, 20));
        assertNull(cadence.onSteps(103_000, 103_000, 20));
        assertEquals(STARS, cadence.onSteps(133_000, 133_000, 20));
        assertEquals(LAND, cadence.onSteps(134_000, 134_000, 6));
    }

    @Test public void ignoresDelayedStepsWhenChoosingWhetherToSpeak() {
        assertNull(cadence.onSteps(1_000, 32_000, 2));
        assertEquals(STARS, cadence.onSteps(33_000, 33_000, 2));
        assertNull(cadence.onSteps(33_000, 34_000, 2));
    }
}
