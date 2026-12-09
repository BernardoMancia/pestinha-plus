package org.pestinha.android;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.Insets;
import android.graphics.Typeface;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.Gravity;
import android.view.WindowInsets;
import android.view.WindowManager;
import android.widget.LinearLayout;
import android.widget.TextView;
import org.json.JSONObject;
import java.io.File;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class LockScreenActivity extends Activity {
    private TextView clockView, dateView, quoteView, statusView;
    private LinearLayout rootLayout;
    private PetView petView;
    private int driftTick = 0;
    private final SimpleDateFormat timeFmt = new SimpleDateFormat("HH:mm", Locale.getDefault());
    private final SimpleDateFormat dateFmt = new SimpleDateFormat("EEEE, dd/MM", Locale.getDefault());
    private final ExecutorService io = Executors.newSingleThreadExecutor();
    private final Handler ui = new Handler(Looper.getMainLooper());
    private final Runnable clearKeepScreenOn = () -> getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
    private final Runnable clockTick = new Runnable() {
        @Override public void run() {
            Date now = new Date();
            clockView.setText(timeFmt.format(now));
            dateView.setText(dateFmt.format(now));
            driftTick++;
            if (driftTick % 60 == 0 && rootLayout != null) {
                float d = Design.dp(LockScreenActivity.this, 5);
                float angle = (driftTick / 60f) * 1.1f;
                rootLayout.setTranslationX((float) Math.sin(angle) * d);
                rootLayout.setTranslationY((float) Math.cos(angle) * d);
            }
            ui.postDelayed(this, 1000);
        }
    };

    private void bumpKeepScreenOn() {
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        ui.removeCallbacks(clearKeepScreenOn);
        ui.postDelayed(clearKeepScreenOn, 300_000L);
    }

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O_MR1) {
            setShowWhenLocked(true);
            setTurnScreenOn(true);
        } else {
            getWindow().addFlags(
                    WindowManager.LayoutParams.FLAG_SHOW_WHEN_LOCKED
                            | WindowManager.LayoutParams.FLAG_TURN_SCREEN_ON
            );
        }
        bumpKeepScreenOn();

        String petId = MemoryActivity.petId(this);
        String petName = Characters.name(this, petId);

        LinearLayout root = new LinearLayout(this);
        rootLayout = root;
        root.setOrientation(LinearLayout.VERTICAL);
        root.setGravity(Gravity.CENTER_HORIZONTAL);
        root.setBackgroundColor(Color.parseColor("#070c09"));
        int pad = Design.dp(this, 22);
        root.setPadding(pad, Design.dp(this, 44), pad, Design.dp(this, 28));

        clockView = new TextView(this);
        clockView.setTextColor(Color.parseColor("#eef8f1"));
        clockView.setTextSize(62);
        clockView.setGravity(Gravity.CENTER);
        clockView.setTypeface(Typeface.create("sans-serif-light", Typeface.BOLD));
        root.addView(clockView);

        dateView = new TextView(this);
        dateView.setTextColor(Color.parseColor("#8fa996"));
        dateView.setTextSize(15);
        dateView.setGravity(Gravity.CENTER);
        root.addView(dateView);

        statusView = new TextView(this);
        statusView.setTextColor(Design.ACCENT);
        statusView.setTextSize(13);
        statusView.setGravity(Gravity.CENTER);
        statusView.setPadding(0, Design.dp(this, 8), 0, Design.dp(this, 10));
        statusView.setText(petName + " • Pestinha+ • Tela Viva");
        root.addView(statusView);

        petView = new PetView(this);
        petView.autoAnimate = true;
        petView.emotion = PetService.emotion;
        try { petView.appearance(Characters.appearance(this, petId)); } catch (Exception ignored) {}
        petView.setOnClickListener(v -> doCaress());
        LinearLayout.LayoutParams petLp = new LinearLayout.LayoutParams(-1, Design.dp(this, 210));
        petLp.topMargin = Design.dp(this, 10);
        petLp.bottomMargin = Design.dp(this, 12);
        root.addView(petView, petLp);

        quoteView = new TextView(this);
        quoteView.setTextColor(Color.parseColor("#e5f4ea"));
        quoteView.setTextSize(16);
        quoteView.setGravity(Gravity.CENTER);
        quoteView.setPadding(Design.dp(this, 16), Design.dp(this, 14), Design.dp(this, 16), Design.dp(this, 14));
        quoteView.setBackground(Design.shape(this, Color.parseColor("#131d17"), 18, Color.parseColor("#2c4234")));
        quoteView.setText(petName + " está vigiando sua tela bloqueada!");
        root.addView(quoteView, new LinearLayout.LayoutParams(-1, -2));

        LinearLayout row1 = new LinearLayout(this);
        row1.setOrientation(LinearLayout.HORIZONTAL);
        LinearLayout.LayoutParams rLp = new LinearLayout.LayoutParams(-1, -2);
        rLp.topMargin = Design.dp(this, 18);
        root.addView(row1, rLp);

        addBtn(row1, "Carinho", this::doCaress);
        addBtn(row1, "Piada", this::doJoke);
        addBtn(row1, "Dançar", this::doDance);

        LinearLayout row2 = new LinearLayout(this);
        row2.setOrientation(LinearLayout.HORIZONTAL);
        LinearLayout.LayoutParams r2Lp = new LinearLayout.LayoutParams(-1, -2);
        r2Lp.topMargin = Design.dp(this, 10);
        root.addView(row2, r2Lp);

        addBtn(row2, "Roleta", this::doWheel);
        addBtn(row2, "Ninja", () -> {
            petView.startNinja(4000);
            SoundEngine.play(this, "ninja");
            if (PetService.running) startService(new Intent(this, PetService.class).setAction("ninja"));
        });
        addBtn(row2, "Fechar", this::finish);

        root.setOnApplyWindowInsetsListener((v, insets) -> {
            int hPad = Design.dp(this, 22);
            if (Build.VERSION.SDK_INT >= 30) {
                Insets sb = insets.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
                v.setPadding(hPad + sb.left, Design.dp(this, 28) + sb.top, hPad + sb.right, Design.dp(this, 20) + sb.bottom);
                return WindowInsets.CONSUMED;
            }
            v.setPadding(hPad + insets.getSystemWindowInsetLeft(), Design.dp(this, 28) + insets.getSystemWindowInsetTop(), hPad + insets.getSystemWindowInsetRight(), Design.dp(this, 20) + insets.getSystemWindowInsetBottom());
            return insets.consumeSystemWindowInsets();
        });
        setContentView(root);
        root.requestApplyInsets();
        loadQuote();
    }

    private void addBtn(LinearLayout row, String label, Runnable act) {
        android.widget.Button b = new android.widget.Button(this);
        b.setText(label);
        b.setAllCaps(false);
        b.setTextColor(Color.parseColor("#eef8f1"));
        b.setBackground(Design.shape(this, Color.parseColor("#1b2920"), 14, Color.parseColor("#35523f")));
        b.setOnClickListener(v -> { bumpKeepScreenOn(); act.run(); });
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, -2, 1);
        int m = Design.dp(this, 4);
        lp.setMargins(m, 0, m, 0);
        row.addView(b, lp);
    }

    private void doCaress() {
        petView.caressing = true;
        petView.emotion = "feliz";
        petView.emitParticles("hearts", 10);
        SoundEngine.play(this, "caress");
        if (PetService.running) startService(new Intent(this, PetService.class).setAction("caress"));
        ui.postDelayed(() -> petView.caressing = false, 2000);
    }

    private void doDance() {
        petView.startDance(5000);
        SoundEngine.play(this, "dance");
        if (PetService.running) startService(new Intent(this, PetService.class).setAction("dance"));
    }

    private void doJoke() {
        String petId = MemoryActivity.petId(this);
        File mem = MemoryActivity.directory(this);
        io.execute(() -> {
            try {
                JSONObject res = new JSONObject(PythonBridge.module(this).callAttr("comedy_joke_api", mem.getAbsolutePath(), petId, "").toString());
                String txt = res.optString("texto", "");
                ui.post(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    quoteView.setText(txt);
                    petView.emitParticles("stars", 8);
                    SoundEngine.play(this, "caress");
                });
            } catch (Exception ignored) {}
        });
    }

    private void doWheel() {
        String petId = MemoryActivity.petId(this);
        File mem = MemoryActivity.directory(this);
        io.execute(() -> {
            try {
                JSONObject res = new JSONObject(PythonBridge.module(this).callAttr("comedy_wheel_api", mem.getAbsolutePath(), petId).toString());
                String title = res.optString("title", "Roleta");
                String msg = res.optString("message", "");
                String act = res.optString("action", "");
                ui.post(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    quoteView.setText(title + ": " + msg);
                    SoundEngine.play(this, "roulette");
                    if ("dance".equals(act)) petView.startDance(4500);
                    else if ("ninja".equals(act)) petView.startNinja(4000);
                    else if ("drama".equals(act)) petView.startDrama(4500);
                    else petView.emitParticles("stars", 12);
                });
            } catch (Exception ignored) {}
        });
    }

    private void loadQuote() {
        String petId = MemoryActivity.petId(this);
        String petName = Characters.name(this, petId);
        File mem = MemoryActivity.directory(this);
        io.execute(() -> {
            try {
                JSONObject res = new JSONObject(PythonBridge.module(this).callAttr("comedy_lockscreen_quote_api", mem.getAbsolutePath(), petId, "livre", PetService.emotion).toString());
                ui.post(() -> {
                    if (isFinishing() || isDestroyed()) return;
                    quoteView.setText(res.optString("quote", quoteView.getText().toString()));
                    int neurons = res.optInt("neurons", 4266);
                    int syn = res.optInt("synapses", 1075663);
                    statusView.setText(petName + " • QI " + res.optInt("iq", 90) + "/360 (" + res.optString("stage", "Esperto") + ") • " + neurons + "n / " + (syn / 1000) + "k sin.");
                });
            } catch (Exception ignored) {}
        });
    }

    @Override protected void onResume() {
        super.onResume();
        ui.post(clockTick);
    }

    @Override protected void onPause() {
        super.onPause();
        ui.removeCallbacks(clockTick);
    }

    @Override protected void onDestroy() {
        ui.removeCallbacksAndMessages(null);
        io.shutdownNow();
        super.onDestroy();
    }
}
