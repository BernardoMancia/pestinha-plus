package org.pestinha.android;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Color;
import android.os.Handler;
import android.os.Looper;
import java.io.IOException;
import java.io.InputStream;
import java.util.Arrays;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

final class PetArt {
    interface Callback {
        void onLoaded(Bitmap bitmap);
    }

    static final int DEFAULT_TARGET_SIZE = 256;
    private static final int MAX_CACHE_ENTRIES = 8;
    private static final LinkedHashMap<String, Bitmap> cache = new LinkedHashMap<>(MAX_CACHE_ENTRIES, .75f, true);
    private static final HashMap<String, boolean[]> maskCache = new HashMap<>();
    private static ExecutorService loader;
    private static Handler ui;

    private static synchronized ExecutorService getLoader() {
        if (loader == null) {
            loader = Executors.newSingleThreadExecutor();
        }
        return loader;
    }

    private static synchronized Handler getUi() {
        if (ui == null) {
            try {
                Looper main = Looper.getMainLooper();
                if (main != null) ui = new Handler(main);
            } catch (RuntimeException ignored) {
                ui = null;
            }
        }
        return ui;
    }

    static int calculateInSampleSize(int rawWidth, int rawHeight, int reqWidth, int reqHeight) {
        int inSampleSize = 1;
        if (rawHeight > reqHeight || rawWidth > reqWidth) {
            int halfHeight = rawHeight / 2;
            int halfWidth = rawWidth / 2;
            while ((halfHeight / inSampleSize) >= reqHeight && (halfWidth / inSampleSize) >= reqWidth) {
                inSampleSize *= 2;
            }
        }
        return Math.max(1, inSampleSize);
    }

    static synchronized int cacheBytes() {
        int total = 0;
        for (Bitmap bmp : cache.values()) {
            if (bmp != null && !bmp.isRecycled()) {
                total += bmp.getWidth() * bmp.getHeight() * 4;
            }
        }
        return total;
    }

    static synchronized void clearCache() {
        cache.clear();
        maskCache.clear();
    }

    static synchronized Bitmap getCached(String id, int frame) {
        String safeId = id == null ? "bryan" : id;
        return cache.get(safeId + ":" + frame + ":" + DEFAULT_TARGET_SIZE);
    }

    static void loadAsync(Context context, String id, int frame, Callback cb) {
        Bitmap hit = getCached(id, frame);
        if (hit != null) {
            cb.onLoaded(hit);
            return;
        }
        final Context appCtx = context.getApplicationContext() != null ? context.getApplicationContext() : context;
        getLoader().execute(() -> {
            Bitmap bmp = load(appCtx, id, frame, DEFAULT_TARGET_SIZE);
            Handler h = getUi();
            if (h != null) h.post(() -> cb.onLoaded(bmp));
            else cb.onLoaded(bmp);
        });
    }

    static synchronized Bitmap load(Context context, String id, int frame) {
        return load(context, id, frame, DEFAULT_TARGET_SIZE);
    }

    private static String standaloneAssetFor(String id) {
        if ("lula".equals(id)) return "art/presidente-hd.png";
        if ("palacio".equals(id)) return "art/palacio-hd.png";
        if ("lupy".equals(id)) return "art/lupy-hd.png";
        if ("dokkie".equals(id)) return "art/dokkie-hd.png";
        if ("delphy".equals(id)) return "art/delphy-hd.png";
        if ("luke".equals(id)) return "art/luke-hd.png";
        return null;
    }

    private static boolean preservesOriginalPalette(String id) {
        return "palacio".equals(id) || "lupy".equals(id) || "dokkie".equals(id)
                || "delphy".equals(id) || "luke".equals(id);
    }

    static synchronized Bitmap load(Context context, String id, int frame, int targetSize) {
        int size = Math.max(96, Math.min(384, targetSize));
        String safeId = id == null ? "bryan" : id;
        String key = safeId + ":" + frame + ":" + size;
        if (cache.containsKey(key)) return cache.get(key);
        try {
            Bitmap raw;
            String standalone = standaloneAssetFor(safeId);
            if (standalone != null) {
                raw = decodeSampled(context, standalone, size, size);
            } else {
                Bitmap atlas = decodeSampled(context, "art/pets-hd.png", size * 3, size * 2);
                if (atlas == null) return null;
                int index = Characters.index(safeId);
                if (index >= 4) index = 0;
                int cw = Math.max(1, atlas.getWidth() / 3);
                int ch = Math.max(1, atlas.getHeight() / 2);
                raw = Bitmap.createBitmap(atlas, (index % 3) * cw, (index / 3) * ch, cw, ch);
                if (raw != atlas) atlas.recycle();
            }
            if (raw == null) return null;

            Bitmap scaled = scaleDownIfNeeded(raw, size);
            if (scaled != raw) raw.recycle();
            Bitmap image = scaled.isMutable() && scaled.getConfig() == Bitmap.Config.ARGB_8888
                    ? scaled
                    : scaled.copy(Bitmap.Config.ARGB_8888, true);
            if (image != scaled) scaled.recycle();
            if (image == null) return null;

            int w = image.getWidth(), h = image.getHeight();
            int[] pixels = new int[w * h];
            image.getPixels(pixels, 0, w, 0, 0, w, h);
            String maskKey = safeId + ":" + w + "x" + h;
            boolean[] keep = maskCache.get(maskKey);
            if (keep == null || keep.length != pixels.length) {
                keep = computeKeepMask(pixels, w, h);
                if (maskCache.size() > 16) maskCache.clear();
                maskCache.put(maskKey, keep);
            }
            for (int i = 0; i < pixels.length; i++) {
                if (!keep[i]) pixels[i] = 0;
            }
            if (!preservesOriginalPalette(safeId)) {
                float[] target = new float[3], hsv = new float[3];
                Color.colorToHSV(frame, target);
                for (int i = 0; i < pixels.length; i++) {
                    int value = pixels[i];
                    if (Color.alpha(value) < 8) continue;
                    Color.colorToHSV(value, hsv);
                    boolean border = safeId.equals("lula") ? (hsv[0] < 12 || hsv[0] > 345) : (hsv[0] > 75 && hsv[0] < 150);
                    if (border && hsv[1] > .55f) {
                        hsv[0] = target[0];
                        hsv[1] *= target[1];
                        hsv[2] *= .45f + .55f * target[2];
                        pixels[i] = Color.HSVToColor(Color.alpha(value), hsv);
                    }
                }
            }
            image.setPixels(pixels, 0, w, 0, 0, w, h);
            cache.put(key, image);
            while (cache.size() > MAX_CACHE_ENTRIES) {
                cache.remove(cache.keySet().iterator().next());
            }
            return image;
        } catch (IOException | IllegalArgumentException | OutOfMemoryError e) {
            return null;
        }
    }

    private static Bitmap decodeSampled(Context context, String assetPath, int reqW, int reqH) throws IOException {
        BitmapFactory.Options bounds = new BitmapFactory.Options();
        bounds.inJustDecodeBounds = true;
        try (InputStream in = context.getAssets().open(assetPath)) {
            BitmapFactory.decodeStream(in, null, bounds);
        }
        if (bounds.outWidth <= 0 || bounds.outHeight <= 0) return null;
        BitmapFactory.Options opts = new BitmapFactory.Options();
        opts.inSampleSize = calculateInSampleSize(bounds.outWidth, bounds.outHeight, reqW, reqH);
        opts.inPreferredConfig = Bitmap.Config.ARGB_8888;
        try (InputStream in = context.getAssets().open(assetPath)) {
            return BitmapFactory.decodeStream(in, null, opts);
        }
    }

    private static Bitmap scaleDownIfNeeded(Bitmap src, int maxEdge) {
        int w = src.getWidth(), h = src.getHeight();
        int longest = Math.max(w, h);
        if (longest <= maxEdge) return src;
        float ratio = maxEdge / (float) longest;
        int nw = Math.max(1, Math.round(w * ratio));
        int nh = Math.max(1, Math.round(h * ratio));
        return Bitmap.createScaledBitmap(src, nw, nh, true);
    }

    private static boolean[] computeKeepMask(int[] pixels, int w, int h) {
        boolean[] seen = new boolean[pixels.length];
        int[] queue = new int[pixels.length];
        int[] best = new int[0];
        for (int start = 0; start < pixels.length; start++) {
            if (seen[start] || Color.alpha(pixels[start]) < 64) continue;
            int head = 0, tail = 1;
            queue[0] = start;
            seen[start] = true;
            while (head < tail) {
                int at = queue[head++], x = at % w, y = at / w;
                if (x > 0 && !seen[at - 1] && Color.alpha(pixels[at - 1]) >= 64) {
                    seen[at - 1] = true;
                    queue[tail++] = at - 1;
                }
                if (x + 1 < w && !seen[at + 1] && Color.alpha(pixels[at + 1]) >= 64) {
                    seen[at + 1] = true;
                    queue[tail++] = at + 1;
                }
                if (y > 0 && !seen[at - w] && Color.alpha(pixels[at - w]) >= 64) {
                    seen[at - w] = true;
                    queue[tail++] = at - w;
                }
                if (y + 1 < h && !seen[at + w] && Color.alpha(pixels[at + w]) >= 64) {
                    seen[at + w] = true;
                    queue[tail++] = at + w;
                }
            }
            if (tail > best.length) best = Arrays.copyOf(queue, tail);
        }
        boolean[] keep = new boolean[pixels.length];
        for (int at : best) keep[at] = true;
        return keep;
    }
}
