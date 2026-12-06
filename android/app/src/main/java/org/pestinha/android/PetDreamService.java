package org.pestinha.android;

import android.graphics.Color;
import android.graphics.Typeface;
import android.os.Handler;
import android.os.Looper;
import android.service.dreams.DreamService;
import android.view.Gravity;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;
import org.json.JSONObject;
import java.io.File;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class PetDreamService extends DreamService {
    private TextView clockView, quoteView;
    private PetView petView;
    private LinearLayout containerCol;
    private float drift = 0f;
    private float dir = 1f;
    private float oledPhase = 0f;
    private long lastClockSec = -1L;
    private final SimpleDateFormat clockFmt = new SimpleDateFormat("HH:mm", Locale.getDefault());
    private final ExecutorService io = Executors.newSingleThreadExecutor();
    private final Handler ui = new Handler(Looper.getMainLooper());
    private final Runnable anim = new Runnable() {
        @Override public void run() {
            long sec = System.currentTimeMillis() / 1000L;
            if (clockView != null && sec != lastClockSec) {
                lastClockSec = sec;
                clockView.setText(clockFmt.format(new Date(sec * 1000L)));
                oledPhase += 0.08f;
                if (containerCol != null) {
                    containerCol.setTranslationX((float) Math.sin(oledPhase) * 14f);
                    containerCol.setTranslationY((float) Math.cos(oledPhase * 0.7f) * 14f);
                }
            }
            if (petView != null) {
                drift += dir * 2.4f;
                if (drift > 65f) dir = -1f;
                if (drift < -65f) dir = 1f;
                petView.setTranslationX(drift);
                petView.invalidate();
            }
            ui.postDelayed(this, 80);
        }
    };

    @Override public void onAttachedToWindow() {
        super.onAttachedToWindow();
        setInteractive(true);
        setFullscreen(true);
        setScreenBright(false);

        String petId = MemoryActivity.petId(this);
        String petName = Characters.name(this, petId);

        FrameLayout frame = new FrameLayout(this);
        frame.setBackgroundColor(Color.parseColor("#040806"));

        LinearLayout col = new LinearLayout(this);
        containerCol = col;
        col.setOrientation(LinearLayout.VERTICAL);
        col.setGravity(Gravity.CENTER);
        int pad = Design.dp(this, 24);
        col.setPadding(pad, pad, pad, pad);

        clockView = new TextView(this);
        clockView.setTextColor(Color.parseColor("#d8eee0"));
        clockView.setTextSize(68);
        clockView.setGravity(Gravity.CENTER);
        clockView.setTypeface(Typeface.create("sans-serif-thin", Typeface.BOLD));
        col.addView(clockView);

        petView = new PetView(this);
        petView.autoAnimate = true;
        petView.emotion = PetService.emotion;
        try { petView.appearance(Characters.appearance(this, petId)); } catch (Exception ignored) {}
        petView.setOnClickListener(v -> {
            petView.startDance(4000);
            petView.emitParticles("hearts", 10);
            SoundEngine.play(this, "dance");
        });
        col.addView(petView, new LinearLayout.LayoutParams(Design.dp(this, 220), Design.dp(this, 190)));

        quoteView = new TextView(this);
        quoteView.setTextColor(Color.parseColor("#8fb29a"));
        quoteView.setTextSize(15);
        quoteView.setGravity(Gravity.CENTER);
        quoteView.setPadding(Design.dp(this, 16), Design.dp(this, 14), Design.dp(this, 16), 0);
        quoteView.setText(petName + " • Protetor de Tela Pestinha+ (toque no pet para dançar)");
        col.addView(quoteView);

        frame.addView(col, new FrameLayout.LayoutParams(-1, -1));
        setContentView(frame);

        File mem = MemoryActivity.directory(this);
        io.execute(() -> {
            try {
                JSONObject res = new JSONObject(PythonBridge.module(this).callAttr("comedy_lockscreen_quote_api", mem.getAbsolutePath(), petId, "livre", PetService.emotion).toString());
                ui.post(() -> {
                    if (quoteView != null) quoteView.setText(res.optString("quote", quoteView.getText().toString()));
                });
            } catch (Exception ignored) {}
        });
    }

    @Override public void onDreamingStarted() {
        super.onDreamingStarted();
        ui.post(anim);
    }

    @Override public void onDreamingStopped() {
        super.onDreamingStopped();
        ui.removeCallbacks(anim);
    }

    @Override public void onDetachedFromWindow() {
        ui.removeCallbacksAndMessages(null);
        io.shutdownNow();
        super.onDetachedFromWindow();
    }
}
