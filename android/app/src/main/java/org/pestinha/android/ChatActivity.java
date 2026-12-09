package org.pestinha.android;

import android.app.Activity;
import android.content.*;
import android.os.*;
import android.text.InputType;
import android.widget.*;
import org.json.*;
import java.io.File;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class ChatActivity extends Activity {
    private final Handler ui = new Handler(Looper.getMainLooper());
    private final ExecutorService io = Executors.newSingleThreadExecutor();
    private Spinner modeSpinner;
    private EditText geminiKeyInput, geminiModelInput, ollamaUrlInput, ollamaModelInput, messageInput;
    private TextView localStatusView;
    private LinearLayout chatLog;
    private Button sendBtn;

    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        ScrollView scroll = new ScrollView(this);
        LinearLayout root = Design.column(this);
        root.setPadding(Design.dp(this, 20), Design.dp(this, 24), Design.dp(this, 20), Design.dp(this, 36));
        scroll.addView(root);

        String petId = MemoryActivity.petId(this);
        String petName = Characters.name(this, petId);
        Design.label(root, "CHAT INTELIGENTE (OPT-IN)");
        root.addView(Design.text(this, "Conversar com " + petName, 24, Design.TEXT));
        root.addView(Design.text(this, "Desligado por padrão (100% offline). Ative Gemini API ou Ollama local se desejar IA livre.", 13, Design.MUTED));

        SharedPreferences prefs = getSharedPreferences("ai_chat", 0);
        LinearLayout cfgBox = Design.fold(this, root, "ai_cfg", "settings", "Configurar Provedor de IA", "Offline, Gemini API (chave protegida) ou Ollama local", false);
        modeSpinner = new Spinner(this);
        String[] modes = {"Offline (sem internet)", "Gemini API (chave própria)", "Ollama / Local OpenAI"};
        modeSpinner.setAdapter(new ArrayAdapter<>(this, android.R.layout.simple_spinner_dropdown_item, modes));
        String curMode = prefs.getString("mode", "off");
        modeSpinner.setSelection("gemini".equals(curMode) ? 1 : "ollama".equals(curMode) ? 2 : 0);
        cfgBox.addView(modeSpinner);

        geminiKeyInput = new EditText(this);
        geminiKeyInput.setHint("Gemini API Key (protegida no Android Keystore)");
        geminiKeyInput.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        geminiKeyInput.setText(SecureKeyStore.loadGeminiKey(this));
        cfgBox.addView(geminiKeyInput);

        geminiModelInput = new EditText(this);
        geminiModelInput.setHint("Modelo Gemini (gemini-2.5-flash)");
        geminiModelInput.setText(prefs.getString("gemini_model", "gemini-2.5-flash"));
        cfgBox.addView(geminiModelInput);

        ollamaUrlInput = new EditText(this);
        ollamaUrlInput.setHint("URL Ollama/Local (ex.: http://192.168.1.10:11434)");
        ollamaUrlInput.setText(prefs.getString("ollama_url", "http://127.0.0.1:11434"));
        cfgBox.addView(ollamaUrlInput);

        ollamaModelInput = new EditText(this);
        ollamaModelInput.setHint("Modelo local leve (qwen2.5:1.5b, qwen2.5:0.5b, llama3.2:1b)");
        ollamaModelInput.setText(prefs.getString("ollama_model", "qwen2.5:1.5b"));
        cfgBox.addView(ollamaModelInput);

        Spinner presetSpinner = new Spinner(this);
        String[] presets = {
                "Selecionar modelo local leve...",
                "qwen2.5:0.5b (Ultra leve ~400 MB)",
                "qwen2.5:1.5b (Equilibrado PT-BR ~1.1 GB)",
                "llama3.2:1b (Ágil ~800 MB)",
                "gemma2:2b (Criativo ~1.6 GB)",
                "moondream (Visão leve ~1.7 GB)"
        };
        String[] presetIds = {"", "qwen2.5:0.5b", "qwen2.5:1.5b", "llama3.2:1b", "gemma2:2b", "moondream"};
        presetSpinner.setAdapter(new ArrayAdapter<>(this, android.R.layout.simple_spinner_dropdown_item, presets));
        presetSpinner.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener() {
            @Override public void onItemSelected(AdapterView<?> parent, android.view.View view, int pos, long id) {
                if (pos > 0 && pos < presetIds.length) {
                    ollamaModelInput.setText(presetIds[pos]);
                    modeSpinner.setSelection(2);
                }
            }
            @Override public void onNothingSelected(AdapterView<?> parent) {}
        });
        cfgBox.addView(presetSpinner);

        localStatusView = Design.text(this, "Modelos locais são 100% opcionais (LAN/Termux Ollama).", 12, Design.MUTED);
        cfgBox.addView(localStatusView);

        Design.iconButton(cfgBox, "sync", "Detectar modelos locais na rede", "secondary", () -> {
            String url = ollamaUrlInput.getText().toString().trim();
            localStatusView.setText("Buscando modelos em " + url + "...");
            io.execute(() -> {
                try {
                    JSONObject res = new JSONObject(PythonBridge.module(this).callAttr("discover_local_models_api", url).toString());
                    ui.post(() -> {
                        if (isFinishing() || isDestroyed()) return;
                        if (res.optBoolean("ok")) {
                            JSONArray arr = res.optJSONArray("models");
                            JSONArray embeds = res.optJSONArray("embed_models");
                            int count = arr != null ? arr.length() : 0;
                            int embCount = embeds != null ? embeds.length() : 0;
                            if (count > 0) {
                                ollamaModelInput.setText(arr.optString(0));
                                if (modeSpinner.getSelectedItemPosition() == 0) modeSpinner.setSelection(2);
                                StringBuilder names = new StringBuilder();
                                for (int i = 0; i < Math.min(count, 4); i++) {
                                    if (i > 0) names.append(", ");
                                    names.append(arr.optString(i));
                                }
                                String extra = embCount > 0 ? " (" + embCount + " de embedding ignorado)" : "";
                                localStatusView.setText("Conectado (" + res.optDouble("latency_ms", 0) + " ms) • " + count + " modelo(s): " + names + extra);
                            } else if (embCount > 0) {
                                localStatusView.setText("Conectado (" + res.optDouble("latency_ms", 0) + " ms), mas só há modelo(s) de embedding. Baixe um modelo de chat.");
                            } else {
                                localStatusView.setText("Conectado (" + res.optDouble("latency_ms", 0) + " ms), mas nenhum modelo está instalado ainda.");
                            }
                        } else {
                            localStatusView.setText(res.optString("error", "Servidor local indisponível."));
                        }
                    });
                } catch (Exception e) {
                    ui.post(() -> {
                        if (!isFinishing() && !isDestroyed()) localStatusView.setText("Erro: " + e.getMessage());
                    });
                }
            });
        });

        Design.iconButton(cfgBox, "shield", "Salvar configuração de IA", "secondary", () -> {
            String[] keys = {"off", "gemini", "ollama"};
            prefs.edit()
                    .putString("mode", keys[Math.max(0, Math.min(2, modeSpinner.getSelectedItemPosition()))])
                    .putString("gemini_model", geminiModelInput.getText().toString().trim())
                    .putString("ollama_url", ollamaUrlInput.getText().toString().trim())
                    .putString("ollama_model", ollamaModelInput.getText().toString().trim())
                    .apply();
            SecureKeyStore.saveGeminiKey(this, geminiKeyInput.getText().toString().trim());
            Toast.makeText(this, "Configuração salva com chave protegida no Keystore.", Toast.LENGTH_SHORT).show();
        });

        LinearLayout chatCard = Design.card(this, root);
        Design.label(chatCard, "CONVERSA");
        chatLog = Design.column(this);
        chatCard.addView(chatLog);
        chatLog.addView(Design.text(this, petName + ": Oi! Pode mandar uma mensagem para a gente conversar.", 14, Design.MUTED));

        messageInput = new EditText(this);
        messageInput.setHint("Escreva para " + petName + "...");
        chatCard.addView(messageInput);
        sendBtn = Design.iconButton(chatCard, "chat", "Enviar mensagem", "primary", this::sendMessage);

        setContentView(scroll);
        Design.install(this, scroll);
    }

    private void sendMessage() {
        String text = messageInput.getText().toString().trim();
        if (text.isEmpty()) return;
        messageInput.setText("");
        chatLog.addView(Design.text(this, "Você: " + text, 14, Design.TEXT));
        sendBtn.setEnabled(false);

        String petId = MemoryActivity.petId(this);
        String petName = Characters.name(this, petId);
        SharedPreferences prefs = getSharedPreferences("ai_chat", 0);
        File memDir = MemoryActivity.directory(this);

        io.execute(() -> {
            try {
                JSONObject cfg = new JSONObject();
                cfg.put("mode", prefs.getString("mode", "off"));
                cfg.put("gemini_api_key", SecureKeyStore.loadGeminiKey(this));
                cfg.put("gemini_model", prefs.getString("gemini_model", "gemini-2.5-flash"));
                cfg.put("ollama_url", prefs.getString("ollama_url", "http://127.0.0.1:11434"));
                cfg.put("ollama_model", prefs.getString("ollama_model", "qwen2.5:1.5b"));

                JSONObject st = new JSONObject();
                st.put("emotion", PetService.emotion);
                st.put("energy", PetService.energy);
                try {
                    if (!PetService.liveSnapshot.isEmpty()) {
                        JSONObject live = new JSONObject(PetService.liveSnapshot);
                        if (live.has("care")) st.put("hunger", live.getJSONObject("care").optDouble("hunger", 0.2));
                        if (live.has("progression")) st.put("level", live.getJSONObject("progression").optInt("level", 1));
                        st.put("context", live.optString("context", "livre"));
                    }
                } catch (Exception ignored) {}

                String desc = "";
                String phrasesJson = "[]";
                try {
                    JSONObject def = Characters.definition(this, petId);
                    desc = def.optString("descricao", "");
                    if (def.has("frases")) phrasesJson = def.getJSONArray("frases").toString();
                } catch (Exception ignored) {}

                String raw = PythonBridge.module(this).callAttr(
                        "chat_reply", cfg.toString(), petId, petName, text, st.toString(), desc, phrasesJson, memDir.getAbsolutePath()
                ).toString();
                JSONObject res = new JSONObject(raw);
                String trigAct = res.optString("triggered_action", "");
                if (!trigAct.isEmpty() && PetService.running) {
                    if ("dance".equals(trigAct) || "ninja".equals(trigAct) || "drama".equals(trigAct)
                            || "fireworks".equals(trigAct) || "joke".equals(trigAct)
                            || "note".equals(trigAct) || "spin".equals(trigAct) || "caress".equals(trigAct)) {
                        startService(new Intent(this, PetService.class).setAction(trigAct));
                    }
                }
                PythonBridge.module(this).callAttr("progression_event", memDir.getAbsolutePath(), "chat", "Chat");

                ui.post(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    sendBtn.setEnabled(true);
                    SoundEngine.play(this, "caress");
                    String tag = " [" + res.optString("provider", "offline") + "]";
                    chatLog.addView(Design.text(this, petName + tag + ": " + res.optString("reply", ""), 14, Design.ACCENT));
                    String fb = res.optString("fallback_reason", "");
                    if (!fb.isEmpty()) chatLog.addView(Design.text(this, "↳ " + fb, 12, Design.MUTED));
                });
            } catch (Exception e) {
                ui.post(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    sendBtn.setEnabled(true);
                    chatLog.addView(Design.text(this, "Erro no chat: " + e.getMessage(), 13, Design.MUTED));
                });
            }
        });
    }

    @Override protected void onDestroy() {
        ui.removeCallbacksAndMessages(null);
        io.shutdownNow();
        super.onDestroy();
    }
}
