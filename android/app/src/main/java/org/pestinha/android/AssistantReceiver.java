package org.pestinha.android;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.*;
import android.provider.Settings;

public class AssistantReceiver extends BroadcastReceiver {
    private static boolean isBootAction(String action) {
        return Intent.ACTION_BOOT_COMPLETED.equals(action)
                || Intent.ACTION_LOCKED_BOOT_COMPLETED.equals(action)
                || Intent.ACTION_MY_PACKAGE_REPLACED.equals(action)
                || "android.intent.action.QUICKBOOT_POWERON".equals(action);
    }

    private static void postBootWakeNotification(Context c) {
        try {
            NotificationManager nm = c.getSystemService(NotificationManager.class);
            if (nm == null) return;
            nm.createNotificationChannel(new NotificationChannel("boot_wake", "Inicialização do pet", NotificationManager.IMPORTANCE_DEFAULT));
            PendingIntent open = PendingIntent.getActivity(c, 91, new Intent(c, MainActivity.class).putExtra("auto_launch", true), PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
            PendingIntent lockView = PendingIntent.getActivity(c, 92, new Intent(c, LockScreenActivity.class), PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
            String name = Characters.name(c, MemoryActivity.petId(c));
            Notification n = new Notification.Builder(c, "boot_wake")
                    .setSmallIcon(org.pestinha.android.R.drawable.ic_notification)
                    .setContentTitle(name + " acordou com o celular!")
                    .setContentText("Toque para trazer " + name + " para a tela.")
                    .setVisibility(Notification.VISIBILITY_PUBLIC)
                    .setAutoCancel(true)
                    .setContentIntent(open)
                    .addAction(new Notification.Action.Builder(null, "Tela Viva", lockView).build())
                    .build();
            nm.notify(91, n);
        } catch (Throwable ignored) {}
    }

    @Override public void onReceive(Context c, Intent i) {
        try {
            String action = i == null ? "" : i.getAction();
            if (Tasks.ACTION.equals(action)) Tasks.fire(c, i.getStringExtra("task"), i.getStringExtra("token"));
            else if (Tasks.CONTROL.equals(action)) Tasks.control(c, i.getStringExtra("task"), i.getStringExtra("token"), i.getStringExtra("control"));
            else if ("org.pestinha.android.REMINDER".equals(action)) LocalAssistant.fire(c, i.getIntExtra("id", -1), i.getStringExtra("token"));
            else {
                LocalAssistant.rearm(c);
                Tasks.rearm(c);
                if (isBootAction(action)) {
                    boolean autostart = c.getSharedPreferences("pet", 0).getBoolean("autostart", false);
                    if (autostart && Settings.canDrawOverlays(c)) {
                        try {
                            c.startForegroundService(new Intent(c, PetService.class));
                        } catch (Throwable restricted) {
                            postBootWakeNotification(c);
                        }
                    } else if (autostart) {
                        postBootWakeNotification(c);
                    }
                }
            }
        } catch (Exception error) {
            Tasks.prefs(c).edit().putString("error", "Não foi possível processar o aviso: " + error.getClass().getSimpleName()).apply();
        }
    }
}
