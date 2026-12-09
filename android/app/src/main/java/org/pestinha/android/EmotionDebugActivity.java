package org.pestinha.android;

import android.app.Activity;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.graphics.Color;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.File;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class EmotionDebugActivity extends Activity {
    private TextView feelingView, primaryView, quadrantView, reasonsView, vitalsView, cognitionView, signalsView, historyView, tipView;
    private String lastFormatted = "";
    private final Handler ui = new Handler(Looper.getMainLooper());
    private final ExecutorService io = Executors.newSingleThreadExecutor();
    private final Runnable ticker = new Runnable() {
        @Override public void run() {
            refresh();
            ui.postDelayed(this, 1200);
        }
    };

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        String petId = MemoryActivity.petId(this);
        String petName = Characters.name(this, petId);

        ScrollView scroll = new ScrollView(this);
        LinearLayout l = Design.column(this);
        int pad = Design.dp(this, 18);
        l.setPadding(pad, Design.dp(this, 20), pad, Design.dp(this, 32));
        scroll.addView(l);

        Design.label(l, "MODO DEBUG DE SENTIMENTOS • " + petName.toUpperCase());

        LinearLayout hero = Design.card(this, l);
        feelingView = Design.text(this, "Analisando sentimentos...", 20, Design.accent(this));
        feelingView.setTypeface(null, android.graphics.Typeface.BOLD);
        hero.addView(feelingView);
        primaryView = Design.text(this, "", 15, Design.textColor(this));
        primaryView.setPadding(0, Design.dp(this, 6), 0, Design.dp(this, 4));
        hero.addView(primaryView);
        quadrantView = Design.text(this, "", 12, Design.muted(this));
        hero.addView(quadrantView);
        Design.iconButton(hero, "debug", "Copiar Diagnóstico Completo", "primary", this::copyDiagnostics);

        LinearLayout reasonsCard = Design.card(this, l);
        Design.label(reasonsCard, "MOTIVOS QUE CAUSARAM ESTE SENTIMENTO");
        reasonsView = Design.text(this, "Carregando motivos...", 13, Design.textColor(this));
        reasonsCard.addView(reasonsView);

        LinearLayout vitalsCard = Design.card(this, l);
        Design.label(vitalsCard, "NECESSIDADES, PROTESTOS & 10 NEUROMODULADORES (LIF v6)");
        vitalsView = Design.text(this, "", 13, Design.textColor(this));
        vitalsCard.addView(vitalsView);

        LinearLayout cogCard = Design.card(this, l);
        Design.label(cogCard, "COGNIÇÃO v6 — AUTOCONSCIÊNCIA, TEORIA DA MENTE & SONHOS");
        cognitionView = Design.text(this, "", 13, Design.textColor(this));
        cogCard.addView(cognitionView);

        LinearLayout signalsCard = Design.card(this, l);
        Design.label(signalsCard, "SENSORES & MOTORES NEURAIS ATIVOS");
        signalsView = Design.text(this, "", 13, Design.muted(this));
        signalsCard.addView(signalsView);

        LinearLayout histCard = Design.card(this, l);
        Design.label(histCard, "LINHA DO TEMPO — MUDANÇAS DE HUMOR");
        historyView = Design.text(this, "", 12, Design.muted(this));
        histCard.addView(historyView);

        tipView = Design.text(this, "", 13, Design.accent(this));
        tipView.setPadding(Design.dp(this, 4), Design.dp(this, 6), Design.dp(this, 4), Design.dp(this, 8));
        l.addView(tipView);

        setContentView(scroll);
        Design.install(this, scroll);
    }

    @Override protected void onResume() {
        super.onResume();
        ui.removeCallbacks(ticker);
        ui.post(ticker);
    }

    @Override protected void onPause() {
        ui.removeCallbacks(ticker);
        super.onPause();
    }

    @Override protected void onDestroy() {
        ui.removeCallbacks(ticker);
        io.shutdownNow();
        super.onDestroy();
    }

    private int colorForTag(String tag) {
        boolean light = Design.isLight(this);
        if ("positivo".equals(tag)) return light ? Color.rgb(26, 127, 55) : Color.rgb(95, 224, 122);
        if ("negativo".equals(tag)) return light ? Color.rgb(207, 34, 46) : Color.rgb(255, 107, 107);
        if ("alerta".equals(tag)) return light ? Color.rgb(154, 103, 0) : Color.rgb(255, 179, 71);
        return Design.accent(this);
    }

    private void copyDiagnostics() {
        if (lastFormatted == null || lastFormatted.isEmpty()) {
            Toast.makeText(this, "Aguardando leitura do diagnóstico...", Toast.LENGTH_SHORT).show();
            return;
        }
        ClipboardManager cb = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
        if (cb != null) {
            cb.setPrimaryClip(ClipData.newPlainText("Pestinha+ Debug Sentimentos", lastFormatted));
            Toast.makeText(this, "Diagnóstico copiado!", Toast.LENGTH_SHORT).show();
        }
    }

    private void refresh() {
        String petId = MemoryActivity.petId(this);
        String petName = Characters.name(this, petId);
        String ownerName = Characters.ownerName(this);
        File mem = MemoryActivity.directory(this);
        io.execute(() -> {
            try {
                String raw = PythonBridge.module(this)
                        .callAttr("emotion_debug_api", mem.getAbsolutePath(), petId, petName, ownerName)
                        .toString();
                JSONObject r = new JSONObject(raw);
                String emLabel = r.optString("emotion_label", "Observando");
                String emTag = r.optString("emotion_tag", "neutro");
                String dur = r.optString("duration_text", "0s");
                String src = r.optString("source", "");
                String primary = r.optString("primary_reason", "");
                String quad = r.optString("quadrant_explanation", "");
                String tip = r.optString("tip", "");
                String fmt = r.optString("formatted_text", "");

                StringBuilder rb = new StringBuilder();
                JSONArray reasons = r.optJSONArray("reasons");
                if (reasons != null && reasons.length() > 0) {
                    for (int i = 0; i < reasons.length(); i++) {
                        JSONObject item = reasons.optJSONObject(i);
                        if (item == null) continue;
                        rb.append(i + 1).append(". [")
                                .append(item.optString("impact", "neutro").toUpperCase())
                                .append(" • ").append(item.optInt("score", 0)).append("%] ")
                                .append(item.optString("title", "")).append("\n   ")
                                .append(item.optString("detail", "")).append("\n\n");
                    }
                } else {
                    rb.append("Estado equilibrado no momento.");
                }

                JSONObject v = r.optJSONObject("vitals");
                StringBuilder vb = new StringBuilder();
                if (v != null) {
                    vb.append("Energia: ").append(v.optInt("energy", 0))
                            .append("%  •  Carência: ").append(v.optInt("contact", 0))
                            .append("%  •  Estímulo: ").append(v.optInt("stimulation", 0)).append("%\n");
                    vb.append("Fome: ").append(v.optInt("hunger", 0))
                            .append("%  •  Higiene: ").append(v.optInt("hygiene", 100))
                            .append("%  •  Saúde: ").append(v.optInt("health", 100)).append("%\n");
                    vb.append("Protesto Raiva: estágio ").append(v.optInt("anger_stage", 0))
                            .append(" (").append(v.optInt("anger_pct", 0)).append("%)\n");
                    vb.append("Tristeza / Saudade: estágio ").append(v.optInt("sad_stage", 0))
                            .append(" (").append(v.optInt("sad_pct", 0)).append("%)\n\n");
                    vb.append("Dopamina: ").append(v.optDouble("dopamine_hz", 0)).append(" Hz  •  ")
                            .append("Serotonina: ").append(v.optDouble("serotonin_hz", 0)).append(" Hz\n")
                            .append("Noradrenalina: ").append(v.optDouble("noradren_hz", 0)).append(" Hz  •  ")
                            .append("Acetilcolina: ").append(v.optDouble("acetylcholine_hz", 0)).append(" Hz\n")
                            .append("Oxitocina: ").append(v.optDouble("oxytocin_hz", 0)).append(" Hz  •  ")
                            .append("Endorfina: ").append(v.optDouble("endorphin_hz", 0)).append(" Hz\n")
                            .append("Cortisol: ").append(v.optDouble("cortisol_hz", 0)).append(" Hz  •  ")
                            .append("Melatonina: ").append(v.optDouble("melatonin_hz", 0)).append(" Hz\n")
                            .append("GABA: ").append(v.optDouble("gaba_hz", 0)).append(" Hz  •  ")
                            .append("Glutamato: ").append(v.optDouble("glutamate_hz", 0)).append(" Hz");
                }
                JSONObject bs = r.optJSONObject("brain_scale");
                if (bs != null && bs.optInt("synapses", 0) > 0) {
                    vb.append("\n\nRede LIF v6: ").append(bs.optInt("neurons", 0))
                            .append(" neurônios • ").append(bs.optInt("synapses", 0)).append(" sinapses");
                }

                StringBuilder cb = new StringBuilder();
                JSONObject c6 = r.optJSONObject("cognition_v6");
                if (c6 != null) {
                    JSONObject mc = c6.optJSONObject("metacognition");
                    if (mc != null && !mc.optString("inner_thought", "").isEmpty()) {
                        cb.append("Pensamento interno: ").append(mc.optString("inner_thought")).append("\n");
                        cb.append("Clareza ").append(Math.round(mc.optDouble("clarity", 0.7) * 100))
                                .append("% • Confiança ").append(Math.round(mc.optDouble("confidence", 0.7) * 100))
                                .append("% • Carga ").append(Math.round(mc.optDouble("cognitive_load", 0.2) * 100)).append("%\n");
                    }
                    JSONObject om = c6.optJSONObject("owner_model");
                    if (om != null && !om.optString("label", "").isEmpty()) {
                        cb.append("Percepção do humano: ").append(om.optString("label"))
                                .append(" (").append(Math.round(om.optDouble("confidence", 0.55) * 100)).append("%) — ")
                                .append(om.optString("tone", "")).append("\n");
                    }
                    JSONObject ag = c6.optJSONObject("active_goal");
                    if (ag != null && !ag.optString("title", "").isEmpty()) {
                        cb.append("Meta ativa: ").append(ag.optString("title"))
                                .append(" (").append(Math.round(ag.optDouble("progress", 0))).append("/")
                                .append(Math.round(ag.optDouble("target", 1))).append(")\n");
                    }
                    JSONObject ld = c6.optJSONObject("latest_dream");
                    if (ld != null && !ld.optString("story", "").isEmpty()) {
                        cb.append("Último sonho: ").append(ld.optString("title", "Sonho")).append(" — ")
                                .append(ld.optString("story", ""));
                    }
                }
                if (cb.length() == 0) cb.append("Camadas cognitivas v6 em observação.");

                StringBuilder sb = new StringBuilder();
                JSONArray motors = r.optJSONArray("motor_contributions");
                sb.append("Motores puxando o humor:\n");
                if (motors != null && motors.length() > 0) {
                    for (int i = 0; i < Math.min(4, motors.length()); i++) {
                        JSONObject m = motors.optJSONObject(i);
                        if (m == null) continue;
                        sb.append("• ").append(m.optString("label"))
                                .append(" (").append(m.optDouble("hz", 0)).append(" Hz) → Valência ")
                                .append(String.format(java.util.Locale.ROOT, "%+.2f", m.optDouble("valence_pull", 0)))
                                .append(", Agitação ")
                                .append(String.format(java.util.Locale.ROOT, "%+.2f", m.optDouble("arousal_pull", 0)))
                                .append("\n");
                    }
                } else {
                    sb.append("• Motores em repouso equilibrado.\n");
                }
                sb.append("\nSensores ativos:\n");
                JSONArray sensors = r.optJSONArray("top_sensors");
                if (sensors != null && sensors.length() > 0) {
                    for (int i = 0; i < Math.min(5, sensors.length()); i++) {
                        JSONObject s = sensors.optJSONObject(i);
                        if (s == null) continue;
                        sb.append("• ").append(s.optString("label"))
                                .append(" (").append(s.optInt("pct", 0)).append("%)\n");
                    }
                } else {
                    sb.append("• Nenhum sensor em destaque.\n");
                }

                StringBuilder hb = new StringBuilder();
                JSONArray hist = r.optJSONArray("history");
                if (hist != null && hist.length() > 0) {
                    for (int i = 0; i < Math.min(12, hist.length()); i++) {
                        JSONObject h = hist.optJSONObject(i);
                        if (h == null) continue;
                        hb.append("[").append(h.optString("time")).append("] ")
                                .append(h.optString("from_label")).append(" → ")
                                .append(h.optString("to_label")).append(" (")
                                .append(h.optString("source")).append("): ")
                                .append(h.optString("reason")).append("\n");
                    }
                } else {
                    hb.append("Ainda sem mudanças de humor registradas nesta sessão.");
                }

                ui.post(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    lastFormatted = fmt;
                    feelingView.setText("Sentindo: " + emLabel);
                    feelingView.setTextColor(colorForTag(emTag));
                    primaryView.setText(primary);
                    quadrantView.setText("Há " + dur + " • " + src + "\n" + quad);
                    reasonsView.setText(rb.toString().trim());
                    vitalsView.setText(vb.toString().trim());
                    cognitionView.setText(cb.toString().trim());
                    signalsView.setText(sb.toString().trim());
                    historyView.setText(hb.toString().trim());
                    tipView.setText(tip);
                });
            } catch (Exception ignored) {
            }
        });
    }
}
