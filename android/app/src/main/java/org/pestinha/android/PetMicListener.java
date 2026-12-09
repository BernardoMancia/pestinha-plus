package org.pestinha.android;

import android.Manifest;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.os.Bundle;
import android.speech.RecognitionListener;
import android.speech.RecognizerIntent;
import android.speech.SpeechRecognizer;
import java.util.ArrayList;

public final class PetMicListener {
    public interface Listener {
        void onResult(String text);
        void onError(String message);
    }

    private final Context ctx;
    private SpeechRecognizer recognizer;
    private boolean listening = false;

    public PetMicListener(Context context) {
        this.ctx = context.getApplicationContext();
    }

    public boolean hasPermission() {
        return ctx.checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED;
    }

    public boolean isListening() {
        return listening;
    }

    public boolean startListening(Listener listener) {
        if (!hasPermission() || !SpeechRecognizer.isRecognitionAvailable(ctx)) {
            if (listener != null) listener.onError("Permissão de microfone ou reconhecimento indisponível.");
            return false;
        }
        stop();
        try {
            recognizer = SpeechRecognizer.createSpeechRecognizer(ctx);
            recognizer.setRecognitionListener(new RecognitionListener() {
                @Override public void onReadyForSpeech(Bundle params) { listening = true; }
                @Override public void onBeginningOfSpeech() {}
                @Override public void onRmsChanged(float rmsdB) {}
                @Override public void onBufferReceived(byte[] buffer) {}
                @Override public void onEndOfSpeech() { listening = false; }
                @Override public void onError(int error) {
                    listening = false;
                    if (listener != null) listener.onError("Código de microfone: " + error);
                }
                @Override public void onResults(Bundle results) {
                    listening = false;
                    ArrayList<String> list = results != null ? results.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION) : null;
                    String text = (list != null && !list.isEmpty()) ? list.get(0) : "";
                    if (listener != null && text != null && !text.trim().isEmpty()) {
                        listener.onResult(text.trim());
                    }
                }
                @Override public void onPartialResults(Bundle partialResults) {}
                @Override public void onEvent(int eventType, Bundle params) {}
            });
            Intent intent = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, "pt-BR");
            intent.putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 1);
            recognizer.startListening(intent);
            listening = true;
            return true;
        } catch (Throwable err) {
            listening = false;
            if (listener != null) listener.onError(String.valueOf(err.getMessage()));
            return false;
        }
    }

    public void stop() {
        listening = false;
        if (recognizer != null) {
            try { recognizer.stopListening(); } catch (Throwable ignored) {}
            try { recognizer.destroy(); } catch (Throwable ignored) {}
            recognizer = null;
        }
    }
}
