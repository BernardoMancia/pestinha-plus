package org.pestinha.android;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.provider.Settings;

public class WidgetActionReceiver extends BroadcastReceiver {
    static final String ACTION_WIDGET = "org.pestinha.plus.INTERNAL_WIDGET_ACTION";

    @Override public void onReceive(Context context, Intent intent) {
        if (intent == null || !ACTION_WIDGET.equals(intent.getAction())) return;
        String cmd = intent.getStringExtra("cmd");
        if ("toggle".equals(cmd)) {
            if (PetService.running) {
                context.stopService(new Intent(context, PetService.class));
            } else if (Settings.canDrawOverlays(context)) {
                try {
                    context.startForegroundService(new Intent(context, PetService.class));
                } catch (RuntimeException e) {
                    openMain(context);
                }
            } else {
                openMain(context);
            }
        } else if (("caress".equals(cmd) || "care:feed".equals(cmd)) && PetService.running) {
            try {
                context.startService(new Intent(context, PetService.class).setAction(cmd));
            } catch (RuntimeException e) {
                openMain(context);
            }
        } else {
            openMain(context);
        }
        PetWidgetProvider.refreshAll(context);
    }

    private static void openMain(Context context) {
        try {
            context.startActivity(new Intent(context, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        } catch (RuntimeException ignored) {}
    }
}
