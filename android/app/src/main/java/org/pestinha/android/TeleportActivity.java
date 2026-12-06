package org.pestinha.android;

import android.app.Activity;
import android.content.Intent;
import android.graphics.*;
import android.os.*;
import android.view.View;
import android.widget.*;
import org.json.*;
import java.io.File;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class TeleportActivity extends Activity {
    private final Handler ui = new Handler(Looper.getMainLooper());
    private final ExecutorService io = Executors.newSingleThreadExecutor();
    private Spinner modeSpinner;
    private TextView statusLabel;
    private EditText peerInput, pinInput;
    private QrCanvasView qrView;
    private volatile boolean polling = false;

    private final Runnable pollReceived = new Runnable() {
        @Override public void run() {
            if (!polling || isFinishing() || isDestroyed()) return;
            io.execute(() -> {
                try {
                    String raw = PythonBridge.module(TeleportActivity.this).callAttr("poll_lan_received_api").toString();
                    if (!raw.isEmpty()) {
                        JSONObject data = new JSONObject(raw);
                        JSONObject bundle = data.getJSONObject("bundle");
                        String mode = data.optString("mode", "teleport");
                        applyIncomingBundle(bundle, mode);
                        polling = false;
                        return;
                    }
                } catch (Exception ignored) {}
                if (polling) ui.postDelayed(pollReceived, 1200);
            });
        }
    };

    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        ScrollView scroll = new ScrollView(this);
        LinearLayout root = Design.column(this);
        root.setPadding(Design.dp(this, 20), Design.dp(this, 24), Design.dp(this, 20), Design.dp(this, 36));
        scroll.addView(root);

        Design.label(root, "TELETRANSPORTE & SYNC PC ↔ ANDROID");
        root.addView(Design.text(this, "Portal Wi-Fi Local", 26, Design.TEXT));
        root.addView(Design.text(this, "Transfira cérebro LIF, humor, aparência, XP e pets personalizados na mesma rede Wi-Fi sem nuvem.", 13, Design.MUTED));

        LinearLayout modeCard = Design.card(this, root);
        Design.label(modeCard, "MODO DE TRANSFERÊNCIA");
        modeSpinner = new Spinner(this);
        modeSpinner.setAdapter(new ArrayAdapter<>(this, android.R.layout.simple_spinner_dropdown_item,
                new String[]{"Teletransportar (portal + recolhe na origem)", "Sincronizar (mantém nos dois)"}));
        modeCard.addView(modeSpinner);

        LinearLayout srvCard = Design.card(this, root);
        Design.label(srvCard, "MODO SERVIDOR (ESTE CELULAR AGUARDA O PC)");
        qrView = new QrCanvasView(this);
        LinearLayout.LayoutParams qp = new LinearLayout.LayoutParams(Design.dp(this, 190), Design.dp(this, 190));
        qp.gravity = android.view.Gravity.CENTER_HORIZONTAL;
        qp.bottomMargin = Design.dp(this, 10);
        srvCard.addView(qrView, qp);

        statusLabel = Design.text(this, "Servidor parado.", 14, Design.TEXT);
        statusLabel.setTextIsSelectable(true);
        srvCard.addView(statusLabel);

        Design.button(srvCard, "Abrir Portal p/ Enviar ao PC", "primary", () -> startServer("send"));
        Design.button(srvCard, "Aguardar Recebimento do PC", "secondary", () -> startServer("receive"));
        Design.button(srvCard, "Fechar Portal", "secondary", this::stopServer);

        LinearLayout cliCard = Design.card(this, root);
        Design.label(cliCard, "CONECTAR AO PC (DIGITE IP:PORTA OU URI DO PC)");
        peerInput = new EditText(this);
        peerInput.setHint("Ex.: 192.168.1.50:45820 ou pestinha://sync?...");
        cliCard.addView(peerInput);
        pinInput = new EditText(this);
        pinInput.setHint("PIN de 6 dígitos (opcional se estiver na URI)");
        cliCard.addView(pinInput);
        Design.button(cliCard, "Enviar Pet para o PC", "primary", this::pushToPc);
        Design.button(cliCard, "Puxar Pet do PC", "secondary", this::pullFromPc);

        setContentView(scroll);
        Design.install(this, scroll);
    }

    private String selectedMode() {
        return modeSpinner.getSelectedItemPosition() == 1 ? "sync" : "teleport";
    }

    private String buildLocalBundleJson() throws Exception {
        String petId = MemoryActivity.petId(this);
        JSONObject def = Characters.definition(this, petId);
        JSONObject ap = Characters.appearance(this, petId);
        JSONObject routine = MemoryActivity.collectRoutineJson(this);
        return PythonBridge.module(this).callAttr(
                "export_unified_v2",
                petId,
                MemoryActivity.directory(this).getAbsolutePath(),
                def.toString(),
                ap.toString(),
                routine.toString(),
                Characters.customDir(this).getAbsolutePath()
        ).toString();
    }

    private void startServer(String role) {
        String mode = selectedMode();
        statusLabel.setText("Iniciando servidor Wi-Fi...");
        io.execute(() -> {
            try {
                String bundleJson = "send".equals(role) ? buildLocalBundleJson() : "";
                String infoRaw = PythonBridge.module(this).callAttr("start_lan_server_api", mode, role, bundleJson).toString();
                JSONObject info = new JSONObject(infoRaw);
                String uri = info.optString("uri", "");
                String qrJson = PythonBridge.module(this).callAttr("qr_matrix_json", uri).toString();
                JSONArray mat = new JSONArray(qrJson);
                ui.post(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    qrView.setMatrix(mat);
                    statusLabel.setText(("send".equals(role) ? "Pronto p/ PC buscar (" : "Aguardando PC enviar (") + mode + ")\n"
                            + "IP:Porta → " + info.optString("host") + ":" + info.optInt("port") + "\n"
                            + "PIN → " + info.optString("pin"));
                    if ("receive".equals(role)) {
                        polling = true;
                        ui.postDelayed(pollReceived, 1200);
                    }
                });
            } catch (Exception e) {
                ui.post(() -> { if (!isFinishing() && !isDestroyed()) statusLabel.setText("Erro ao abrir portal: " + e.getMessage()); });
            }
        });
    }

    private void stopServer() {
        polling = false;
        ui.removeCallbacks(pollReceived);
        io.execute(() -> {
            try { PythonBridge.module(this).callAttr("stop_lan_server_api"); } catch (Exception ignored) {}
            ui.post(() -> {
                if (isFinishing() || isDestroyed()) return;
                qrView.setMatrix(null);
                statusLabel.setText("Portal encerrado.");
            });
        });
    }

    private void pushToPc() {
        String peer = peerInput.getText().toString().trim();
        String pin = pinInput.getText().toString().trim();
        String mode = selectedMode();
        if (peer.isEmpty()) { Toast.makeText(this, "Informe IP:PORTA ou URI do PC.", Toast.LENGTH_SHORT).show(); return; }
        statusLabel.setText("Enviando pet pelo portal...");
        if ("teleport".equals(mode) && PetService.running) {
            startService(new Intent(this, PetService.class).setAction("portal_out"));
        }
        io.execute(() -> {
            try {
                String bundleJson = buildLocalBundleJson();
                String res = PythonBridge.module(this).callAttr("lan_push_api", peer, pin, mode, bundleJson).toString();
                PythonBridge.module(this).callAttr("progression_event", MemoryActivity.directory(this).getAbsolutePath(), "teleport", "Enviou para PC");
                ui.post(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    SoundEngine.play(this, "portal");
                    statusLabel.setText("Transferência concluída (" + mode + ")!\n" + res);
                    if ("teleport".equals(mode) && PetService.running) {
                        ui.postDelayed(() -> stopService(new Intent(this, PetService.class)), 900);
                    }
                });
            } catch (Exception e) {
                ui.post(() -> { if (!isFinishing() && !isDestroyed()) statusLabel.setText("Erro ao enviar: " + e.getMessage()); });
            }
        });
    }

    private void pullFromPc() {
        if (PetService.busy && !PetService.running) {
            Toast.makeText(this, "Aguarde o salvamento do pet terminar.", Toast.LENGTH_SHORT).show();
            return;
        }
        String peer = peerInput.getText().toString().trim();
        String pin = pinInput.getText().toString().trim();
        if (peer.isEmpty()) { Toast.makeText(this, "Informe IP:PORTA ou URI do PC.", Toast.LENGTH_SHORT).show(); return; }
        statusLabel.setText("Buscando pet no PC...");
        io.execute(() -> {
            try {
                String raw = PythonBridge.module(this).callAttr("lan_pull_api", peer, pin).toString();
                JSONObject data = new JSONObject(raw);
                applyIncomingBundle(data.getJSONObject("bundle"), data.optString("mode", "teleport"));
            } catch (Exception e) {
                ui.post(() -> { if (!isFinishing() && !isDestroyed()) statusLabel.setText("Erro ao puxar: " + e.getMessage()); });
            }
        });
    }

    private void applyIncomingBundle(JSONObject bundle, String mode) throws Exception {
        if (PetService.busy && !PetService.running) {
            throw new IllegalStateException("Serviço ocupando a memória; tente em instantes.");
        }
        String targetId = bundle.getString("pet_id");
        File dest = new File(getFilesDir(), "memory/" + targetId);
        PythonBridge.module(this).callAttr(
                "validate_and_apply_unified",
                bundle.toString(),
                dest.getAbsolutePath(),
                Characters.customDir(this).getAbsolutePath(),
                ""
        );
        if (bundle.has("appearance")) Characters.saveAppearanceFromJson(this, targetId, bundle.optJSONObject("appearance"));
        if (bundle.has("routine")) MemoryActivity.applyRoutineJson(this, bundle.optJSONObject("routine"));
        getSharedPreferences("pet", 0).edit().putString("character", Characters.normalize(this, targetId)).apply();
        PythonBridge.module(this).callAttr("progression_event", dest.getAbsolutePath(), "teleport", "Recebeu via Wi-Fi (" + mode + ")");
        ui.post(() -> {
            if (isFinishing() || isDestroyed()) return;
            SoundEngine.play(this, "portal");
            statusLabel.setText("Pet '" + Characters.name(this, targetId) + "' recebido e restaurado (" + mode + ")!");
            if (PetService.running) startService(new Intent(this, PetService.class).setAction("portal_in"));
            PetWidgetProvider.refreshAll(this);
        });
    }

    @Override protected void onDestroy() {
        polling = false;
        ui.removeCallbacksAndMessages(null);
        try {
            io.execute(() -> {
                try { PythonBridge.module(this).callAttr("stop_lan_server_api"); } catch (Exception ignored) {}
            });
        } catch (Exception ignored) {}
        io.shutdown();
        super.onDestroy();
    }

    private static final class QrCanvasView extends View {
        private final Paint paint = new Paint();
        private JSONArray matrix;
        QrCanvasView(android.content.Context c) { super(c); }
        void setMatrix(JSONArray m) { this.matrix = m; invalidate(); }
        @Override protected void onDraw(Canvas canvas) {
            super.onDraw(canvas);
            canvas.drawColor(Color.WHITE);
            if (matrix == null || matrix.length() == 0) {
                paint.setColor(Color.DKGRAY);
                paint.setTextSize(28f);
                canvas.drawText("QR Code", getWidth() / 2f - 55f, getHeight() / 2f, paint);
                return;
            }
            int n = matrix.length();
            float margin = 16f;
            float cell = (Math.min(getWidth(), getHeight()) - margin * 2f) / n;
            paint.setColor(Color.BLACK);
            for (int r = 0; r < n; r++) {
                JSONArray row = matrix.optJSONArray(r);
                if (row == null) continue;
                for (int c = 0; c < n; c++) {
                    if (row.optBoolean(c, false)) {
                        canvas.drawRect(margin + c * cell, margin + r * cell, margin + (c + 1) * cell + 0.5f, margin + (r + 1) * cell + 0.5f, paint);
                    }
                }
            }
        }
    }
}
