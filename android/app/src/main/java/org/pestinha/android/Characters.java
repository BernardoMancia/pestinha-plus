package org.pestinha.android;

import android.content.Context;
import android.content.SharedPreferences;
import org.json.JSONObject;
import java.io.File;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;

final class Characters {
    private static final String[] BUILTIN_IDS = {"bryan", "jorge", "mimir", "luna", "lula"};
    static final String[] ALL_ACCESSORIES = {
        "oculos", "gravata", "elmo_viking", "laco", "barba", "faixa",
        "coroa", "fone_gamer", "chapeu_mago", "oculos_escuros", "aura_neon",
        "cartola", "capa", "bigode", "pirata", "asas", "jetpack"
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
        if (!isBuiltin(norm)) {
            File custom = new File(customDir(context), norm + ".json");
            if (custom.isFile()) return new JSONObject(MemoryActivity.read(custom));
        }
        try (InputStream in = context.getAssets().open("pets/" + normalize(norm) + ".json")) {
            return new JSONObject(MemoryActivity.read(in));
        }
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

    static String name(Context context, String id) {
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
