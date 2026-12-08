package org.pestinha.android;

import android.app.Activity;
import android.app.ActivityManager;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.SharedPreferences;
import android.os.BatteryManager;
import android.os.Bundle;
import android.os.Environment;
import android.os.Handler;
import android.os.Looper;
import android.os.StatFs;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.json.JSONArray;
import org.json.JSONObject;

public class PetComputerActivity extends Activity {
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private final Handler ui = new Handler(Looper.getMainLooper());
    private TextView outHealth, outWeather, outMarkets, outStudio, outTerminal;
    private EditText inputCity, inputCommand;
    private String lastWeatherSummary = "";

    private String memDir() { return MemoryActivity.directory(this).getAbsolutePath(); }
    private String petId() { return MemoryActivity.petId(this); }
    private String petName() { return Characters.name(this, petId()); }

    private JSONObject readPhoneSensors() {
        JSONObject p = new JSONObject();
        try {
            Intent bat = registerReceiver(null, new IntentFilter(Intent.ACTION_BATTERY_CHANGED));
            if (bat != null) {
                int level = bat.getIntExtra(BatteryManager.EXTRA_LEVEL, -1);
                int scale = bat.getIntExtra(BatteryManager.EXTRA_SCALE, 100);
                int status = bat.getIntExtra(BatteryManager.EXTRA_STATUS, -1);
                int temp = bat.getIntExtra(BatteryManager.EXTRA_TEMPERATURE, 0);
                if (level >= 0 && scale > 0) p.put("battery_pct", (level * 100.0) / scale);
                p.put("plugged", status == BatteryManager.BATTERY_STATUS_CHARGING || status == BatteryManager.BATTERY_STATUS_FULL);
                if (temp > 0) p.put("temp_c", temp / 10.0);
            }
            ActivityManager am = getSystemService(ActivityManager.class);
            if (am != null) {
                ActivityManager.MemoryInfo mi = new ActivityManager.MemoryInfo();
                am.getMemoryInfo(mi);
                if (mi.totalMem > 0) {
                    p.put("ram_pct", ((mi.totalMem - mi.availMem) * 100.0) / mi.totalMem);
                }
            }
            StatFs sf = new StatFs(Environment.getDataDirectory().getAbsolutePath());
            long total = sf.getTotalBytes();
            long free = sf.getAvailableBytes();
            if (total > 0) p.put("disk_pct", ((total - free) * 100.0) / total);
        } catch (Exception ignored) {}
        return p;
    }

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        ScrollView scroll = new ScrollView(this);
        LinearLayout layout = Design.column(this);
        int pad = Design.dp(this, 20);
        layout.setPadding(pad, Design.dp(this, 24), pad, Design.dp(this, 36));
        scroll.addView(layout);

        Design.label(layout, "NOTEBOOK PETOS • COMPUTADOR DO PET");
        TextView title = Design.text(this, "PetOS de " + petName(), 28, Design.TEXT);
        title.setPadding(0, Design.dp(this, 4), 0, Design.dp(this, 10));
        layout.addView(title);

        LinearLayout newsCard = Design.card(this, layout);
        Design.label(newsCard, "1. JORNAL & RADAR 100% PT-BR");
        newsCard.addView(Design.text(this, "16 fontes brasileiras verificadas (g1, Agência Brasil, BBC Brasil, Tecnoblog, Canaltech, InfoMoney, Livecoins, IGN Brasil, ge).", 13, Design.MUTED));
        Design.iconButton(newsCard, "news", "Abrir Radar de Notícias PT-BR", "primary", () -> startActivity(new Intent(this, NewsActivity.class)));

        LinearLayout healthCard = Design.card(this, layout);
        Design.label(healthCard, "2. SAÚDE DO CELULAR");
        outHealth = Design.text(this, "Toque abaixo para ler bateria, temperatura, RAM e armazenamento.", 14, Design.TEXT);
        healthCard.addView(outHealth);
        Design.iconButton(healthCard, "health", "Verificar Saúde do Aparelho", "secondary", this::runHealthCheck);

        LinearLayout weatherCard = Design.card(this, layout);
        Design.label(weatherCard, "3. CLIMA & EFEITOS VISUAIS NO PET");
        inputCity = new EditText(this);
        inputCity.setHint("Cidade (ex: São Paulo, Curitiba, Salvador)");
        inputCity.setText(getSharedPreferences("pet", 0).getString("weather_city", "São Paulo"));
        weatherCard.addView(inputCity);
        outWeather = Design.text(this, getSharedPreferences("pet", 0).getString("weather_summary", "Consulte o clima em tempo real (Open-Meteo PT-BR)."), 14, Design.TEXT);
        weatherCard.addView(outWeather);
        Design.iconButton(weatherCard, "weather", "Consultar Clima & Aplicar Efeito no Pet", "secondary", () -> runWeather(inputCity.getText().toString().trim(), true));

        LinearLayout marketCard = Design.card(this, layout);
        Design.label(marketCard, "4. COTAÇÕES EM REAIS (BRL)");
        outMarkets = Design.text(this, "Dólar, Euro e Bitcoin em tempo real.", 14, Design.TEXT);
        marketCard.addView(outMarkets);
        Design.iconButton(marketCard, "markets", "Atualizar Cotações BRL", "secondary", this::runMarkets);

        LinearLayout focusCard = Design.card(this, layout);
        Design.label(focusCard, "5. FOCO, TAREFAS & HIDRATAÇÃO");
        Design.iconButton(focusCard, "work", "Abrir / Fechar Notebook no Pet", "secondary", () -> sendToService("work"));
        Design.iconButton(focusCard, "note", "Abrir Tarefas & Prazos", "secondary", () -> startActivity(new Intent(this, TaskActivity.class)));
        Design.iconButton(focusCard, "assistant", "Abrir Foco & Água", "secondary", () -> startActivity(new Intent(this, AssistantActivity.class)));

        LinearLayout studioCard = Design.card(this, layout);
        Design.label(studioCard, "6. ESTÚDIO CRIATIVO & RELATÓRIO DIÁRIO");
        outStudio = Design.text(this, "Componha melodias chiptune e gere sua Cápsula Diária de Memórias.", 14, Design.TEXT);
        studioCard.addView(outStudio);
        Design.iconButton(studioCard, "musicbox", "Compor & Tocar Melodia Chiptune", "secondary", this::runMelody);
        Design.iconButton(studioCard, "report", "Gerar Relatório Diário / Cápsula", "primary", this::runDailyReport);

        LinearLayout termCard = Design.card(this, layout);
        Design.label(termCard, "MINI-TERMINAL PETOS (/COMANDOS)");
        outTerminal = Design.text(this, "Digite /ajuda, /saude, /clima Curitiba, /dolar, /tocar, /relatorio, /mochila, /pegar bolinha, /guardar bolinha, /moedas", 13, Design.MUTED);
        termCard.addView(outTerminal);
        inputCommand = new EditText(this);
        inputCommand.setHint("/ajuda");
        termCard.addView(inputCommand);
        Button btnRun = Design.iconButton(termCard, "terminal", "Executar Comando", "primary", this::runTerminal);
        btnRun.setTag("petos_run_cmd");

        setContentView(scroll);
        Design.install(this, scroll);
        runHealthCheck();
    }

    private void sendToService(String action) {
        if (!PetService.running) {
            Toast.makeText(this, "Mostre o pet na tela primeiro para ver a animação.", Toast.LENGTH_SHORT).show();
            return;
        }
        startService(new Intent(this, PetService.class).setAction(action));
    }

    private void runHealthCheck() {
        JSONObject sensors = readPhoneSensors();
        worker.execute(() -> {
            try {
                String raw = PythonBridge.module(this)
                        .callAttr("pet_computer_api", memDir(), "health", sensors.toString()).toString();
                PythonBridge.module(this).callAttr("progression_event", memDir(), "petos_app", "Saúde");
                JSONObject res = new JSONObject(raw);
                StringBuilder sb = new StringBuilder();
                sb.append("Status: ").append(res.optString("status", "saudavel").toUpperCase()).append("\n");
                sb.append(res.optString("summary", ""));
                JSONArray alerts = res.optJSONArray("alerts");
                if (alerts != null && alerts.length() > 0) {
                    sb.append("\nAlertas:");
                    for (int i = 0; i < alerts.length(); i++) sb.append("\n• ").append(alerts.optString(i));
                }
                ui.post(() -> { if (!isDestroyed()) outHealth.setText(sb.toString()); });
            } catch (Exception err) {
                ui.post(() -> { if (!isDestroyed()) outHealth.setText("Erro: " + err.getMessage()); });
            }
        });
    }

    private void runWeather(String city, boolean search) {
        String target = city.isEmpty() ? "São Paulo" : city;
        outWeather.setText("Consultando clima para " + target + "...");
        worker.execute(() -> {
            try {
                JSONObject payload = new JSONObject().put("city", target).put("search", search);
                String raw = PythonBridge.module(this)
                        .callAttr("pet_computer_api", memDir(), "weather", payload.toString()).toString();
                JSONObject res = new JSONObject(raw);
                if (res.optBoolean("ok")) {
                    PythonBridge.module(this).callAttr("progression_event", memDir(), "petos_app", "Clima");
                }
                if (!res.optBoolean("ok")) {
                    ui.post(() -> { if (!isDestroyed()) outWeather.setText(res.optString("error", "Clima indisponível.")); });
                    return;
                }
                String summary = res.optString("summary", "");
                String mood = res.optString("mood", "clear");
                String resolved = res.optString("city", target);
                lastWeatherSummary = summary;
                SharedPreferences prefs = getSharedPreferences("pet", 0);
                prefs.edit().putString("weather_city", resolved).putString("weather_mood", mood).putString("weather_summary", summary).apply();
                ui.post(() -> {
                    if (!isDestroyed()) {
                        outWeather.setText(summary + "\nEfeito visual no pet: " + mood);
                        SoundEngine.play(this, "weather");
                        if (PetService.running) {
                            startService(new Intent(this, PetService.class).setAction("weather_fx").putExtra("mood", mood).putExtra("summary", summary));
                        }
                    }
                });
            } catch (Exception err) {
                ui.post(() -> { if (!isDestroyed()) outWeather.setText("Erro no clima: " + err.getMessage()); });
            }
        });
    }

    private void runMarkets() {
        outMarkets.setText("Consultando Dólar, Euro e Bitcoin...");
        worker.execute(() -> {
            try {
                String raw = PythonBridge.module(this)
                        .callAttr("pet_computer_api", memDir(), "markets", "{}").toString();
                JSONObject res = new JSONObject(raw);
                if (res.optBoolean("ok")) {
                    PythonBridge.module(this).callAttr("progression_event", memDir(), "petos_app", "Cotações");
                }
                String txt = res.optBoolean("ok")
                        ? res.optString("summary", "") + "\nFonte: " + res.optString("source", "")
                        : res.optString("error", "Indisponível.");
                ui.post(() -> {
                    if (!isDestroyed()) {
                        outMarkets.setText(txt);
                        if (res.optBoolean("ok")) SoundEngine.play(this, "coin");
                    }
                });
            } catch (Exception err) {
                ui.post(() -> { if (!isDestroyed()) outMarkets.setText("Erro: " + err.getMessage()); });
            }
        });
    }

    private void runMelody() {
        worker.execute(() -> {
            try {
                String raw = PythonBridge.module(this)
                        .callAttr("pet_computer_api", memDir(), "melody", new JSONObject().put("mood", "feliz").toString()).toString();
                PythonBridge.module(this).callAttr("progression_event", memDir(), "petos_app", "Estúdio");
                JSONObject res = new JSONObject(raw);
                JSONArray notesJson = res.optJSONArray("notes");
                double[][] notes = notesJson != null ? new double[notesJson.length()][3] : new double[0][3];
                if (notesJson != null) {
                    for (int i = 0; i < notesJson.length(); i++) {
                        JSONArray row = notesJson.getJSONArray(i);
                        notes[i][0] = row.getDouble(0);
                        notes[i][1] = row.getDouble(1);
                        String w = row.optString(2, "sine");
                        notes[i][2] = "square".equals(w) ? 1.0 : "triangle".equals(w) ? 2.0 : 0.0;
                    }
                }
                String title = res.optString("title", "Melodia Chiptune");
                ui.post(() -> {
                    if (!isDestroyed()) {
                        outStudio.setText("♪ Tocando composição original: " + title);
                        SoundEngine.playNotes(this, notes);
                    }
                });
            } catch (Exception err) {
                ui.post(() -> { if (!isDestroyed()) outStudio.setText("Erro: " + err.getMessage()); });
            }
        });
    }

    private void runDailyReport() {
        worker.execute(() -> {
            try {
                int waterToday = Hydration.cups(this);
                JSONArray taskArr = Tasks.list(this);
                int tasksTotal = taskArr.length();
                int tasksDone = 0;
                for (int i = 0; i < tasksTotal; i++) {
                    JSONObject row = taskArr.optJSONObject(i);
                    if (row != null && "done".equals(row.optString("status"))) tasksDone++;
                }
                int newsCount = 0;
                try {
                    newsCount = new JSONArray(getSharedPreferences(LocalAssistant.PREFS, 0).getString("news", "[]")).length();
                } catch (Exception ignored) {}
                JSONObject payload = new JSONObject()
                        .put("pet_id", petId())
                        .put("pet_name", petName())
                        .put("emotion", PetService.emotion)
                        .put("water_today", waterToday)
                        .put("tasks_done", tasksDone)
                        .put("tasks_total", tasksTotal)
                        .put("news_read", newsCount)
                        .put("weather_summary", lastWeatherSummary.isEmpty() ? getSharedPreferences("pet", 0).getString("weather_summary", "") : lastWeatherSummary);
                String raw = PythonBridge.module(this)
                        .callAttr("pet_computer_api", memDir(), "report", payload.toString()).toString();
                JSONObject res = new JSONObject(raw);
                JSONObject rep = res.optJSONObject("report");
                String txt = rep != null ? rep.optString("text", "") : "Relatório gerado.";
                ui.post(() -> {
                    if (!isDestroyed()) {
                        outStudio.setText(txt + "\n\n(+10 Pesticoins · Saldo: " + res.optInt("coins", 0) + ")");
                        SoundEngine.play(this, "achievement");
                    }
                });
            } catch (Exception err) {
                ui.post(() -> { if (!isDestroyed()) outStudio.setText("Erro: " + err.getMessage()); });
            }
        });
    }

    private void runTerminal() {
        String cmd = inputCommand.getText().toString().trim();
        if (cmd.isEmpty()) cmd = "/ajuda";
        inputCommand.setText("");
        final String line = cmd;
        worker.execute(() -> {
            try {
                JSONObject payload = new JSONObject()
                        .put("line", line)
                        .put("pet_id", petId())
                        .put("pet_name", petName());
                String raw = PythonBridge.module(this)
                        .callAttr("pet_computer_api", memDir(), "command", payload.toString()).toString();
                JSONObject res = new JSONObject(raw);
                String out = res.optString("output", "");
                JSONArray side = res.optJSONArray("side_actions");
                ui.post(() -> {
                    if (isDestroyed()) return;
                    outTerminal.setText("> " + line + "\n" + out);
                    if (side != null) {
                        for (int i = 0; i < side.length(); i++) {
                            JSONObject act = side.optJSONObject(i);
                            if (act == null) continue;
                            String op = act.optString("op");
                            if ("news".equals(op)) startActivity(new Intent(this, NewsActivity.class));
                            else if ("weather".equals(op)) runWeather(act.optString("city", inputCity.getText().toString().trim()), !act.optString("city", "").isEmpty());
                            else if ("markets".equals(op)) runMarkets();
                            else if ("health".equals(op)) runHealthCheck();
                            else if ("melody".equals(op)) runMelody();
                            else if ("focus".equals(op)) {
                                int mins = 25;
                                try { mins = Math.max(1, Math.min(180, Integer.parseInt(act.optString("arg", "25").trim()))); } catch (Exception ignored) {}
                                try { LocalAssistant.schedule(this, "Foco concluído! Hora de uma pausa.", System.currentTimeMillis() + mins * 60000L, "focus"); } catch (Exception ignored) {}
                                if (PetService.running) {
                                    startService(new Intent(this, PetService.class).setAction("focus_start"));
                                    startService(new Intent(this, PetService.class).setAction("work"));
                                }
                            }
                            else if ("take".equals(op) && PetService.running) {
                                startService(new Intent(this, PetService.class).setAction("backpack_take").putExtra("item", act.optString("item")));
                            } else if ("stow".equals(op) && PetService.running) {
                                startService(new Intent(this, PetService.class).setAction("backpack_stow").putExtra("item", act.optString("item")));
                            }
                        }
                    }
                });
            } catch (Exception err) {
                ui.post(() -> { if (!isDestroyed()) outTerminal.setText("Erro: " + err.getMessage()); });
            }
        });
    }

    @Override protected void onDestroy() {
        worker.shutdownNow();
        ui.removeCallbacksAndMessages(null);
        super.onDestroy();
    }
}
