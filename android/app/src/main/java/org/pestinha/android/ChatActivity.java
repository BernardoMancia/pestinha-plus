package org.pestinha.android;

import android.app.Activity;
import android.content.*;
import android.os.*;
import android.text.InputType;
import android.widget.*;
import org.json.*;
import java.io.File;

public class ChatActivity extends Activity {
    private final Handler ui = new Handler(Looper.getMainLooper());
    private Spinner modeSpinner;
    private EditText geminiKeyInput, geminiModelInput, ollamaUrlInput, ollamaModelInput, messageInput;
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
        LinearLayout cfgBox = Design.fold(this, root, "ai_cfg", "Configurar Provedor de IA", "Offline, Gemini API (chave própria) ou Ollama local", false);
        modeSpinner = new Spinner(this);
        String[] modes = {"Offline (sem internet)", "Gemini API (chave própria)", "Ollama / Local OpenAI"};
        modeSpinner.setAdapter(new ArrayAdapter<>(this, android.R.layout.simple_spinner_dropdown_item, modes));
        String curMode = prefs.getString("mode", "off");
        modeSpinner.setSelection("gemini".equals(curMode) ? 1 : "ollama".equals(curMode) ? 2 : 0);
        cfgBox.addView(modeSpinner);

        geminiKeyInput = new EditText(this);
        geminiKeyInput.setHint("Gemini API Key (salva só no aparelho)");
        geminiKeyInput.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        geminiKeyInput.setText(prefs.getString("gemini_api_key", ""));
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
        ollamaModelInput.setHint("Modelo local (llama3.2)");
        ollamaModelInput.setText(prefs.getString("ollama_model", "llama3.2"));
        cfgBox.addView(ollamaModelInput);

        Design.button(cfgBox, "Salvar configuração de IA", "secondary", () -> {
            String[] keys = {"off", "gemini", "ollama"};
            prefs.edit()
                    .putString("mode", keys[Math.max(0, Math.min(2, modeSpinner.getSelectedItemPosition()))])
                    .putString("gemini_api_key", geminiKeyInput.getText().toString().trim())
                    .putString("gemini_model", geminiModelInput.getText().toString().trim())
                    .putString("ollama_url", ollamaUrlInput.getText().toString().trim())
                    .putString("ollama_model", ollamaModelInput.getText().toString().trim())
                    .apply();
            Toast.makeText(this, "Configuração salva localmente.", Toast.LENGTH_SHORT).show();
        });

        LinearLayout chatCard = Design.card(this, root);
        Design.label(chatCard, "CONVERSA");
        chatLog = Design.column(this);
        chatCard.addView(chatLog);
        chatLog.addView(Design.text(this, petName + ": Oi! Pode mandar uma mensagem para a gente conversar.", 14, Design.MUTED));

        messageInput = new EditText(this);
        messageInput.setHint("Escreva para " + petName + "...");
        chatCard.addView(messageInput);
        sendBtn = Design.button(chatCard, "Enviar mensagem", "primary", this::sendMessage);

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

        new Thread(() -> {
            try {
                JSONObject cfg = new JSONObject();
                cfg.put("mode", prefs.getString("mode", "off"));
                cfg.put("gemini_api_key", prefs.getString("gemini_api_key", ""));
                cfg.put("gemini_model", prefs.getString("gemini_model", "gemini-2.5-flash"));
                cfg.put("ollama_url", prefs.getString("ollama_url", "http://127.0.0.1:11434"));
                cfg.put("ollama_model", prefs.getString("ollama_model", "llama3.2"));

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
                if (!trigAct.isEmpty() && PetService.running && ("dance".equals(trigAct) || "ninja".equals(trigAct) || "drama".equals(trigAct))) {
                    startService(new Intent(this, PetService.class).setAction(trigAct));
                }
                PythonBridge.module(this).callAttr("progression_event", memDir.getAbsolutePath(), "chat", "Chat");
                if (PetService.running) startService(new Intent(this, PetService.class).setAction("plus:chat"));

                ui.post(() -> {
                    sendBtn.setEnabled(true);
                    SoundEngine.play(this, "caress");
                    String tag = " [" + res.optString("provider", "offline") + "]";
                    chatLog.addView(Design.text(this, petName + tag + ": " + res.optString("reply", ""), 14, Design.ACCENT));
                    String fb = res.optString("fallback_reason", "");
                    if (!fb.isEmpty()) chatLog.addView(Design.text(this, "↳ " + fb, 12, Design.MUTED));
                });
            } catch (Exception e) {
                ui.post(() -> {
                    sendBtn.setEnabled(true);
                    chatLog.addView(Design.text(this, "Erro no chat: " + e.getMessage(), 13, Design.MUTED));
                });
            }
        }).start();
    }
}
