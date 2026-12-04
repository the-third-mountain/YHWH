package com.thedynamiclinker.yhwh.health;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

public final class TrackingReceiver extends BroadcastReceiver {
    static final String REMIND = "com.thedynamiclinker.yhwh.health.REMIND";
    static final String STOP = "com.thedynamiclinker.yhwh.health.STOP";

    @Override public void onReceive(Context context, Intent intent) {
        String action = intent.getAction();
        if (REMIND.equals(action)) {
            TrackingService.remind(context);
        } else if (STOP.equals(action)) {
            TrackingService.stop(context);
        } else if (Intent.ACTION_BOOT_COMPLETED.equals(action) && new WalkStore(context).enabled()
                && TrackingService.motionAllowed(context)) {
            TrackingService.start(context, false);
        }
    }
}
