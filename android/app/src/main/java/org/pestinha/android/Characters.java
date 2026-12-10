package org.pestinha.android;

import android.content.Context;
import android.content.SharedPreferences;
import android.os.Build;
import android.provider.Settings;
import org.json.JSONObject;
import java.io.File;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Iterator;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

final class Characters {
    private static final String[] BUILTIN_IDS = {"bryan", "jorge", "mimir", "luna", "lula", "palacio", "lupy", "dokkie", "delphy", "luke"};
    private static final Set<String> GENERIC_OWNER_NAMES = new HashSet<>(Arrays.asList(
            "android", "user", "usuario", "owner", "admin", "administrator", "administrador",
            "guest", "convidado", "default", "pixel", "galaxy", "samsung", "xiaomi", "redmi",
            "poco", "motorola", "moto", "phone", "celular", "tablet", "device", "dispositivo"
    ));
    private static volatile List<String> cachedAllIds = null;
    private static final Map<String, String> cachedDefStrings = new HashMap<>();

    static void invalidateCache() {
        cachedAllIds = null;
        synchronized (cachedDefStrings) {
            cachedDefStrings.clear();
        }
    }

    static final String[] ALL_ACCESSORIES = {
        "oculos", "gravata", "elmo_viking", "laco", "barba", "faixa",
        "coroa", "fone_gamer", "chapeu_mago", "oculos_escuros", "aura_neon",
        "cartola", "capa", "bigode", "pirata", "asas", "jetpack",
        "halo_sinaptico", "oculos_neural",
        "coroa_quantica", "asas_fotonicas", "visor_holografico",
        "colar_runico", "aura_singularidade", "antena_cosmica",
        "colar_pizza", "juba_neon", "coleira_goodboy", "chapeu_chef", "chifres_dragao"
    };

    static File customDir(Context c) {
        return new File(c.getFilesDir(), "custom_pets");
    }

    static boolean isBuiltin(String id) {
        for (String b : BUILTIN_IDS) if (b.equals(id)) return true;
        return false;
    }

    static boolean validId(String id) {
        return id != null && id.matches("^[a-z0-9][a-z0-9_-]{0,39}$");
    }

    static List<String> allIds(Context c) {
        List<String> snap = cachedAllIds;
        if (snap != null && c != null) return new ArrayList<>(snap);
        ArrayList<String> out = new ArrayList<>(Arrays.asList(BUILTIN_IDS));
        if (c != null) {
            File dir = customDir(c);
            File[] files = dir.isDirectory() ? dir.listFiles((d, name) -> name.endsWith(".json")) : null;
            if (files != null) {
                ArrayList<String> extra = new ArrayList<>();
                for (File f : files) {
                    String pid = f.getName().substring(0, f.getName().length() - 5);
                    if (validId(pid) && !isBuiltin(pid)) extra.add(pid);
                }
                Collections.sort(extra);
                out.addAll(extra);
            }
            cachedAllIds = Collections.unmodifiableList(new ArrayList<>(out));
        }
        return out;
    }

    static String id(int index) {
        return index >= 0 && index < BUILTIN_IDS.length ? BUILTIN_IDS[index] : BUILTIN_IDS[0];
    }

    static String id(Context c, int index) {
        List<String> ids = allIds(c);
        return index >= 0 && index < ids.size() ? ids.get(index) : ids.get(0);
    }

    static int index(String id) {
        for (int i = 0; i < BUILTIN_IDS.length; i++) if (BUILTIN_IDS[i].equals(id)) return i;
        return 0;
    }

    static int index(Context c, String id) {
        List<String> ids = allIds(c);
        for (int i = 0; i < ids.size(); i++) if (ids.get(i).equals(id)) return i;
        return 0;
    }

    static String normalize(String id) {
        return BUILTIN_IDS[index(id)];
    }

    static String normalize(Context c, String id) {
        if (validId(id)) {
            if (isBuiltin(id)) return id;
            if (c != null && new File(customDir(c), id + ".json").isFile()) return id;
        }
        return BUILTIN_IDS[0];
    }

    static JSONObject definition(Context context, String id) throws Exception {
        String norm = normalize(context, id);
        synchronized (cachedDefStrings) {
            String cached = cachedDefStrings.get(norm);
            if (cached != null) return new JSONObject(cached);
        }
        String raw;
        if (!isBuiltin(norm)) {
            File custom = new File(customDir(context), norm + ".json");
            if (custom.isFile()) {
                raw = MemoryActivity.read(custom);
                synchronized (cachedDefStrings) { cachedDefStrings.put(norm, raw); }
                return new JSONObject(raw);
            }
        }
        try (InputStream in = context.getAssets().open("pets/" + normalize(norm) + ".json")) {
            raw = MemoryActivity.read(in);
        }
        synchronized (cachedDefStrings) { cachedDefStrings.put(norm, raw); }
        return new JSONObject(raw);
    }

    static String defaultAccessoryColor(String aid) {
        switch (aid) {
            case "laco": return "#e76caa";
            case "elmo_viking": return "#77929c";
            case "oculos": return "#b3dce1";
            case "gravata": return "#b3261e";
            case "barba": return "#e8e9e6";
            case "faixa": return "#188b4b";
            case "coroa": return "#ffd54f";
            case "fone_gamer": return "#4fc3f7";
            case "chapeu_mago": return "#7e57c2";
            case "oculos_escuros": return "#263238";
            case "aura_neon": return "#00e5ff";
            case "cartola": return "#26222e";
            case "capa": return "#e53935";
            case "bigode": return "#5d4037";
            case "pirata": return "#1e272e";
            case "asas": return "#80deea";
            case "jetpack": return "#546e7a";
            case "halo_sinaptico": return "#00f5d4";
            case "oculos_neural": return "#7c4dff";
            case "coroa_quantica": return "#00e5ff";
            case "asas_fotonicas": return "#ff6ec7";
            case "visor_holografico": return "#18ffff";
            case "colar_runico": return "#ffd740";
            case "aura_singularidade": return "#b388ff";
            case "antena_cosmica": return "#69f0ae";
            case "colar_pizza": return "#ffb300";
            case "juba_neon": return "#00f0ff";
            case "coleira_goodboy": return "#29b6f6";
            case "chapeu_chef": return "#f5f4ec";
            case "chifres_dragao": return "#d4eefc";
            default: return "#ffffff";
        }
    }

    static String accessoryLabel(String aid) {
        switch (aid) {
            case "oculos": return "Óculos";
            case "gravata": return "Gravata";
            case "elmo_viking": return "Elmo Viking";
            case "laco": return "Laço";
            case "barba": return "Barba";
            case "faixa": return "Faixa";
            case "coroa": return "Coroa Real";
            case "fone_gamer": return "Fone Gamer";
            case "chapeu_mago": return "Chapéu de Mago";
            case "oculos_escuros": return "Óculos Escuros";
            case "aura_neon": return "Aura Neon";
            case "cartola": return "Cartola Mágica";
            case "capa": return "Capa de Super-Herói";
            case "bigode": return "Bigode de Detetive";
            case "pirata": return "Chapéu de Pirata";
            case "asas": return "Asas Pixeladas";
            case "jetpack": return "Jetpack Voador";
            case "halo_sinaptico": return "Halo Sináptico";
            case "oculos_neural": return "Óculos Neural";
            case "coroa_quantica": return "Coroa Quântica";
            case "asas_fotonicas": return "Asas Fotônicas";
            case "visor_holografico": return "Visor Holográfico";
            case "colar_runico": return "Colar Rúnico";
            case "aura_singularidade": return "Aura Singularidade";
            case "antena_cosmica": return "Antena Cósmica";
            case "colar_pizza": return "Colar de Pizza";
            case "juba_neon": return "Juba & Fones Neon";
            case "coleira_goodboy": return "Coleira Good Boy";
            case "chapeu_chef": return "Chapéu de Chef Maker";
            case "chifres_dragao": return "Chifres Angel Dragon";
            default: return aid;
        }
    }

    static JSONObject appearance(Context c, String id) throws Exception {
        String norm = normalize(c, id);
        JSONObject a = new JSONObject("{\"moldura\":\"#63e56f\",\"casca\":\"#101512\",\"tela\":\"#171e19\",\"olho\":\"#3ee877\",\"brilho\":\"#c8ffd8\",\"acessorios\":{}}");
        JSONObject supplied = definition(c, norm).optJSONObject("aparencia");
        if (supplied != null) {
            Iterator<String> keys = supplied.keys();
            while (keys.hasNext()) {
                String key = keys.next();
                a.put(key, supplied.get(key));
            }
        }
        SharedPreferences p = c.getSharedPreferences("appearance_" + norm, 0);
        for (String key : new String[]{"moldura", "olho", "tela", "casca"}) {
            String value = p.getString(key, "");
            if (value.matches("#[0-9a-fA-F]{6}")) a.put(key, value);
        }

        String layersRaw = p.getString("layers_json", "");
        boolean keepHd = p.getBoolean("keep_hd", true);
        if (!layersRaw.isEmpty()) {
            try {
                JSONObject layers = new JSONObject(layersRaw);
                a.put("acessorios", layers);
                a.put("camadas_extras", true);
            } catch (Exception ignored) {}
            a.put("arte", (keepHd && isBuiltin(norm)) ? norm : "bryan");
        } else {
            String item = p.getString("item", "original");
            if (!item.equals("original")) {
                JSONObject items = new JSONObject();
                if (!item.equals("none")) items.put(item, defaultAccessoryColor(item));
                a.put("acessorios", items);
            }
            a.put("arte", (item.equals("original") && isBuiltin(norm)) ? norm : "bryan");
        }
        return a;
    }

    static void saveAppearanceFromJson(Context c, String id, JSONObject ap) {
        if (ap == null) return;
        String norm = normalize(c, id);
        SharedPreferences.Editor ed = c.getSharedPreferences("appearance_" + norm, 0).edit();
        for (String k : new String[]{"moldura", "olho", "tela", "casca"}) {
            String v = ap.optString(k, "");
            if (v.matches("#[0-9a-fA-F]{6}")) ed.putString(k, v);
        }
        JSONObject accs = ap.optJSONObject("acessorios");
        if (accs != null) ed.putString("layers_json", accs.toString());
        ed.apply();
    }

    static String customName(Context context, String id) {
        if (context == null) return "";
        String norm = normalize(context, id);
        String v = context.getSharedPreferences("pet", 0).getString("custom_name_" + norm, "").trim();
        if (!v.isEmpty()) return v;
        try {
            File prefsFile = new File(context.getFilesDir(), "plus_prefs.json");
            if (prefsFile.isFile()) {
                JSONObject obj = new JSONObject(MemoryActivity.read(prefsFile));
                JSONObject names = obj.optJSONObject("custom_names");
                if (names != null) {
                    String mapped = names.optString(norm, "").trim();
                    if (!mapped.isEmpty()) return mapped;
                }
            }
        } catch (Exception ignored) {}
        return "";
    }

    static String setCustomName(Context context, String id, String rawName) {
        String norm = normalize(context, id);
        String clean = rawName == null ? "" : rawName.replaceAll("[\\r\\n\\t]+", " ").trim();
        if (clean.length() > 32) clean = clean.substring(0, 32).trim();
        SharedPreferences.Editor ed = context.getSharedPreferences("pet", 0).edit();
        if (clean.isEmpty()) ed.remove("custom_name_" + norm);
        else ed.putString("custom_name_" + norm, clean);
        ed.apply();
        try {
            File prefsFile = new File(context.getFilesDir(), "plus_prefs.json");
            JSONObject obj = prefsFile.isFile() ? new JSONObject(MemoryActivity.read(prefsFile)) : new JSONObject();
            JSONObject names = obj.optJSONObject("custom_names");
            if (names == null) names = new JSONObject();
            if (clean.isEmpty()) names.remove(norm);
            else names.put(norm, clean);
            obj.put("custom_names", names);
            MemoryActivity.write(prefsFile, obj.toString());
        } catch (Exception ignored) {}
        return name(context, norm);
    }

    static String detectDeviceOwnerName(Context context) {
        if (context == null) return "";
        try {
            String devName = Settings.Global.getString(context.getContentResolver(), Settings.Global.DEVICE_NAME);
            if (devName == null || devName.trim().isEmpty()) {
                devName = Settings.Secure.getString(context.getContentResolver(), "bluetooth_name");
            }
            if (devName != null) {
                String clean = devName.trim();
                String lower = clean.toLowerCase(Locale.ROOT);
                String[] prefixes = {"galaxy de ", "celular de ", "telefone de ", "phone of ", "android de "};
                for (String p : prefixes) {
                    if (lower.startsWith(p) && clean.length() > p.length() + 1) {
                        clean = clean.substring(p.length()).trim();
                        break;
                    }
                }
                int apostrophe = clean.indexOf("'s ");
                if (apostrophe > 1) clean = clean.substring(0, apostrophe).trim();
                String[] parts = clean.split("[\\s._-]+");
                for (String tok : parts) {
                    String t = tok.replaceAll("[^\\p{L}]", "");
                    if (t.length() >= 2 && t.length() <= 20) {
                        String tl = t.toLowerCase(Locale.ROOT);
                        if (!GENERIC_OWNER_NAMES.contains(tl) && !tl.equals(Build.MODEL.toLowerCase(Locale.ROOT))) {
                            return Character.toUpperCase(t.charAt(0)) + t.substring(1).toLowerCase(Locale.ROOT);
                        }
                    }
                }
            }
        } catch (Exception ignored) {}
        return "";
    }

    static String ownerName(Context context) {
        if (context == null) return "";
        String saved = context.getSharedPreferences("pet", 0).getString("owner_name", "").trim();
        if (!saved.isEmpty()) return saved;
        return detectDeviceOwnerName(context);
    }

    static String setOwnerName(Context context, String raw) {
        String clean = raw == null ? "" : raw.replaceAll("[\\r\\n\\t]+", " ").trim();
        if (clean.length() > 32) clean = clean.substring(0, 32).trim();
        SharedPreferences.Editor ed = context.getSharedPreferences("pet", 0).edit();
        if (clean.isEmpty()) ed.remove("owner_name");
        else ed.putString("owner_name", clean);
        ed.apply();
        return ownerName(context);
    }

    static String name(Context context, String id) {
        String custom = customName(context, id);
        if (!custom.isEmpty()) return custom;
        try {
            return definition(context, id).getString("nome");
        } catch (Exception e) {
            String safe = normalize(context, id);
            return Character.toUpperCase(safe.charAt(0)) + safe.substring(1);
        }
    }

    static String speak(Context c, String text) {
        return MemoryActivity.petId(c).equals("lula") ? "Companheiro, veja bem: " + text : text;
    }

    static String[] names(Context context) {
        List<String> ids = allIds(context);
        String[] names = new String[ids.size()];
        for (int i = 0; i < ids.size(); i++) names[i] = name(context, ids.get(i));
        return names;
    }
}
