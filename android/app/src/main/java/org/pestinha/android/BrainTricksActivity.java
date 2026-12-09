package org.pestinha.android;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.widget.ArrayAdapter;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.Spinner;
import android.widget.TextView;
import android.widget.Toast;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.File;
import java.util.Iterator;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class BrainTricksActivity extends Activity {
    private TextView statsView, cognitionView, traitsView, tricksView, factsView;
    private EditText trigInput, respInput, factKeyInput, factValInput;
    private Spinner actionSpinner;
    private final Handler ui = new Handler(Looper.getMainLooper());
    private final ExecutorService io = Executors.newSingleThreadExecutor();
    private static final String[] ACTIONS = {"dance", "ninja", "drama", "fireworks", "joke", "note", "spin", "caress"};

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        String petId = MemoryActivity.petId(this);
        String petName = Characters.name(this, petId);

        ScrollView scroll = new ScrollView(this);
        LinearLayout l = Design.column(this);
        int pad = Design.dp(this, 20);
        l.setPadding(pad, Design.dp(this, 24), pad, Design.dp(this, 36));
        scroll.addView(l);

        Design.label(l, "SUPER CÉREBRO LIF v7 & COGNIÇÃO v7 • " + petName.toUpperCase());

        LinearLayout statsCard = Design.card(this, l);
        Design.label(statsCard, "REDE NEURAL LIF v7 (TETO 8 GB RAM • 14 NEUROMODULADORES • 18 EMOÇÕES)");
        statsCard.addView(Design.text(this, DeviceRamGuard.describe(this), 12, Design.ACCENT));
        statsView = Design.text(this, "Carregando cérebro...", 14, Design.TEXT);
        statsCard.addView(statsView);
        Design.iconButton(statsCard, "debug", "Modo Debug: Sentimentos & Motivos", "primary", () -> startActivity(new Intent(this, EmotionDebugActivity.class)));
        Design.iconButton(statsCard, "sparkles", "Surpreenda-me (Expressão Livre)", "secondary", this::triggerFreeExpression);
        Design.iconButton(statsCard, "terminal", "Forjar Módulo de Aprendizado (Forge)", "secondary", this::forgeModuleNow);
        Design.iconButton(statsCard, "brain", "Evoluir & Salvar Memórias Agora", "secondary", this::evolveNow);
        Design.iconButton(statsCard, "sleep", "Sonhar & Consolidar Agora", "secondary", this::consolidateNow);

        LinearLayout c6Card = Design.card(this, l);
        Design.label(c6Card, "10 CAMADAS COGNITIVAS v7 (RAG, IDENTIDADE, SONHOS & METAS)");
        cognitionView = Design.text(this, "Observando camadas cognitivas...", 13, Design.TEXT);
        c6Card.addView(cognitionView);

        LinearLayout trCard = Design.card(this, l);
        Design.label(trCard, "10 TRAÇOS EVOLUTIVOS");
        traitsView = Design.text(this, "", 14, Design.TEXT);
        trCard.addView(traitsView);

        LinearLayout tkCard = Design.card(this, l);
        Design.label(tkCard, "ENSINAR TRUQUE / COMANDO");
        trigInput = new EditText(this);
        trigInput.setHint("Gatilho (ex: pirueta, cafe)");
        tkCard.addView(trigInput);
        actionSpinner = new Spinner(this);
        actionSpinner.setAdapter(new ArrayAdapter<>(this, android.R.layout.simple_spinner_dropdown_item, ACTIONS));
        tkCard.addView(actionSpinner);
        respInput = new EditText(this);
        respInput.setHint("Fala do pet ao executar...");
        tkCard.addView(respInput);
        Design.iconButton(tkCard, "fireworks", "Ensinar Truque", "primary", this::teachTrick);
        tricksView = Design.text(this, "", 13, Design.MUTED);
        tkCard.addView(tricksView);

        LinearLayout fCard = Design.card(this, l);
        Design.label(fCard, "MEMÓRIA DE FATOS DO DONO");
        factKeyInput = new EditText(this);
        factKeyInput.setHint("Chave (ex: apelido, hobby)");
        fCard.addView(factKeyInput);
        factValInput = new EditText(this);
        factValInput.setHint("Valor (ex: Bernardo, música)");
        fCard.addView(factValInput);
        Design.iconButton(fCard, "memory", "Memorizar Fato", "secondary", this::saveFact);
        factsView = Design.text(this, "", 13, Design.MUTED);
        fCard.addView(factsView);

        setContentView(scroll);
        Design.install(this, scroll);
        refresh();
    }

    private void refresh() {
        String petId = MemoryActivity.petId(this);
        File mem = MemoryActivity.directory(this);
        io.execute(() -> {
            try {
                JSONObject cs = new JSONObject(PythonBridge.module(this).callAttr("cognitive_summary_api", mem.getAbsolutePath(), petId).toString());
                JSONObject bs = cs.optJSONObject("brain_stats");
                StringBuilder s = new StringBuilder();
                s.append("QI: ").append(cs.optInt("iq", 90)).append("/360 (").append(cs.optString("stage")).append(")\n");
                s.append("DNA: ").append(cs.optString("dna", "-")).append(" • Ciclos: ").append(cs.optInt("evolution_cycles", 0)).append("\n");
                s.append("Traço dominante: ").append(cs.optString("dominant_trait")).append(" • Humor favorito: ").append(cs.optString("preferred_style")).append("\n");
                if (bs != null) {
                    s.append("Neurônios: ").append(bs.optInt("neurons", 4266))
                            .append(" • Núcleos: ").append(bs.optInt("pools", 130))
                            .append(" • Sinapses: ").append(bs.optInt("synapses", 1075663))
                            .append(" • CSR: ").append(bs.optDouble("csr_ram_mb", 12.2)).append(" MB\n");
                    s.append("Vias plásticas STDP 10-fatores: ").append(bs.optInt("plastic_pathways", 1200)).append("\n");
                    s.append("DA: ").append(bs.optDouble("dopamine_hz", 0)).append(" • 5HT: ")
                            .append(bs.optDouble("serotonin_hz", 0)).append(" • NE: ")
                            .append(bs.optDouble("noradren_hz", 0)).append(" • ACh: ")
                            .append(bs.optDouble("acetylcholine_hz", 0)).append(" • OXY: ")
                            .append(bs.optDouble("oxytocin_hz", 0)).append(" Hz\n");
                    s.append("END: ").append(bs.optDouble("endorphin_hz", 0)).append(" • CORT: ")
                            .append(bs.optDouble("cortisol_hz", 0)).append(" • MEL: ")
                            .append(bs.optDouble("melatonin_hz", 0)).append(" • GABA: ")
                            .append(bs.optDouble("gaba_hz", 0)).append(" • GLU: ")
                            .append(bs.optDouble("glutamate_hz", 0)).append(" Hz\n");
                }
                s.append("Rotina: ").append(cs.optString("routine_summary")).append(" • Sono: ").append(cs.optInt("sleep_consolidations"))
                        .append(" • Sonhos: ").append(cs.optInt("dreams_count", 0));

                StringBuilder c6 = new StringBuilder();
                JSONObject mc = cs.optJSONObject("metacognition");
                if (mc != null) {
                    c6.append("💭 ").append(mc.optString("inner_thought", "")).append("\n");
                    c6.append("Clareza ").append(Math.round(mc.optDouble("clarity", 0.7) * 100))
                            .append("% • Confiança ").append(Math.round(mc.optDouble("confidence", 0.7) * 100))
                            .append("% • Carga ").append(Math.round(mc.optDouble("cognitive_load", 0.2) * 100)).append("%\n\n");
                }
                JSONObject om = cs.optJSONObject("owner_model");
                if (om != null) {
                    c6.append("🧭 Teoria da Mente (você): ").append(om.optString("label", "Relaxado"))
                            .append(" (").append(Math.round(om.optDouble("confidence", 0.55) * 100)).append("%)\n");
                }
                JSONObject ag = cs.optJSONObject("active_goal");
                if (ag != null) {
                    c6.append("🎯 Meta ativa: ").append(ag.optString("title", ""))
                            .append(" (").append(Math.round(ag.optDouble("progress", 0))).append("/")
                            .append(Math.round(ag.optDouble("target", 1))).append(") • Concluídas: ")
                            .append(cs.optInt("goals_completed", 0)).append("\n");
                }
                JSONArray doms = cs.optJSONArray("top_domains");
                if (doms != null && doms.length() > 0) {
                    c6.append("🌐 Domínios: ");
                    for (int i = 0; i < Math.min(3, doms.length()); i++) {
                        JSONObject dObj = doms.optJSONObject(i);
                        if (dObj != null) {
                            if (i > 0) c6.append(", ");
                            c6.append(dObj.optString("label", ""));
                        }
                    }
                    c6.append("\n");
                }
                JSONObject ld = cs.optJSONObject("latest_dream");
                if (ld != null && !ld.optString("story", "").isEmpty()) {
                    c6.append("\n🌙 Último sonho — ").append(ld.optString("title", "Sonho")).append(": ")
                            .append(ld.optString("story", ""));
                }

                StringBuilder trb = new StringBuilder();
                JSONObject tr = cs.optJSONObject("traits");
                if (tr != null) {
                    Iterator<String> it = tr.keys();
                    while (it.hasNext()) {
                        String k = it.next();
                        trb.append("• ").append(k.substring(0, 1).toUpperCase()).append(k.substring(1))
                                .append(": ").append(Math.round(tr.optDouble(k, 50))).append("/100\n");
                    }
                }

                StringBuilder tkb = new StringBuilder();
                JSONObject tks = cs.optJSONObject("tricks");
                if (tks != null) {
                    Iterator<String> it = tks.keys();
                    while (it.hasNext()) {
                        String k = it.next();
                        JSONObject info = tks.optJSONObject(k);
                        if (info != null) {
                            tkb.append("• '").append(k).append("' → [").append(info.optString("action"))
                                    .append("] ").append(info.optString("response")).append("\n");
                        }
                    }
                }

                StringBuilder fb = new StringBuilder();
                JSONObject facts = cs.optJSONObject("owner_facts");
                if (facts != null) {
                    Iterator<String> it = facts.keys();
                    while (it.hasNext()) {
                        String k = it.next();
                        fb.append("• ").append(k).append(": ").append(facts.optString(k)).append("\n");
                    }
                }

                ui.post(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    statsView.setText(s.toString());
                    cognitionView.setText(c6.length() > 0 ? c6.toString().trim() : "Camadas cognitivas v6 ativas.");
                    traitsView.setText(trb.toString().trim());
                    tricksView.setText(tkb.length() > 0 ? tkb.toString().trim() : "Nenhum truque ainda.");
                    factsView.setText(fb.length() > 0 ? fb.toString().trim() : "Nenhum fato memorizado ainda.");
                });
            } catch (Exception e) {
                ui.post(() -> { if (!isFinishing() && !isDestroyed()) statsView.setText("Erro ao ler cérebro: " + e.getMessage()); });
            }
        });
    }

    private void evolveNow() {
        String petId = MemoryActivity.petId(this);
        File mem = MemoryActivity.directory(this);
        io.execute(() -> {
            try {
                int seed = Characters.definition(this, petId).optInt("seed", 7);
                JSONObject res = new JSONObject(PythonBridge.module(this).callAttr("evolve_periodic_api", mem.getAbsolutePath(), petId, seed).toString());
                ui.post(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    SoundEngine.play(this, "achievement");
                    Toast.makeText(this, "Evolução #" + res.optInt("evolution_cycles") + " • QI " + res.optInt("iq") + " (" + res.optString("dna") + ")", Toast.LENGTH_SHORT).show();
                    refresh();
                });
            } catch (Exception e) {
                ui.post(() -> { if (!isFinishing() && !isDestroyed()) Toast.makeText(this, "Erro: " + e.getMessage(), Toast.LENGTH_SHORT).show(); });
            }
        });
    }

    private void consolidateNow() {
        String petId = MemoryActivity.petId(this);
        File mem = MemoryActivity.directory(this);
        io.execute(() -> {
            try {
                int seed = Characters.definition(this, petId).optInt("seed", 7);
                JSONObject res = new JSONObject(PythonBridge.module(this).callAttr("consolidate_sleep_api", mem.getAbsolutePath(), petId, seed).toString());
                ui.post(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    SoundEngine.play(this, "achievement");
                    JSONObject dream = res.optJSONObject("dream");
                    String dMsg = (dream != null && !dream.optString("title", "").isEmpty())
                            ? " • 🌙 Sonhou: " + dream.optString("title")
                            : "";
                    Toast.makeText(this, "Sinapses consolidadas! QI " + res.optInt("iq") + dMsg, Toast.LENGTH_LONG).show();
                    refresh();
                });
            } catch (Exception ignored) {}
        });
    }

    private void teachTrick() {
        String trig = trigInput.getText().toString().trim();
        String act = ACTIONS[Math.max(0, actionSpinner.getSelectedItemPosition())];
        String resp = respInput.getText().toString().trim();
        if (trig.length() < 2) {
            Toast.makeText(this, "Digite um gatilho com pelo menos 2 letras.", Toast.LENGTH_SHORT).show();
            return;
        }
        String petId = MemoryActivity.petId(this);
        File mem = MemoryActivity.directory(this);
        io.execute(() -> {
            try {
                JSONObject res = new JSONObject(PythonBridge.module(this).callAttr("teach_trick_api", mem.getAbsolutePath(), petId, trig, act, resp).toString());
                ui.post(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    if (res.optBoolean("ok")) {
                        trigInput.setText("");
                        respInput.setText("");
                        SoundEngine.play(this, "achievement");
                        Toast.makeText(this, "Truque aprendido!", Toast.LENGTH_SHORT).show();
                        refresh();
                    }
                });
            } catch (Exception ignored) {}
        });
    }

    private void saveFact() {
        String k = factKeyInput.getText().toString().trim();
        String v = factValInput.getText().toString().trim();
        if (k.isEmpty() || v.isEmpty()) return;
        String petId = MemoryActivity.petId(this);
        File mem = MemoryActivity.directory(this);
        io.execute(() -> {
            try {
                PythonBridge.module(this).callAttr("remember_fact_api", mem.getAbsolutePath(), petId, k, v);
                ui.post(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    factKeyInput.setText("");
                    factValInput.setText("");
                    SoundEngine.play(this, "caress");
                    refresh();
                });
            } catch (Exception ignored) {}
        });
    }

    private void triggerFreeExpression() {
        io.execute(() -> {
            try {
                File dir = MemoryActivity.directory(this);
                String raw = PythonBridge.module(this).callAttr("free_expression_api", dir.getAbsolutePath(), "trigger", "{}").toString();
                JSONObject res = new JSONObject(raw);
                JSONObject intent = res.optJSONObject("intent");
                String txt = intent != null ? intent.optString("text", "Expressão livre enviada!") : "Expressão livre enviada!";
                ui.post(() -> { if (!isDestroyed()) Toast.makeText(this, txt, Toast.LENGTH_LONG).show(); });
            } catch (Throwable err) {
                ui.post(() -> { if (!isDestroyed()) Toast.makeText(this, "Erro: " + err.getMessage(), Toast.LENGTH_SHORT).show(); });
            }
        });
    }

    private void forgeModuleNow() {
        io.execute(() -> {
            try {
                File dir = MemoryActivity.directory(this);
                String raw = PythonBridge.module(this).callAttr("self_modules_api", dir.getAbsolutePath(), "forge", "{}").toString();
                JSONObject res = new JSONObject(raw);
                String msg = res.optString("message", "Módulo forjado!");
                ui.post(() -> {
                    if (!isDestroyed()) {
                        Toast.makeText(this, msg, Toast.LENGTH_LONG).show();
                        refresh();
                    }
                });
            } catch (Throwable err) {
                ui.post(() -> { if (!isDestroyed()) Toast.makeText(this, "Erro Forge: " + err.getMessage(), Toast.LENGTH_SHORT).show(); });
            }
        });
    }

    @Override protected void onDestroy() {
        ui.removeCallbacksAndMessages(null);
        io.shutdownNow();
        super.onDestroy();
    }
}
