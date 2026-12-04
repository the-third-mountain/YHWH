package com.thedynamiclinker.yhwh.health;

final class WalkingCadence {
    static final long IDLE_INTERVAL = 10 * 60_000L;
    private static final long WALK_INTERVAL = 60_000L;
    private static final long WALK_GAP = 30_000L;

    enum Line { GET_UP, LEAVE_HOME, LAND, STARS }

    private int previousCounter = -1;
    private long lastStep = -1;
    private long lastPromise = -1;
    private boolean wasNight;
    private Line previousPromise;

    int counterDelta(int counter) {
        int change = previousCounter < 0 ? 0 : Math.max(0, counter - previousCounter);
        previousCounter = counter;
        return change;
    }

    Line onSteps(long stepTime, long now, int hour) {
        if (stepTime <= lastStep || now - stepTime > WALK_GAP) return null;

        boolean newWalk = lastStep < 0 || stepTime - lastStep > WALK_GAP;
        lastStep = stepTime;
        boolean night = hour >= 20 || hour < 6;
        if (!newWalk && night == wasNight && now - lastPromise < WALK_INTERVAL) return null;

        boolean stars = night && (newWalk || !wasNight || previousPromise != Line.STARS);
        previousPromise = stars ? Line.STARS : Line.LAND;
        lastPromise = now;
        wasNight = night;
        return previousPromise;
    }
}
