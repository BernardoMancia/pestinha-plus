package org.pestinha.android;

import android.app.Activity;
import android.os.*;
import android.widget.*;
import org.json.*;
import java.io.File;

public class ProgressionActivity extends Activity {
    private final Handler ui = new Handler(Looper.getMainLooper());
    private TextView header, summary;
    private ProgressBar xpBar;
    private LinearLayout achList, journalList;

    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        ScrollView scroll = new ScrollView(this);
        LinearLayout root = Design.column(this);
        root.setPadding(Design.dp(this, 20), Design.dp(this, 24), Design.dp(this, 20), Design.dp(this, 36));
        scroll.addView(root);

        Design.label(root, "EVOLUÇÃO & CONQUISTAS");
        header = Design.text(this, "Carregando...", 24, Design.TEXT);
        root.addView(header);
        summary = Design.text(this, "", 14, Design.MUTED);
        summary.setPadding(0, Design.dp(this, 6), 0, Design.dp(this, 10));
        root.addView(summary);
        xpBar = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        xpBar.setMax(100);
        xpBar.setProgressTintList(android.content.res.ColorStateList.valueOf(Design.accent(this)));
        root.addView(xpBar, new LinearLayout.LayoutParams(-1, Design.dp(this, 8)));

        LinearLayout achCard = Design.card(this, root);
        Design.label(achCard, "22 CONQUISTAS & 10 ACESSÓRIOS DESBLOQUEÁVEIS");
        achList = Design.column(this);
        achCard.addView(achList);

        LinearLayout jCard = Design.card(this, root);
        Design.label(jCard, "DIÁRIO DE EVOLUÇÃO");
        journalList = Design.column(this);
        jCard.addView(journalList);

        setContentView(scroll);
        Design.install(this, scroll);
        loadData();
    }

    private void loadData() {
        String petName = Characters.name(this, MemoryActivity.petId(this));
        File memDir = MemoryActivity.directory(this);
        new Thread(() -> {
            try {
                String raw = PythonBridge.module(this).callAttr("progression_status", memDir.getAbsolutePath()).toString();
                JSONObject data = new JSONObject(raw);
                JSONObject st = data.getJSONObject("state");
                JSONArray catalog = data.getJSONArray("catalog");
                ui.post(() -> render(petName, st, catalog));
            } catch (Exception e) {
                ui.post(() -> header.setText("Erro ao carregar evolução: " + e.getMessage()));
            }
        }).start();
    }

    private void render(String petName, JSONObject st, JSONArray catalog) {
        int lvl = st.optInt("level", 1);
        int xp = st.optInt("xp", 0);
        int into = st.optInt("level_xp", 0);
        int span = st.optInt("level_span", 100);
        int pct = Math.round((float) (st.optDouble("level_fraction", 0) * 100));
        JSONArray unlockedAcc = st.optJSONArray("unlocked_accessories");
        int accCount = unlockedAcc == null ? 0 : unlockedAcc.length();

        header.setText(petName + " • Nível " + lvl);
        summary.setText(xp + " XP total (" + into + "/" + span + " XP p/ Nível " + (lvl + 1) + ") • " + accCount + "/10 acessórios exclusivos liberados");
        xpBar.setProgress(pct);

        achList.removeAllViews();
        for (int i = 0; i < catalog.length(); i++) {
            JSONObject a = catalog.optJSONObject(i);
            if (a == null) continue;
            boolean done = a.optBoolean("done", false);
            TextView tv = Design.text(this, (done ? "★ " : "☆ ") + a.optString("titulo") + " (+" + a.optInt("xp") + " XP)\n" + a.optString("descricao"), 14, done ? Design.ACCENT : Design.MUTED);
            tv.setPadding(0, Design.dp(this, 6), 0, Design.dp(this, 8));
            achList.addView(tv);
        }

        journalList.removeAllViews();
        JSONArray journal = st.optJSONArray("journal");
        if (journal == null || journal.length() == 0) {
            journalList.addView(Design.text(this, "Interaja, cuide e jogue com seu pet para registrar seus primeiros marcos!", 14, Design.MUTED));
        } else {
            for (int i = journal.length() - 1; i >= Math.max(0, journal.length() - 25); i--) {
                JSONObject entry = journal.optJSONObject(i);
                if (entry == null) continue;
                TextView tv = Design.text(this, "• " + entry.optString("title") + " — " + entry.optString("detail"), 13, Design.TEXT);
                tv.setPadding(0, Design.dp(this, 4), 0, Design.dp(this, 4));
                journalList.addView(tv);
            }
        }
    }
}
