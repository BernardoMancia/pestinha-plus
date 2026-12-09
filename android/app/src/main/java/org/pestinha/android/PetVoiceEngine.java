package org.pestinha.android;

import android.content.Context;
import android.media.AudioManager;
import android.os.Handler;
import android.os.Looper;
import android.speech.tts.TextToSpeech;
import android.speech.tts.UtteranceProgressListener;
import java.util.Locale;
import java.util.UUID;

public final class PetVoiceEngine {
    private final Context ctx;
    private final AudioManager audioManager;
    private final Handler handler = new Handler(Looper.getMainLooper());
    private TextToSpeech tts;
    private volatile boolean ready = false;
    private volatile boolean enabled = true;
    private volatile boolean allowDynamicVolume = true;
    private volatile float maxShoutCap = 0.85f;
    private Integer savedStreamVol = null;
    private final Runnable restoreWatchdog = this::restoreVolumeLocked;

    public PetVoiceEngine(Context context) {
        this.ctx = context.getApplicationContext();
        this.audioManager = (AudioManager) this.ctx.getSystemService(Context.AUDIO_SERVICE);
        this.tts = new TextToSpeech(this.ctx, status -> {
            if (status == TextToSpeech.SUCCESS && tts != null) {
                int rc = tts.setLanguage(new Locale("pt", "BR"));
                ready = rc != TextToSpeech.LANG_MISSING_DATA && rc != TextToSpeech.LANG_NOT_SUPPORTED;
                tts.setOnUtteranceProgressListener(new UtteranceProgressListener() {
                    @Override public void onStart(String utteranceId) {}
                    @Override public void onDone(String utteranceId) { restoreVolumeLocked(); }
                    @Override public void onError(String utteranceId) { restoreVolumeLocked(); }
                });
            }
        });
    }

    public void setEnabled(boolean on) { this.enabled = on; }
    public void setAllowDynamicVolume(boolean on) { this.allowDynamicVolume = on; }
    public void setMaxShoutCap(float cap) { this.maxShoutCap = Math.max(0.35f, Math.min(1.0f, cap)); }

    private float[] prosodyFor(String emotion, String delivery) {
        float pitch = 1.0f;
        float rate = 1.0f;
        String em = emotion == null ? "observando" : emotion.toLowerCase(Locale.ROOT);
        switch (em) {
            case "feliz": pitch = 1.12f; rate = 1.10f; break;
            case "empolgado": pitch = 1.18f; rate = 1.18f; break;
            case "contente": pitch = 1.06f; rate = 1.03f; break;
            case "curioso": pitch = 1.10f; rate = 1.06f; break;
            case "bravo": pitch = 0.96f; rate = 1.14f; break;
            case "triste": pitch = 0.86f; rate = 0.86f; break;
            case "assustado": pitch = 1.22f; rate = 1.18f; break;
            case "dramatico": pitch = 1.08f; rate = 0.94f; break;
            case "dormindo": pitch = 0.84f; rate = 0.78f; break;
            case "apaixonado": pitch = 1.08f; rate = 0.92f; break;
            case "sarcastico": pitch = 0.92f; rate = 0.93f; break;
            case "entediado": pitch = 0.88f; rate = 0.82f; break;
            case "orgulhoso": pitch = 1.04f; rate = 1.02f; break;
            case "confuso": pitch = 1.10f; rate = 0.95f; break;
            case "envergonhado": pitch = 1.08f; rate = 0.92f; break;
            case "inspirado": pitch = 1.12f; rate = 1.10f; break;
            case "travesso": pitch = 1.14f; rate = 1.12f; break;
            default: break;
        }
        if ("whisper".equalsIgnoreCase(delivery)) {
            rate *= 0.88f;
            pitch *= 0.96f;
        } else if ("shout".equalsIgnoreCase(delivery)) {
            rate *= 1.08f;
            pitch *= 1.08f;
        }
        return new float[]{pitch, rate};
    }

    public synchronized void speak(String text, String emotion, String delivery) {
        if (!enabled || !ready || tts == null || text == null || text.trim().isEmpty()) return;
        String clean = text.trim();
        if (clean.length() > 280) clean = clean.substring(0, 280);
        String dlv = delivery == null ? "normal" : delivery.trim().toLowerCase(Locale.ROOT);

        if (allowDynamicVolume && audioManager != null && ("whisper".equals(dlv) || "shout".equals(dlv))) {
            int ringer = audioManager.getRingerMode();
            if (ringer == AudioManager.RINGER_MODE_NORMAL) {
                int maxV = Math.max(1, audioManager.getStreamMaxVolume(AudioManager.STREAM_MUSIC));
                int curV = audioManager.getStreamVolume(AudioManager.STREAM_MUSIC);
                if (savedStreamVol == null) savedStreamVol = curV;
                int targetV = curV;
                if ("whisper".equals(dlv)) {
                    targetV = Math.max(1, Math.min(curV, Math.round(curV * 0.45f)));
                } else {
                    int capV = Math.max(1, Math.round(maxV * maxShoutCap));
                    int boostV = Math.min(capV, curV + Math.max(1, Math.round(maxV * 0.18f)));
                    targetV = Math.max(curV, boostV);
                }
                if (targetV != curV) {
                    try { audioManager.setStreamVolume(AudioManager.STREAM_MUSIC, targetV, 0); } catch (Throwable ignored) {}
                }
                handler.removeCallbacks(restoreWatchdog);
                handler.postDelayed(restoreWatchdog, 16000L);
            }
        }

        float[] pr = prosodyFor(emotion, dlv);
        tts.setPitch(pr[0]);
        tts.setSpeechRate(pr[1]);
        String uttId = "pet_" + UUID.randomUUID().toString();
        tts.speak(clean, TextToSpeech.QUEUE_FLUSH, null, uttId);
    }

    public synchronized void restoreVolumeLocked() {
        handler.removeCallbacks(restoreWatchdog);
        if (savedStreamVol != null && audioManager != null) {
            try { audioManager.setStreamVolume(AudioManager.STREAM_MUSIC, savedStreamVol, 0); } catch (Throwable ignored) {}
            savedStreamVol = null;
        }
    }

    public void shutdown() {
        restoreVolumeLocked();
        ready = false;
        if (tts != null) {
            try { tts.stop(); } catch (Throwable ignored) {}
            try { tts.shutdown(); } catch (Throwable ignored) {}
            tts = null;
        }
    }
}
