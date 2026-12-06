package org.pestinha.android;

import android.content.Context;
import android.content.SharedPreferences;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;
import java.nio.charset.StandardCharsets;
import java.security.KeyStore;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

final class SecureKeyStore {
    private static final String ANDROID_KEYSTORE = "AndroidKeyStore";
    private static final String KEY_ALIAS = "pestinha_plus_api_key_v1";
    private static final String PREFIX = "ksgcm:";
    private static final int GCM_TAG_BITS = 128;

    private SecureKeyStore() {}

    private static SecretKey getOrCreateKey() throws Exception {
        KeyStore ks = KeyStore.getInstance(ANDROID_KEYSTORE);
        ks.load(null);
        if (ks.containsAlias(KEY_ALIAS)) {
            KeyStore.Entry entry = ks.getEntry(KEY_ALIAS, null);
            if (entry instanceof KeyStore.SecretKeyEntry) {
                return ((KeyStore.SecretKeyEntry) entry).getSecretKey();
            }
        }
        KeyGenerator gen = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, ANDROID_KEYSTORE);
        KeyGenParameterSpec spec = new KeyGenParameterSpec.Builder(
                KEY_ALIAS,
                KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT
        )
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setKeySize(256)
                .build();
        gen.init(spec);
        return gen.generateKey();
    }

    static String encrypt(String plaintext) {
        if (plaintext == null || plaintext.isEmpty()) return "";
        if (plaintext.startsWith(PREFIX)) return plaintext;
        try {
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.ENCRYPT_MODE, getOrCreateKey());
            byte[] iv = cipher.getIV();
            byte[] ct = cipher.doFinal(plaintext.getBytes(StandardCharsets.UTF_8));
            byte[] combined = new byte[iv.length + ct.length];
            System.arraycopy(iv, 0, combined, 0, iv.length);
            System.arraycopy(ct, 0, combined, iv.length, ct.length);
            return PREFIX + Base64.encodeToString(combined, Base64.NO_WRAP);
        } catch (Throwable ignored) {
            return plaintext;
        }
    }

    static String decrypt(String stored) {
        if (stored == null || stored.isEmpty()) return "";
        if (!stored.startsWith(PREFIX)) return stored;
        try {
            byte[] combined = Base64.decode(stored.substring(PREFIX.length()), Base64.NO_WRAP);
            if (combined.length <= 12) return "";
            byte[] iv = new byte[12];
            byte[] ct = new byte[combined.length - 12];
            System.arraycopy(combined, 0, iv, 0, 12);
            System.arraycopy(combined, 12, ct, 0, ct.length);
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.DECRYPT_MODE, getOrCreateKey(), new GCMParameterSpec(GCM_TAG_BITS, iv));
            return new String(cipher.doFinal(ct), StandardCharsets.UTF_8);
        } catch (Throwable ignored) {
            return "";
        }
    }

    static String loadGeminiKey(Context context) {
        SharedPreferences prefs = context.getSharedPreferences("ai_chat", 0);
        String raw = prefs.getString("gemini_api_key", "");
        if (raw == null || raw.isEmpty()) return "";
        if (!raw.startsWith(PREFIX)) {
            String enc = encrypt(raw);
            if (enc.startsWith(PREFIX)) {
                prefs.edit().putString("gemini_api_key", enc).apply();
            }
            return raw;
        }
        return decrypt(raw);
    }

    static void saveGeminiKey(Context context, String plaintext) {
        SharedPreferences prefs = context.getSharedPreferences("ai_chat", 0);
        String clean = plaintext == null ? "" : plaintext.trim();
        prefs.edit().putString("gemini_api_key", clean.isEmpty() ? "" : encrypt(clean)).apply();
    }
}
