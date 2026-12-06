package org.pestinha.android;

import android.app.Activity;
import android.content.Intent;
import android.graphics.*;
import android.os.*;
import android.view.Gravity;
import android.view.View;
import android.widget.*;
import org.json.*;
import java.io.File;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class TeleportActivity extends Activity {
    private static final int REQ_SCAN_QR = 42;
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
                        String ev = data.optString("event", "received");
                        String mode = data.optString("mode", "teleport");
                        polling = false;
                        if ("pulled".equals(ev)) {
                            ui.post(() -> {
                                if (isFinishing() || isDestroyed()) return;
                                qrView.setMatrix(null);
                                SoundEngine.play(TeleportActivity.this, "portal");
                                if ("teleport".equals(mode) && PetService.running) {
                                    statusLabel.setText("PC puxou o pet (Teletransporte)! Recolhendo no celular...");
                                    startService(new Intent(TeleportActivity.this, PetService.class).setAction("portal_out"));
                                    ui.postDelayed(() -> stopService(new Intent(TeleportActivity.this, PetService.class)), 900);
                                } else {
                                    statusLabel.setText("PC buscou uma cópia do pet com sucesso (" + mode + ")!");
                                }
                            });
                            return;
                        }
                        JSONObject bundle = data.getJSONObject("bundle");
                        applyIncomingBundle(bundle, mode);
                        return;
                    }
                } catch (Exception ignored) {}
                if (polling) ui.postDelayed(pollReceived, 1000);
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
        root.addView(Design.text(this, "Portal Wi-Fi Local Cifrado", 25, Design.TEXT));
        root.addView(Design.text(this, "Escaneie o QR Code do PC com a câmera para puxar ou sincronizar (2 vias, sem perder XP/truques) na mesma rede Wi-Fi.", 13, Design.MUTED));

        LinearLayout scanCard = Design.card(this, root);
        Design.label(scanCard, "CONEXÃO INSTANTÂNEA POR QR CODE");
        Design.iconButton(scanCard, "qr_scan", "Escanear QR Code do PC (Câmera)", "primary", () ->
                startActivityForResult(new Intent(this, QrScannerActivity.class), REQ_SCAN_QR));
        statusLabel = Design.text(this, "Pronto para escanear o QR do PC ou abrir um portal.", 14, Design.TEXT);
        statusLabel.setTextIsSelectable(true);
        scanCard.addView(statusLabel);

        LinearLayout modeCard = Design.card(this, root);
        Design.label(modeCard, "MODO DE TRANSFERÊNCIA");
        modeSpinner = new Spinner(this);
        modeSpinner.setAdapter(new ArrayAdapter<>(this, android.R.layout.simple_spinner_dropdown_item,
                new String[]{"Teletransportar (portal + recolhe na origem)", "Sincronizar 2 Vias (mescla progresso nos dois)"}));
        modeCard.addView(modeSpinner);

        LinearLayout cliCard = Design.card(this, root);
        Design.label(cliCard, "CONECTAR AO PC (MANUAL OU PÓS-SCAN)");
        peerInput = new EditText(this);
        peerInput.setHint("Ex.: 192.168.1.50:45820 ou pestinha://sync?...");
        cliCard.addView(peerInput);
        pinInput = new EditText(this);
        pinInput.setHint("PIN de 6 dígitos (preenchido pelo QR)");
        cliCard.addView(pinInput);
        Design.iconButton(cliCard, "pull", "Puxar Pet do PC", "primary", this::pullFromPc);
        Design.iconButton(cliCard, "sync", "Sincronizar 2 Vias com PC (Sem Perdas)", "secondary", this::syncWithPc);
        Design.iconButton(cliCard, "push", "Enviar Pet para o PC", "secondary", this::pushToPc);

        LinearLayout srvCard = Design.card(this, root);
        Design.label(srvCard, "MODO SERVIDOR (GERAR QR PARA O PC)");
        qrView = new QrCanvasView(this);
        LinearLayout.LayoutParams qp = new LinearLayout.LayoutParams(Design.dp(this, 230), Design.dp(this, 230));
        qp.gravity = Gravity.CENTER_HORIZONTAL;
        qp.bottomMargin = Design.dp(this, 10);
        srvCard.addView(qrView, qp);

        Design.iconButton(srvCard, "sync", "Gerar QR p/ Sincronizar 2 Vias", "primary", () -> startServer("sync"));
        Design.iconButton(srvCard, "push", "Gerar QR p/ Enviar ao PC", "secondary", () -> startServer("send"));
        Design.iconButton(srvCard, "pull", "Aguardar Envio do PC", "secondary", () -> startServer("receive"));
        Design.iconButton(srvCard, "close", "Fechar Portal", "secondary", this::stopServer);

        setContentView(scroll);
        Design.install(this, scroll);
    }

    @Override protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode != REQ_SCAN_QR || resultCode != RESULT_OK || data == null) return;
        String qrText = data.getStringExtra(QrScannerActivity.EXTRA_QR_TEXT);
        if (qrText == null || qrText.trim().isEmpty()) return;
        peerInput.setText(qrText.trim());
        statusLabel.setText("QR Code do PC lido! Conectando...");
        io.execute(() -> {
            try {
                String parsedRaw = PythonBridge.module(this).callAttr("parse_pairing_input_api", qrText.trim()).toString();
                JSONObject parsed = new JSONObject(parsedRaw);
                String pin = parsed.optString("pin", "");
                String role = parsed.optString("role", "send");
                String mode = parsed.optString("mode", "teleport");
                ui.post(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    pinInput.setText(pin);
                    modeSpinner.setSelection("sync".equals(mode) || "sync".equals(role) ? 1 : 0);
                    if ("sync".equals(role) || "sync".equals(mode)) {
                        syncWithPc();
                    } else if ("receive".equals(role)) {
                        pushToPc();
                    } else {
                        pullFromPc();
                    }
                });
            } catch (Exception e) {
                ui.post(() -> {
                    if (!isFinishing() && !isDestroyed()) statusLabel.setText("QR inválido: " + e.getMessage());
                });
            }
        });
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
        String mode = "sync".equals(role) ? "sync" : selectedMode();
        statusLabel.setText("Iniciando portal Wi-Fi cifrado...");
        io.execute(() -> {
            try {
                String bundleJson = ("send".equals(role) || "sync".equals(role)) ? buildLocalBundleJson() : "";
                String infoRaw = PythonBridge.module(this).callAttr("start_lan_server_api", mode, role, bundleJson).toString();
                JSONObject info = new JSONObject(infoRaw);
                String uri = info.optString("uri", "");
                String qrJson = PythonBridge.module(this).callAttr("qr_matrix_json", uri).toString();
                JSONArray mat = new JSONArray(qrJson);
                ui.post(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    qrView.setMatrix(mat);
                    String label = "sync".equals(role) ? "Sincronização 2 Vias pronta"
                            : "send".equals(role) ? "Pronto p/ PC buscar (" + mode + ")"
                            : "Aguardando PC enviar (" + mode + ")";
                    statusLabel.setText(label + "\n"
                            + "IP:Porta → " + info.optString("host") + ":" + info.optInt("port") + "\n"
                            + "PIN → " + info.optString("pin"));
                    polling = true;
                    ui.postDelayed(pollReceived, 1000);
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

    private void syncWithPc() {
        if (PetService.busy && !PetService.running) {
            Toast.makeText(this, "Aguarde o salvamento do pet terminar.", Toast.LENGTH_SHORT).show();
            return;
        }
        String peer = peerInput.getText().toString().trim();
        String pin = pinInput.getText().toString().trim();
        if (peer.isEmpty()) { Toast.makeText(this, "Escaneie o QR do PC ou informe IP:PORTA.", Toast.LENGTH_SHORT).show(); return; }
        statusLabel.setText("Sincronizando 2 vias com o PC (mesclando cérebro, XP e truques)...");
        io.execute(() -> {
            try {
                String localBundle = buildLocalBundleJson();
                String raw = PythonBridge.module(this).callAttr("lan_sync_api", peer, pin, localBundle).toString();
                JSONObject data = new JSONObject(raw);
                applyIncomingBundle(data.getJSONObject("bundle"), "sync");
            } catch (Exception e) {
                ui.post(() -> { if (!isFinishing() && !isDestroyed()) statusLabel.setText("Erro ao sincronizar: " + e.getMessage()); });
            }
        });
    }

    private void pushToPc() {
        String peer = peerInput.getText().toString().trim();
        String pin = pinInput.getText().toString().trim();
        String mode = selectedMode();
        if (peer.isEmpty()) { Toast.makeText(this, "Escaneie o QR do PC ou informe IP:PORTA.", Toast.LENGTH_SHORT).show(); return; }
        statusLabel.setText("Enviando pet cifrado pelo portal...");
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
        if (peer.isEmpty()) { Toast.makeText(this, "Escaneie o QR do PC ou informe IP:PORTA.", Toast.LENGTH_SHORT).show(); return; }
        statusLabel.setText("Puxando pet do PC pelo portal cifrado...");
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
        PythonBridge.module(this).callAttr("progression_event", dest.getAbsolutePath(), "teleport", "Sync Wi-Fi (" + mode + ")");
        ui.post(() -> {
            if (isFinishing() || isDestroyed()) return;
            qrView.setMatrix(null);
            SoundEngine.play(this, "portal");
            String msg = "sync".equals(mode)
                    ? "Sincronização 2 Vias concluída! '" + Characters.name(this, targetId) + "' atualizado no PC e no celular."
                    : "Pet '" + Characters.name(this, targetId) + "' puxado e restaurado (" + mode + ")!";
            statusLabel.setText(msg);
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
                paint.setTextAlign(Paint.Align.CENTER);
                canvas.drawText("QR Code", getWidth() / 2f, getHeight() / 2f + 10f, paint);
                return;
            }
            int n = matrix.length();
            int quiet = 4;
            int total = n + quiet * 2;
            int cell = Math.max(2, Math.min(getWidth(), getHeight()) / total);
            int board = cell * total;
            int ox = (getWidth() - board) / 2 + quiet * cell;
            int oy = (getHeight() - board) / 2 + quiet * cell;
            paint.setColor(Color.BLACK);
            for (int r = 0; r < n; r++) {
                JSONArray row = matrix.optJSONArray(r);
                if (row == null) continue;
                for (int c = 0; c < n; c++) {
                    if (row.optBoolean(c, false)) {
                        canvas.drawRect(ox + c * cell, oy + r * cell, ox + (c + 1) * cell, oy + (r + 1) * cell, paint);
                    }
                }
            }
        }
    }
}
