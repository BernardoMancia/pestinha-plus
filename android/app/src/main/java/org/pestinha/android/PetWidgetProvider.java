package org.pestinha.android;

import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.widget.RemoteViews;
import org.json.JSONObject;
import java.io.File;

public class PetWidgetProvider extends AppWidgetProvider {

    static void refreshAll(Context context) {
        try {
            AppWidgetManager mgr = AppWidgetManager.getInstance(context);
            int[] ids = mgr.getAppWidgetIds(new ComponentName(context, PetWidgetProvider.class));
            if (ids != null && ids.length > 0) {
                for (int id : ids) updateOne(context, mgr, id);
            }
        } catch (Throwable ignored) {}
    }

    private static PendingIntent actionIntent(Context c, String cmd, int reqCode) {
        Intent i = new Intent(c, WidgetActionReceiver.class)
                .setAction(WidgetActionReceiver.ACTION_WIDGET)
                .putExtra("cmd", cmd);
        return PendingIntent.getBroadcast(c, reqCode, i, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
    }

    static void updateOne(Context c, AppWidgetManager mgr, int widgetId) {
        RemoteViews rv = new RemoteViews(c.getPackageName(), R.layout.widget_pet);
        String petId = MemoryActivity.petId(c);
        String name = Characters.name(c, petId);
        int level = 1;
        try {
            File pf = new File(MemoryActivity.directory(c), "progression.json");
            if (pf.isFile()) level = Math.max(1, new JSONObject(MemoryActivity.read(pf)).optInt("level", 1));
        } catch (Exception ignored) {}

        boolean running = PetService.running;
        String emo = running ? PetService.emotion : "descansando";
        int energyPct = Math.round((float) (PetService.energy * 100));
        rv.setTextViewText(R.id.widget_title, "Pestinha+ • " + name);
        rv.setTextViewText(R.id.widget_level, "Nv. " + level);
        rv.setTextViewText(R.id.widget_status, (running ? "Ativo • " : "Guardado • ") + emo + " • Energia " + energyPct + "%");
        rv.setTextViewText(R.id.widget_btn_toggle, running ? "Recolher" : "Mostrar");

        PendingIntent openApp = PendingIntent.getActivity(c, 100, new Intent(c, MainActivity.class), PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        rv.setOnClickPendingIntent(R.id.widget_title, openApp);
        rv.setOnClickPendingIntent(R.id.widget_btn_toggle, actionIntent(c, "toggle", 101));
        rv.setOnClickPendingIntent(R.id.widget_btn_caress, actionIntent(c, "caress", 102));
        rv.setOnClickPendingIntent(R.id.widget_btn_feed, actionIntent(c, "care:feed", 103));
        mgr.updateAppWidget(widgetId, rv);
    }

    @Override public void onUpdate(Context context, AppWidgetManager appWidgetManager, int[] appWidgetIds) {
        for (int id : appWidgetIds) updateOne(context, appWidgetManager, id);
    }
}
