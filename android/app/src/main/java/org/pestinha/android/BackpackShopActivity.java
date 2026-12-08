package org.pestinha.android;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.widget.CheckBox;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.json.JSONArray;
import org.json.JSONObject;

public class BackpackShopActivity extends Activity {
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private final Handler ui = new Handler(Looper.getMainLooper());
    private TextView lblBalance;
    private LinearLayout backpackBox, shopBox;

    private String memDir() { return MemoryActivity.directory(this).getAbsolutePath(); }

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        ScrollView scroll = new ScrollView(this);
        LinearLayout layout = Design.column(this);
        int pad = Design.dp(this, 20);
        layout.setPadding(pad, Design.dp(this, 24), pad, Design.dp(this, 36));
        scroll.addView(layout);

        Design.label(layout, "MOCHILA AUTÔNOMA & LOJA");
        TextView title = Design.text(this, "Mochila & Pesticoins", 28, Design.TEXT);
        layout.addView(title);
        lblBalance = Design.text(this, "Carregando saldo...", 16, Design.ACCENT);
        lblBalance.setPadding(0, Design.dp(this, 4), 0, Design.dp(this, 10));
        layout.addView(lblBalance);

        LinearLayout prefsCard = Design.card(this, layout);
        CheckBox autoBp = new CheckBox(this);
        autoBp.setText("Mochila Autônoma (pet pega e guarda itens sozinho)");
        autoBp.setChecked(getSharedPreferences("pet", 0).getBoolean("auto_backpack", true));
        autoBp.setOnCheckedChangeListener((b, on) -> {
            getSharedPreferences("pet", 0).edit().putBoolean("auto_backpack", on).apply();
            if (PetService.running) {
                startService(new Intent(this, PetService.class).setAction("auto_backpack:" + (on ? "1" : "0")));
            }
        });
        prefsCard.addView(autoBp);

        Design.label(layout, "ITENS DA MOCHILA");
        backpackBox = Design.column(this);
        layout.addView(backpackBox);

        Design.label(layout, "LOJA DE PESTICOINS");
        shopBox = Design.column(this);
        layout.addView(shopBox);

        setContentView(scroll);
        Design.install(this, scroll);
        reload();
    }

    private void reload() {
        worker.execute(() -> {
            try {
                String invRaw = PythonBridge.module(this).callAttr("inventory_api", memDir(), "status", "{}").toString();
                String shopRaw = PythonBridge.module(this).callAttr("shop_api", memDir(), "status", "{}").toString();
                JSONObject inv = new JSONObject(invRaw);
                JSONObject shop = new JSONObject(shopRaw);
                ui.post(() -> { if (!isDestroyed()) render(inv, shop); });
            } catch (Exception err) {
                ui.post(() -> { if (!isDestroyed()) lblBalance.setText("Erro ao carregar: " + err.getMessage()); });
            }
        });
    }

    private void render(JSONObject inv, JSONObject shop) {
        lblBalance.setText("Saldo: " + shop.optInt("coins", 0) + " Pesticoins  ·  Petiscos: " + shop.optInt("treats_stock", 0) + "  ·  Tema: " + shop.optString("notebook_theme", "classic"));
        backpackBox.removeAllViews();
        JSONArray items = inv.optJSONArray("items");
        if (items != null) {
            for (int i = 0; i < items.length(); i++) {
                JSONObject row = items.optJSONObject(i);
                if (row == null) continue;
                String id = row.optString("id");
                String nome = row.optString("nome");
                boolean owned = row.optBoolean("owned");
                boolean out = row.optBoolean("out");
                boolean locked = row.optBoolean("locked");
                LinearLayout card = Design.card(this, backpackBox);
                card.addView(Design.text(this, nome + (locked ? " [Travado]" : ""), 17, Design.TEXT));
                card.addView(Design.text(this, (!owned ? "Bloqueado (compre na loja abaixo)" : (out ? "Na tela agora" : "Guardado na mochila")) + " — " + row.optString("descricao", ""), 12, Design.MUTED));
                if (owned) {
                    String btnTxt = "treat".equals(id) ? "Jogar Petisco na Tela" : (out ? "Guardar na Mochila" : "Pegar da Mochila");
                    Design.iconButton(card, row.optString("icone", "backpack"), btnTxt, out ? "secondary" : "primary", () -> toggleItem(id, out));
                    Design.iconButton(card, "lock", locked ? "Destravar (permitir pet mexer)" : "Travar (impedir pet mexer)", "secondary", () -> setLock(id, !locked));
                }
            }
        }
        shopBox.removeAllViews();
        String curTheme = shop.optString("notebook_theme", "classic");
        if (!"classic".equals(curTheme)) {
            LinearLayout classicCard = Design.card(this, shopBox);
            classicCard.addView(Design.text(this, "Tema Notebook: Clássico Grafite (Gratuito)", 15, Design.TEXT));
            Design.iconButton(classicCard, "work", "Restaurar Tema Clássico", "secondary", () -> equipTheme("classic"));
        }
        JSONArray catalog = shop.optJSONArray("catalog");
        if (catalog != null) {
            for (int i = 0; i < catalog.length(); i++) {
                JSONObject item = catalog.optJSONObject(i);
                if (item == null) continue;
                String id = item.optString("id");
                String nome = item.optString("nome");
                int preco = item.optInt("preco", 0);
                boolean owned = item.optBoolean("owned");
                boolean equipped = item.optBoolean("equipped");
                boolean repeatable = item.optBoolean("repeatable");
                boolean hasTheme = !item.optString("notebook_theme", "").isEmpty();
                LinearLayout card = Design.card(this, shopBox);
                card.addView(Design.text(this, nome + " · " + preco + " Pesticoins", 16, Design.TEXT));
                card.addView(Design.text(this, item.optString("descricao", ""), 12, Design.MUTED));
                String label = equipped ? "Equipado ✓"
                        : (owned && hasTheme) ? "Aplicar Tema"
                        : (owned && !repeatable) ? "Comprado ✓"
                        : "Comprar (" + preco + " Pesticoins)";
                Design.iconButton(card, item.optString("icone", "shop"), label, (owned && !repeatable && !hasTheme) ? "secondary" : "primary", () -> buyItem(id));
            }
        }
        Design.styleTree(backpackBox);
        Design.styleTree(shopBox);
    }

    private void toggleItem(String id, boolean currentlyOut) {
        String action = (!currentlyOut || "treat".equals(id)) ? "take" : "stow";
        worker.execute(() -> {
            try {
                String raw = PythonBridge.module(this)
                        .callAttr("inventory_api", memDir(), action, new JSONObject().put("item", id).toString()).toString();
                JSONObject res = new JSONObject(raw);
                ui.post(() -> {
                    if (isDestroyed()) return;
                    Toast.makeText(this, res.optString("message", ""), Toast.LENGTH_SHORT).show();
                    if (res.optBoolean("ok")) {
                        SoundEngine.play(this, "take".equals(action) ? "pickup" : "stow");
                        if (PetService.running) {
                            startService(new Intent(this, PetService.class).setAction("take".equals(action) ? "backpack_take" : "backpack_stow").putExtra("item", id));
                        }
                    }
                    reload();
                });
            } catch (Exception err) {
                ui.post(() -> { if (!isDestroyed()) Toast.makeText(this, err.getMessage(), Toast.LENGTH_SHORT).show(); });
            }
        });
    }

    private void setLock(String id, boolean locked) {
        worker.execute(() -> {
            try {
                PythonBridge.module(this)
                        .callAttr("inventory_api", memDir(), "lock", new JSONObject().put("item", id).put("locked", locked).toString());
                ui.post(() -> { if (!isDestroyed()) reload(); });
            } catch (Exception ignored) {}
        });
    }

    private void equipTheme(String themeId) {
        worker.execute(() -> {
            try {
                String raw = PythonBridge.module(this)
                        .callAttr("shop_api", memDir(), "equip_theme", new JSONObject().put("theme", themeId).toString()).toString();
                JSONObject res = new JSONObject(raw);
                ui.post(() -> {
                    if (isDestroyed()) return;
                    Toast.makeText(this, res.optString("message", ""), Toast.LENGTH_SHORT).show();
                    if (res.optBoolean("ok") && PetService.running) {
                        startService(new Intent(this, PetService.class).setAction("shop_sync")
                                .putExtra("theme", res.optString("notebook_theme", "classic"))
                                .putExtra("umbrella", res.optBoolean("has_umbrella", false))
                                .putExtra("scarf", res.optBoolean("has_scarf", false))
                                .putExtra("stars", res.optBoolean("has_stars", false)));
                    }
                    reload();
                });
            } catch (Exception err) {
                ui.post(() -> { if (!isDestroyed()) Toast.makeText(this, err.getMessage(), Toast.LENGTH_SHORT).show(); });
            }
        });
    }

    private void buyItem(String id) {
        worker.execute(() -> {
            try {
                String raw = PythonBridge.module(this)
                        .callAttr("shop_api", memDir(), "buy", new JSONObject().put("item", id).toString()).toString();
                JSONObject res = new JSONObject(raw);
                ui.post(() -> {
                    if (isDestroyed()) return;
                    Toast.makeText(this, res.optString("message", ""), Toast.LENGTH_SHORT).show();
                    if (res.optBoolean("ok")) {
                        SoundEngine.play(this, "coin");
                        if (PetService.running) {
                            startService(new Intent(this, PetService.class).setAction("shop_sync")
                                    .putExtra("theme", res.optString("notebook_theme", "classic"))
                                    .putExtra("umbrella", res.optBoolean("has_umbrella", false))
                                    .putExtra("scarf", res.optBoolean("has_scarf", false))
                                    .putExtra("stars", res.optBoolean("has_stars", false)));
                        }
                    }
                    reload();
                });
            } catch (Exception err) {
                ui.post(() -> { if (!isDestroyed()) Toast.makeText(this, err.getMessage(), Toast.LENGTH_SHORT).show(); });
            }
        });
    }

    @Override protected void onDestroy() {
        worker.shutdownNow();
        ui.removeCallbacksAndMessages(null);
        super.onDestroy();
    }
}
