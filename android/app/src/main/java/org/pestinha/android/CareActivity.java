package org.pestinha.android;

import android.app.*;
import android.content.*;
import android.os.*;
import android.widget.*;
import org.json.*;
import java.io.File;
import java.util.*;

public class CareActivity extends Activity {
    private AlertDialog colorDialog;
    private TextView state;
    private final Handler ui = new Handler(Looper.getMainLooper());
    private final Runnable refresh = new Runnable() { public void run() { render(); ui.postDelayed(this, 1500); } };
    private String id() { return MemoryActivity.petId(this); }
    private void toast(String s) { Toast.makeText(this, s, Toast.LENGTH_LONG).show(); }

    private JSONObject care() {
        try {
            String raw = PetService.running ? PetService.liveSnapshot : "";
            if (raw.isEmpty()) {
                File f = new File(MemoryActivity.directory(this), "android.json");
                if (f.isFile()) return new JSONObject(MemoryActivity.read(f)).optJSONObject("care");
            } else return new JSONObject(raw).optJSONObject("care");
        } catch (Exception ignored) {}
        return null;
    }

    private Set<String> unlockedAccessories() {
        HashSet<String> set = new HashSet<>(Arrays.asList("oculos", "gravata", "elmo_viking", "laco", "barba", "faixa", "jetpack"));
        try {
            File pf = new File(MemoryActivity.directory(this), "progression.json");
            if (pf.isFile()) {
                JSONArray arr = new JSONObject(MemoryActivity.read(pf)).optJSONArray("unlocked_accessories");
                if (arr != null) for (int i = 0; i < arr.length(); i++) set.add(arr.optString(i));
            }
        } catch (Exception ignored) {}
        return set;
    }

    private void act(String action) {
        if (!PetService.running) { toast("Solte o pet primeiro para cuidar dele."); return; }
        SoundEngine.play(this, "care");
        startService(new Intent(this, PetService.class).setAction("care:" + action));
    }

    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        ScrollView scroll = new ScrollView(this);
        LinearLayout l = Design.column(this);
        l.setPadding(Design.dp(this, 20), Design.dp(this, 24), Design.dp(this, 20), Design.dp(this, 32));
        scroll.addView(l);
        Design.label(l, "CUIDADOS E GUARDA-ROUPA EM CAMADAS");
        state = Design.text(this, "", 20, Design.TEXT);
        l.addView(state);

        LinearLayout careBox = Design.fold(this, l, "care", "Cuidados", "Lanche, descanso e conforto", !"appearance".equals(getIntent().getStringExtra("section")));
        Design.button(careBox, "Servir lanche", "primary", () -> act("feed"));
        Design.button(careBox, "Cuidar / descansar", "secondary", () -> act("treat"));
        Design.button(careBox, "Cobertor • aliviar frio", "secondary", () -> act("warm"));
        Design.button(careBox, "Sombra • aliviar calor", "secondary", () -> act("cool"));
        Design.button(careBox, "Clima simulado", "secondary", () -> new AlertDialog.Builder(this)
                .setTitle("Clima de brincadeira")
                .setItems(new String[]{"Ameno", "Frio", "Calor"}, (d, n) -> act(new String[]{"mild", "cold", "hot"}[n])).show());

        LinearLayout appearanceBox = Design.fold(this, l, "appearance", "Personalização em camadas", "Cores e múltiplos acessórios combináveis", "appearance".equals(getIntent().getStringExtra("section")));
        if ("appearance".equals(getIntent().getStringExtra("section"))) Design.reveal(appearanceBox);
        Design.button(appearanceBox, "Cor da moldura", "secondary", () -> color("moldura"));
        Design.button(appearanceBox, "Cor dos olhos", "secondary", () -> color("olho"));
        Design.button(appearanceBox, "Combinar acessórios (camadas)", "primary", this::openLayeredPicker);

        SharedPreferences apPrefs = getSharedPreferences("appearance_" + id(), 0);
        CheckBox keepHd = new CheckBox(this);
        keepHd.setText("Manter arte HD de base por baixo das camadas");
        keepHd.setChecked(apPrefs.getBoolean("keep_hd", true));
        keepHd.setOnCheckedChangeListener((b, on) -> { apPrefs.edit().putBoolean("keep_hd", on).apply(); appearanceChanged(); });
        appearanceBox.addView(keepHd);

        Design.button(appearanceBox, "Restaurar visual original", "secondary", () -> {
            getSharedPreferences("appearance_" + id(), 0).edit().clear().apply();
            appearanceChanged();
        });

        LinearLayout suggestions = Design.fold(this, l, "suggestions", "Sugestões locais", "Cuidados sugeridos por regras, sem LLM", false);
        CheckBox consent = new CheckBox(this);
        consent.setText("Ativar sugestões por regras locais");
        consent.setChecked(getSharedPreferences("local-functions", 0).getBoolean("enabled", false));
        consent.setOnCheckedChangeListener((b, on) -> getSharedPreferences("local-functions", 0).edit().putBoolean("enabled", on).apply());
        suggestions.addView(consent);
        Design.button(suggestions, "Sugerir cuidado", "secondary", () -> {
            try {
                JSONObject data = care();
                if (data == null) { toast("Solte o pet para gerar seu estado."); return; }
                LocalFunctions.Suggestion s = LocalFunctions.request(new LocalFunctions.Rules(), data, consent.isChecked());
                new AlertDialog.Builder(this).setTitle("Sugestão local • regras").setMessage(s.text).setPositiveButton("Entendi", null).show();
            } catch (Exception e) { toast(e.getMessage()); }
        });

        l.addView(Design.text(this, "Fome, saúde e clima são fictícios. Combine quantos acessórios desbloqueados quiser!", 14, Design.MUTED));
        setContentView(scroll);
        Design.install(this, scroll);
        render();
    }

    private void openLayeredPicker() {
        Set<String> unlocked = unlockedAccessories();
        JSONObject current = new JSONObject();
        try {
            JSONObject ap = Characters.appearance(this, id());
            if (ap.has("acessorios")) current = ap.getJSONObject("acessorios");
        } catch (Exception ignored) {}

        String[] keys = Characters.ALL_ACCESSORIES;
        String[] labels = new String[keys.length];
        boolean[] checked = new boolean[keys.length];
        for (int i = 0; i < keys.length; i++) {
            boolean ok = unlocked.contains(keys[i]);
            labels[i] = (ok ? "" : "🔒 ") + Characters.accessoryLabel(keys[i]);
            checked[i] = ok && current.has(keys[i]);
        }

        new AlertDialog.Builder(this)
                .setTitle("Acessórios combináveis")
                .setMultiChoiceItems(labels, checked, (d, which, isChecked) -> {
                    if (isChecked && !unlocked.contains(keys[which])) {
                        checked[which] = false;
                        ((AlertDialog) d).getListView().setItemChecked(which, false);
                        toast("Desbloqueie '" + Characters.accessoryLabel(keys[which]) + "' em XP & Conquistas!");
                    } else {
                        checked[which] = isChecked;
                    }
                })
                .setNegativeButton("Cancelar", null)
                .setPositiveButton("Aplicar camadas", (d, w) -> {
                    try {
                        JSONObject layers = new JSONObject();
                        int count = 0;
                        for (int i = 0; i < keys.length; i++) {
                            if (checked[i] && unlocked.contains(keys[i])) {
                                layers.put(keys[i], Characters.defaultAccessoryColor(keys[i]));
                                count++;
                            }
                        }
                        getSharedPreferences("appearance_" + id(), 0).edit()
                                .putString("layers_json", layers.toString())
                                .remove("item")
                                .apply();
                        if (count >= 2 && PetService.running) {
                            startService(new Intent(this, PetService.class).setAction("plus:layered_style"));
                        }
                        appearanceChanged();
                    } catch (Exception e) {
                        toast("Erro ao salvar camadas: " + e.getMessage());
                    }
                }).show();
    }

    private void appearanceChanged() {
        if (PetService.running) startService(new Intent(this, PetService.class).setAction("appearance"));
        toast("Visual salvo para " + Characters.name(this, id()));
    }

    private void color(String key) {
        try {
            colorDialog = ColorPickerDialog.show(this, Characters.appearance(this, id()), key, value -> {
                getSharedPreferences("appearance_" + id(), 0).edit().putString(key, value).apply();
                appearanceChanged();
            });
        } catch (Exception error) {
            toast("Não foi possível abrir o seletor: " + error.getMessage());
        }
    }

    @Override protected void onDestroy() { if (colorDialog != null) colorDialog.dismiss(); super.onDestroy(); }

    private void render() {
        JSONObject c = care();
        state.setText(Characters.name(this, id()) + (c == null ? "\nSolte o pet para iniciar os cuidados."
                : "\nFome: " + Math.round(c.optDouble("hunger") * 100) + "%"
                + "\nSaúde: " + Math.round((1 - c.optDouble("illness")) * 100) + "%"
                + "\nConforto térmico: " + (c.optDouble("temperature") < -.3 ? "frio" : c.optDouble("temperature") > .3 ? "calor" : "confortável")));
    }

    @Override protected void onResume() { super.onResume(); ui.post(refresh); }
    @Override protected void onPause() { ui.removeCallbacks(refresh); super.onPause(); }
}
