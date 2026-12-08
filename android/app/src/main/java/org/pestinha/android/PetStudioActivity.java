package org.pestinha.android;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.os.*;
import android.widget.*;
import org.json.*;
import java.io.File;
import java.util.*;

public class PetStudioActivity extends Activity {
    private final Handler ui = new Handler(Looper.getMainLooper());
    private LinearLayout listBox;
    private EditText nameInput, descInput, frameInput, eyeInput, phrasesInput;
    private SeekBar curiousBar, playfulBar, calmBar;
    private Spinner accSpinner;

    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        ScrollView scroll = new ScrollView(this);
        LinearLayout root = Design.column(this);
        root.setPadding(Design.dp(this, 20), Design.dp(this, 24), Design.dp(this, 20), Design.dp(this, 36));
        scroll.addView(root);

        Design.label(root, "PET STUDIO • CRIADOR DE PERSONAGENS");
        root.addView(Design.text(this, "Crie pets ilimitados", 26, Design.TEXT));
        root.addView(Design.text(this, "Cada personagem criado ganha semente neural própria, memória isolada, aparência e frases.", 14, Design.MUTED));

        LinearLayout form = Design.card(this, root);
        Design.label(form, "NOVO PERSONAGEM");
        nameInput = field(form, "Nome (ex.: Pipoca, Astro, CyberCat)");
        descInput = field(form, "Descrição curta da personalidade");
        frameInput = field(form, "Cor da moldura (#4fc3f7)");
        frameInput.setText("#4fc3f7");
        eyeInput = field(form, "Cor dos olhos (#80deea)");
        eyeInput.setText("#80deea");

        form.addView(Design.text(this, "Acessório inicial:", 13, Design.MUTED));
        accSpinner = new Spinner(this);
        ArrayList<String> accLabels = new ArrayList<>();
        accLabels.add("Sem acessório");
        for (String a : Characters.ALL_ACCESSORIES) accLabels.add(Characters.accessoryLabel(a));
        accSpinner.setAdapter(new ArrayAdapter<>(this, android.R.layout.simple_spinner_dropdown_item, accLabels));
        form.addView(accSpinner);

        curiousBar = slider(form, "Curiosidade", 120);
        playfulBar = slider(form, "Brincadeira", 115);
        calmBar = slider(form, "Calma no carinho", 125);

        phrasesInput = field(form, "Frases do pet (uma por linha)");
        phrasesInput.setMinLines(3);

        Design.button(form, "Criar personagem (+40 XP)", "primary", this::createPet);

        LinearLayout listCard = Design.card(this, root);
        Design.label(listCard, "SEUS PETS PERSONALIZADOS");
        listBox = Design.column(this);
        listCard.addView(listBox);

        setContentView(scroll);
        Design.install(this, scroll);
        refreshList();
    }

    private EditText field(LinearLayout parent, String hint) {
        EditText e = new EditText(this);
        e.setHint(hint);
        parent.addView(e);
        return e;
    }

    private SeekBar slider(LinearLayout parent, String label, int def) {
        TextView tv = Design.text(this, label + ": " + String.format(Locale.ROOT, "%.2fx", def / 100.0), 13, Design.TEXT);
        parent.addView(tv);
        SeekBar bar = new SeekBar(this);
        bar.setMax(150);
        bar.setProgress(def - 50);
        bar.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            public void onStartTrackingTouch(SeekBar s) {}
            public void onStopTrackingTouch(SeekBar s) {}
            public void onProgressChanged(SeekBar s, int v, boolean u) {
                tv.setText(label + ": " + String.format(Locale.ROOT, "%.2fx", (v + 50) / 100.0));
            }
        });
        parent.addView(bar);
        return bar;
    }

    private void createPet() {
        String nome = nameInput.getText().toString().trim();
        if (nome.isEmpty()) {
            Toast.makeText(this, "Informe um nome para o personagem.", Toast.LENGTH_SHORT).show();
            return;
        }
        try {
            JSONObject payload = new JSONObject();
            payload.put("nome", nome);
            payload.put("descricao", descInput.getText().toString().trim());
            JSONObject cores = new JSONObject();
            cores.put("moldura", frameInput.getText().toString().trim());
            cores.put("olho", eyeInput.getText().toString().trim());
            payload.put("cores", cores);
            JSONArray accs = new JSONArray();
            int sel = accSpinner.getSelectedItemPosition();
            if (sel > 0 && sel - 1 < Characters.ALL_ACCESSORIES.length) {
                accs.put(Characters.ALL_ACCESSORIES[sel - 1]);
            }
            payload.put("acessorios", accs);
            JSONObject temp = new JSONObject();
            temp.put("CURIOUS", (curiousBar.getProgress() + 50) / 100.0);
            temp.put("PLAYFUL", (playfulBar.getProgress() + 50) / 100.0);
            temp.put("CARESS->CALM", (calmBar.getProgress() + 50) / 100.0);
            payload.put("temperamento", temp);
            JSONArray phrases = new JSONArray();
            for (String ln : phrasesInput.getText().toString().split("\n")) {
                if (!ln.trim().isEmpty()) phrases.put(ln.trim());
            }
            payload.put("frases", phrases);

            String rawPayload = payload.toString();
            File dir = Characters.customDir(this);
            File memDir = MemoryActivity.directory(this);
            new Thread(() -> {
                try {
                    String res = PythonBridge.module(this).callAttr("create_custom_pet", dir.getAbsolutePath(), rawPayload).toString();
                    Characters.invalidateCache();
                    JSONObject obj = new JSONObject(res);
                    PythonBridge.module(this).callAttr("progression_event", memDir.getAbsolutePath(), "pet_created", nome);
                    if (PetService.running) {
                        startService(new Intent(this, PetService.class).setAction("plus:pet_created"));
                    }
                    ui.post(() -> {
                        SoundEngine.play(this, "achievement");
                        nameInput.setText("");
                        descInput.setText("");
                        phrasesInput.setText("");
                        Toast.makeText(this, "Personagem " + obj.optString("id") + " criado!", Toast.LENGTH_LONG).show();
                        refreshList();
                    });
                } catch (Exception e) {
                    ui.post(() -> Toast.makeText(this, "Erro: " + e.getMessage(), Toast.LENGTH_LONG).show());
                }
            }).start();
        } catch (Exception e) {
            Toast.makeText(this, "Erro: " + e.getMessage(), Toast.LENGTH_LONG).show();
        }
    }

    private void refreshList() {
        listBox.removeAllViews();
        List<String> ids = Characters.allIds(this);
        int count = 0;
        for (String pid : ids) {
            if (Characters.isBuiltin(pid)) continue;
            count++;
            String label = Characters.name(this, pid) + " (" + pid + ")";
            Design.button(listBox, label + " • Excluir", "secondary", () ->
                    new AlertDialog.Builder(this)
                            .setTitle("Excluir " + label + "?")
                            .setMessage("Remove o personagem personalizado da lista.")
                            .setNegativeButton("Cancelar", null)
                            .setPositiveButton("Excluir", (d, w) -> {
                                File f = new File(Characters.customDir(this), pid + ".json");
                                f.delete();
                                Characters.invalidateCache();
                                refreshList();
                            }).show());
        }
        if (count == 0) {
            listBox.addView(Design.text(this, "Nenhum personagem personalizado ainda. Crie o primeiro acima!", 14, Design.MUTED));
        }
    }
}
