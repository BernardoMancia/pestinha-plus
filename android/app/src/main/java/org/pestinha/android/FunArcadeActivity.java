package org.pestinha.android;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.File;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class FunArcadeActivity extends Activity {
    private TextView comedyOut, jokenpoOut, quizOut, missionsOut;
    private Button[] quizBtns = new Button[4];
    private Button reflexBtn;
    private String lastStyle = "sarcasmo";
    private long reflexReadyAt = 0;
    private boolean reflexArmed = false;
    private final Handler ui = new Handler(Looper.getMainLooper());
    private final ExecutorService io = Executors.newSingleThreadExecutor();

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        String petId = MemoryActivity.petId(this);
        String petName = Characters.name(this, petId);

        ScrollView scroll = new ScrollView(this);
        LinearLayout l = Design.column(this);
        int p = Design.dp(this, 20);
        l.setPadding(p, Design.dp(this, 24), p, Design.dp(this, 36));
        scroll.addView(l);

        Design.label(l, "DIVERSÃO, COMÉDIA & MINI-GAMES • " + petName.toUpperCase());

        LinearLayout comCard = Design.card(this, l);
        Design.label(comCard, "COMÉDIA & ROLETA DA ZUEIRA");
        comedyOut = Design.text(this, "Peça uma piada, horóscopo, conselho absurdo ou gire a Roleta!", 15, Design.TEXT);
        comCard.addView(comedyOut);
        Design.iconButton(comCard, "fireworks", "Girar Roleta da Zueira", "primary", this::spinWheel);
        Design.iconButton(comCard, "fun", "Piada do Pet (adaptativa)", "secondary", this::tellJoke);
        LinearLayout voteRow = new LinearLayout(this);
        voteRow.setOrientation(LinearLayout.HORIZONTAL);
        Button likeBtn = Design.button(voteRow, "👍 Ri muito!", "secondary", () -> voteJoke(true));
        Button disBtn = Design.button(voteRow, "👎 Sem graça", "secondary", () -> voteJoke(false));
        LinearLayout.LayoutParams lp1 = new LinearLayout.LayoutParams(0, -2, 1);
        lp1.rightMargin = Design.dp(this, 6);
        likeBtn.setLayoutParams(lp1);
        disBtn.setLayoutParams(new LinearLayout.LayoutParams(0, -2, 1));
        comCard.addView(voteRow);
        Design.iconButton(comCard, "sparkles", "Horóscopo Furado do Dia", "secondary", this::showHoroscope);
        Design.iconButton(comCard, "assistant", "Conselho Absurdo", "secondary", this::showAdvice);

        LinearLayout animCard = Design.card(this, l);
        Design.label(animCard, "SHOWS AO VIVO NO PET");
        Design.iconButton(animCard, "dance", "Show de Dança & Karaokê", "primary", () -> sendPet("dance"));
        Design.iconButton(animCard, "ninja", "Modo Ninja / Espiar Borda", "secondary", () -> sendPet("ninja"));
        Design.iconButton(animCard, "drama", "Fingir de Morto (Drama)", "secondary", () -> sendPet("drama"));
        Design.iconButton(animCard, "bughunt", "Jogar Caça-Bugs Transparente na Tela", "primary", () -> sendPet("bughunt"));

        LinearLayout jkCard = Design.card(this, l);
        Design.label(jkCard, "JOKENPÔ TRAPACEIRO");
        jokenpoOut = Design.text(this, "Escolha Pedra, Papel ou Tesoura. Se o pet roubar, aperte 'Peguei no flagra!'", 14, Design.TEXT);
        jkCard.addView(jokenpoOut);
        LinearLayout jkRow = new LinearLayout(this);
        jkRow.setOrientation(LinearLayout.HORIZONTAL);
        for (String mv : new String[]{"pedra", "papel", "tesoura"}) {
            Button b = Design.button(jkRow, mv.substring(0, 1).toUpperCase() + mv.substring(1), "secondary", () -> playJokenpo(mv));
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, -2, 1);
            lp.rightMargin = Design.dp(this, 4);
            b.setLayoutParams(lp);
        }
        jkCard.addView(jkRow);
        Design.iconButton(jkCard, "trophy", "Peguei no flagra! (+35 XP)", "primary", this::catchCheat);

        LinearLayout qzCard = Design.card(this, l);
        Design.label(qzCard, "QUIZ & DESAFIO DE REFLEXO");
        quizOut = Design.text(this, "Teste suas sinapses com perguntas ou meça seu reflexo em milissegundos!", 14, Design.TEXT);
        qzCard.addView(quizOut);
        Design.iconButton(qzCard, "brain", "Nova Pergunta do Quiz", "primary", this::nextQuiz);
        for (int i = 0; i < 4; i++) {
            final int idx = i;
            quizBtns[i] = Design.button(qzCard, "Opção " + (i + 1), "secondary", () -> answerQuiz(idx));
            quizBtns[i].setEnabled(false);
        }
        reflexBtn = Design.iconButton(qzCard, "speed", "Iniciar Desafio de Reflexo", "secondary", this::handleReflex);

        LinearLayout misCard = Design.card(this, l);
        Design.label(misCard, "MISSÕES DIÁRIAS");
        missionsOut = Design.text(this, "Carregando missões...", 14, Design.TEXT);
        misCard.addView(missionsOut);

        setContentView(scroll);
        Design.install(this, scroll);
        loadMissions();
    }

    private void sendPet(String action) {
        if (!PetService.running) {
            Toast.makeText(this, "Toque em Mostrar pet na tela inicial primeiro.", Toast.LENGTH_SHORT).show();
            return;
        }
        startService(new Intent(this, PetService.class).setAction(action));
    }

    private void tellJoke() {
        String id = MemoryActivity.petId(this);
        File mem = MemoryActivity.directory(this);
        io.execute(() -> {
            try {
                JSONObject res = new JSONObject(PythonBridge.module(this).callAttr("comedy_joke_api", mem.getAbsolutePath(), id, "").toString());
                lastStyle = res.optString("estilo", "sarcasmo");
                ui.post(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    comedyOut.setText("[" + lastStyle + "] " + res.optString("texto"));
                    SoundEngine.play(this, "caress");
                    loadMissions();
                });
            } catch (Exception e) { ui.post(() -> { if (!isFinishing() && !isDestroyed()) comedyOut.setText("Erro: " + e.getMessage()); }); }
        });
    }

    private void voteJoke(boolean liked) {
        String id = MemoryActivity.petId(this);
        File mem = MemoryActivity.directory(this);
        io.execute(() -> {
            try {
                JSONObject res = new JSONObject(PythonBridge.module(this).callAttr("comedy_feedback_api", mem.getAbsolutePath(), id, lastStyle, liked).toString());
                ui.post(() -> { if (!isFinishing() && !isDestroyed()) comedyOut.setText("Aprendido! Estilo preferido: " + res.optString("preferred_style") + " • QI " + res.optInt("iq")); });
            } catch (Exception ignored) {}
        });
    }

    private void showHoroscope() {
        String id = MemoryActivity.petId(this);
        File mem = MemoryActivity.directory(this);
        io.execute(() -> {
            try {
                JSONObject res = new JSONObject(PythonBridge.module(this).callAttr("comedy_horoscope_api", mem.getAbsolutePath(), id).toString());
                ui.post(() -> { if (!isFinishing() && !isDestroyed()) comedyOut.setText(res.optString("texto")); });
            } catch (Exception ignored) {}
        });
    }

    private void showAdvice() {
        String id = MemoryActivity.petId(this);
        File mem = MemoryActivity.directory(this);
        io.execute(() -> {
            try {
                JSONObject res = new JSONObject(PythonBridge.module(this).callAttr("comedy_advice_api", mem.getAbsolutePath(), id).toString());
                ui.post(() -> { if (!isFinishing() && !isDestroyed()) comedyOut.setText(res.optString("texto")); });
            } catch (Exception ignored) {}
        });
    }

    private void spinWheel() {
        String id = MemoryActivity.petId(this);
        File mem = MemoryActivity.directory(this);
        io.execute(() -> {
            try {
                JSONObject res = new JSONObject(PythonBridge.module(this).callAttr("comedy_wheel_api", mem.getAbsolutePath(), id).toString());
                String act = res.optString("action", "");
                ui.post(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    comedyOut.setText("ROLETA: " + res.optString("title") + "\n" + res.optString("message"));
                    SoundEngine.play(this, "roulette");
                    if (PetService.running && ("dance".equals(act) || "ninja".equals(act) || "drama".equals(act) || "bughunt".equals(act))) {
                        startService(new Intent(this, PetService.class).setAction(act));
                    }
                    loadMissions();
                });
            } catch (Exception ignored) {}
        });
    }

    private void playJokenpo(String mv) {
        String id = MemoryActivity.petId(this);
        File mem = MemoryActivity.directory(this);
        io.execute(() -> {
            try {
                JSONObject res = new JSONObject(PythonBridge.module(this).callAttr("jokenpo_play_api", mem.getAbsolutePath(), id, mv).toString());
                JSONObject sc = res.optJSONObject("score");
                ui.post(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    String scoreTxt = sc == null ? "" : ("\nPlacar: " + sc.optInt("wins") + "V / " + sc.optInt("losses") + "D / " + sc.optInt("draws") + "E");
                    jokenpoOut.setText("Você: " + res.optString("player") + " × Pet: " + res.optString("pet") + "\n" + res.optString("message") + scoreTxt);
                    SoundEngine.play(this, res.optBoolean("cheated") ? "cheat" : "vitoria".equals(res.optString("outcome")) ? "win" : "poke");
                    loadMissions();
                });
            } catch (Exception ignored) {}
        });
    }

    private void catchCheat() {
        String id = MemoryActivity.petId(this);
        File mem = MemoryActivity.directory(this);
        io.execute(() -> {
            try {
                JSONObject res = new JSONObject(PythonBridge.module(this).callAttr("jokenpo_catch_api", mem.getAbsolutePath(), id).toString());
                ui.post(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    jokenpoOut.setText(res.optString("message"));
                    if (res.optBoolean("ok")) SoundEngine.play(this, "achievement");
                });
            } catch (Exception ignored) {}
        });
    }

    private void nextQuiz() {
        String id = MemoryActivity.petId(this);
        io.execute(() -> {
            try {
                JSONObject q = new JSONObject(PythonBridge.module(this).callAttr("quiz_next_api", id).toString());
                JSONArray opts = q.optJSONArray("options");
                ui.post(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    quizOut.setText("[" + q.optString("tag", "quiz").toUpperCase() + "] " + q.optString("question"));
                    if (opts != null) {
                        for (int i = 0; i < 4 && i < opts.length(); i++) {
                            quizBtns[i].setText(opts.optString(i));
                            quizBtns[i].setEnabled(true);
                        }
                    }
                });
            } catch (Exception ignored) {}
        });
    }

    private void answerQuiz(int idx) {
        String id = MemoryActivity.petId(this);
        File mem = MemoryActivity.directory(this);
        for (Button b : quizBtns) b.setEnabled(false);
        io.execute(() -> {
            try {
                JSONObject res = new JSONObject(PythonBridge.module(this).callAttr("quiz_answer_api", mem.getAbsolutePath(), id, idx).toString());
                ui.post(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    quizOut.setText(res.optString("message"));
                    if (res.optBoolean("correct")) SoundEngine.play(this, "quiz_ok");
                    loadMissions();
                });
            } catch (Exception ignored) {}
        });
    }

    private void handleReflex() {
        if (!reflexArmed) {
            reflexArmed = true;
            long delay = 1200 + (long) (Math.random() * 2000);
            reflexReadyAt = SystemClock.uptimeMillis() + delay;
            reflexBtn.setText("AGUARDE...");
            quizOut.setText("Espere aparecer TOQUE AGORA!");
            ui.postDelayed(() -> {
                if (reflexArmed && !isFinishing() && !isDestroyed()) reflexBtn.setText("TOQUE AGORA! (VERDE)");
            }, delay);
        } else {
            long now = SystemClock.uptimeMillis();
            reflexArmed = false;
            reflexBtn.setText("Iniciar Desafio de Reflexo");
            if (now < reflexReadyAt) {
                quizOut.setText("Queimou a largada! Espere o sinal verde.");
                return;
            }
            long ms = Math.max(1, now - reflexReadyAt);
            String id = MemoryActivity.petId(this);
            File mem = MemoryActivity.directory(this);
            io.execute(() -> {
                try {
                    JSONObject res = new JSONObject(PythonBridge.module(this).callAttr("reflex_record_api", mem.getAbsolutePath(), id, ms).toString());
                    ui.post(() -> {
                        if (isFinishing() || isDestroyed()) return;
                        quizOut.setText(res.optString("message"));
                        SoundEngine.play(this, "quiz_ok");
                        loadMissions();
                    });
                } catch (Exception ignored) {}
            });
        }
    }

    private void loadMissions() {
        File mem = MemoryActivity.directory(this);
        io.execute(() -> {
            try {
                JSONObject root = new JSONObject(PythonBridge.module(this).callAttr("progression_status", mem.getAbsolutePath()).toString());
                JSONArray arr = root.getJSONObject("state").optJSONArray("daily_missions");
                StringBuilder sb = new StringBuilder();
                if (arr != null) {
                    for (int i = 0; i < arr.length(); i++) {
                        JSONObject m = arr.getJSONObject(i);
                        String st = m.optBoolean("done") ? "✓" : (m.optInt("progress") + "/" + m.optInt("target"));
                        sb.append("[").append(st).append("] ").append(m.optString("titulo")).append(" (+").append(m.optInt("xp")).append(" XP)\n")
                                .append("   ").append(m.optString("descricao")).append("\n\n");
                    }
                }
                ui.post(() -> { if (!isFinishing() && !isDestroyed()) missionsOut.setText(sb.length() > 0 ? sb.toString().trim() : "Nenhuma missão."); });
            } catch (Exception ignored) {}
        });
    }

    @Override protected void onDestroy() {
        ui.removeCallbacksAndMessages(null);
        io.shutdownNow();
        super.onDestroy();
    }
}
