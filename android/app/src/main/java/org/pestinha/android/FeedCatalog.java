package org.pestinha.android;

import android.content.Context;
import org.json.*;
import java.io.InputStream;
import java.util.HashMap;
import java.util.Map;

final class FeedCatalog {
    private static volatile String cachedJson = null;
    private static volatile Map<String, String> cachedNames = null;

    static JSONArray entries(Context c) throws Exception {
        String raw = cachedJson;
        if (raw == null) {
            try (InputStream in = c.getAssets().open("feed-catalog.json")) {
                raw = MemoryActivity.read(in);
                cachedJson = raw;
            }
        }
        return new JSONObject(raw).getJSONArray("feeds");
    }

    static String name(Context c, String url) {
        try {
            Map<String, String> map = cachedNames;
            if (map == null) {
                JSONArray list = entries(c);
                HashMap<String, String> built = new HashMap<>();
                for (int i = 0; i < list.length(); i++) {
                    JSONObject row = list.getJSONObject(i);
                    built.put(row.getString("url"), row.getString("name"));
                }
                cachedNames = built;
                map = built;
            }
            String found = map.get(url);
            if (found != null) return found;
        } catch (Exception ignored) {}
        return url;
    }
}
