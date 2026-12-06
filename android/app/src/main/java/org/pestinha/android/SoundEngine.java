package org.pestinha.android;

import android.content.Context;
import android.content.SharedPreferences;
import android.media.AudioAttributes;
import android.media.AudioFormat;
import android.media.AudioTrack;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

final class SoundEngine {
    private static final int RATE = 22050;
    private static final ExecutorService EXEC = Executors.newSingleThreadExecutor();

    static boolean isEnabled(Context c) {
        return c.getSharedPreferences("pet", 0).getBoolean("sound_enabled", true);
    }

    static float volume(Context c) {
        return Math.max(0f, Math.min(1f, c.getSharedPreferences("pet", 0).getInt("sound_volume", 40) / 100f));
    }

    static void setEnabled(Context c, boolean enabled) {
        c.getSharedPreferences("pet", 0).edit().putBoolean("sound_enabled", enabled).apply();
    }

    static void setVolume(Context c, int pct) {
        c.getSharedPreferences("pet", 0).edit().putInt("sound_volume", Math.max(0, Math.min(100, pct))).apply();
    }

    static short[] synthesize(String kind, float vol) {
        double[][] notes;
        switch (kind) {
            case "caress": notes = new double[][]{{523.25, 0.055, 0}, {659.25, 0.055, 0}, {783.99, 0.09, 0}}; break;
            case "poke": notes = new double[][]{{392.0, 0.045, 1}, {523.25, 0.055, 1}}; break;
            case "bounce": notes = new double[][]{{220.0, 0.04, 2}, {330.0, 0.045, 2}}; break;
            case "care": notes = new double[][]{{440.0, 0.06, 0}, {554.37, 0.06, 0}, {659.25, 0.10, 0}}; break;
            case "brick": notes = new double[][]{{660.0, 0.04, 1}, {880.0, 0.05, 1}}; break;
            case "launch": notes = new double[][]{{240.0, 0.04, 2}, {360.0, 0.05, 2}, {520.0, 0.065, 2}}; break;
            case "protest": notes = new double[][]{{196.0, 0.08, 1}, {164.81, 0.11, 1}}; break;
            case "win": notes = new double[][]{{523.25, 0.07, 1}, {659.25, 0.07, 1}, {783.99, 0.07, 1}, {1046.5, 0.15, 1}}; break;
            case "achievement": notes = new double[][]{{587.33, 0.06, 0}, {739.99, 0.06, 0}, {880.0, 0.07, 0}, {1174.66, 0.15, 0}}; break;
            case "portal": notes = new double[][]{{300.0, 0.05, 0}, {450.0, 0.05, 0}, {675.0, 0.06, 0}, {980.0, 0.09, 0}}; break;
            case "dance": notes = new double[][]{{523.25, 0.065, 1}, {659.25, 0.065, 1}, {783.99, 0.065, 1}, {659.25, 0.065, 1}, {880.0, 0.08, 1}, {1046.5, 0.12, 1}}; break;
            case "ninja": notes = new double[][]{{720.0, 0.04, 2}, {420.0, 0.05, 2}, {240.0, 0.07, 0}}; break;
            case "drama": notes = new double[][]{{392.0, 0.09, 0}, {369.99, 0.09, 0}, {349.23, 0.10, 0}, {329.63, 0.15, 0}}; break;
            case "bug_hit": notes = new double[][]{{587.33, 0.035, 1}, {987.77, 0.055, 1}}; break;
            case "cheat": notes = new double[][]{{311.13, 0.06, 1}, {466.16, 0.06, 1}, {311.13, 0.08, 1}}; break;
            case "roulette": notes = new double[][]{{392.0, 0.04, 2}, {440.0, 0.04, 2}, {523.25, 0.04, 2}, {659.25, 0.05, 2}, {783.99, 0.08, 1}}; break;
            case "quiz_ok": notes = new double[][]{{523.25, 0.06, 0}, {659.25, 0.06, 0}, {1046.5, 0.11, 0}}; break;
            case "jetpack": notes = new double[][]{{165.0, 0.05, 2}, {240.0, 0.055, 1}, {350.0, 0.065, 2}, {490.0, 0.09, 0}}; break;
            case "pickup": notes = new double[][]{{440.0, 0.05, 2}, {587.33, 0.06, 2}, {783.99, 0.09, 0}}; break;
            case "stow": notes = new double[][]{{659.25, 0.05, 2}, {523.25, 0.06, 2}, {392.0, 0.09, 0}}; break;
            case "coin": notes = new double[][]{{987.77, 0.055, 1}, {1318.51, 0.11, 1}}; break;
            case "news": notes = new double[][]{{523.25, 0.05, 0}, {659.25, 0.05, 0}, {783.99, 0.07, 0}, {659.25, 0.08, 0}}; break;
            case "weather": notes = new double[][]{{392.0, 0.07, 0}, {493.88, 0.07, 0}, {587.33, 0.11, 0}}; break;
            case "chime": notes = new double[][]{{659.25, 0.06, 0}, {880.0, 0.07, 0}, {1046.5, 0.12, 0}}; break;
            default: notes = new double[][]{{660.0, 0.06, 0}}; break;
        }
        return synthesizeNotes(notes, vol);
    }

    static short[] synthesizeNotes(double[][] notes, float vol) {
        int total = 0;
        for (double[] n : notes) total += Math.max(1, (int) (RATE * n[1]));
        short[] pcm = new short[total];
        int pos = 0;
        for (double[] n : notes) {
            double freq = n[0];
            int count = Math.max(1, (int) (RATE * n[1]));
            int wave = (int) n[2];
            for (int i = 0; i < count && pos < total; i++, pos++) {
                double t = i / (double) RATE;
                double env = Math.min(1.0, i / (RATE * 0.006)) * Math.min(1.0, (count - i) / (RATE * 0.015));
                double phase = (freq * t) % 1.0;
                double s = wave == 1 ? (phase < 0.5 ? 1.0 : -1.0)
                        : wave == 2 ? (4.0 * Math.abs(phase - 0.5) - 1.0)
                        : Math.sin(2.0 * Math.PI * freq * t);
                pcm[pos] = (short) Math.max(-32767, Math.min(32767, (int) (s * env * vol * 28000)));
            }
        }
        return pcm;
    }

    static void playNotes(Context c, double[][] notes) {
        if (c == null || !isEnabled(c) || notes == null || notes.length == 0) return;
        float vol = volume(c);
        if (vol <= 0.01f) return;
        EXEC.execute(() -> {
            AudioTrack track = null;
            try {
                short[] pcm = synthesizeNotes(notes, vol);
                int bytes = pcm.length * 2;
                track = new AudioTrack.Builder()
                        .setAudioAttributes(new AudioAttributes.Builder()
                                .setUsage(AudioAttributes.USAGE_ASSISTANCE_SONIFICATION)
                                .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                                .build())
                        .setAudioFormat(new AudioFormat.Builder()
                                .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                                .setSampleRate(RATE)
                                .setChannelMask(AudioFormat.CHANNEL_OUT_MONO)
                                .build())
                        .setBufferSizeInBytes(bytes)
                        .setTransferMode(AudioTrack.MODE_STATIC)
                        .build();
                track.write(pcm, 0, pcm.length);
                track.play();
                Thread.sleep(Math.min(1800, (pcm.length * 1000L / RATE) + 60));
            } catch (Throwable ignored) {
            } finally {
                if (track != null) {
                    try { track.stop(); } catch (Throwable ignored) {}
                    try { track.release(); } catch (Throwable ignored) {}
                }
            }
        });
    }

    static void play(Context c, String kind) {
        if (c == null || !isEnabled(c)) return;
        float vol = volume(c);
        if (vol <= 0.01f) return;
        EXEC.execute(() -> {
            AudioTrack track = null;
            try {
                short[] pcm = synthesize(kind, vol);
                int bytes = pcm.length * 2;
                track = new AudioTrack.Builder()
                        .setAudioAttributes(new AudioAttributes.Builder()
                                .setUsage(AudioAttributes.USAGE_ASSISTANCE_SONIFICATION)
                                .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                                .build())
                        .setAudioFormat(new AudioFormat.Builder()
                                .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                                .setSampleRate(RATE)
                                .setChannelMask(AudioFormat.CHANNEL_OUT_MONO)
                                .build())
                        .setBufferSizeInBytes(bytes)
                        .setTransferMode(AudioTrack.MODE_STATIC)
                        .build();
                track.write(pcm, 0, pcm.length);
                track.play();
                Thread.sleep(Math.min(700, (pcm.length * 1000L / RATE) + 40));
            } catch (Throwable ignored) {
            } finally {
                if (track != null) {
                    try { track.stop(); } catch (Throwable ignored) {}
                    try { track.release(); } catch (Throwable ignored) {}
                }
            }
        });
    }
}
