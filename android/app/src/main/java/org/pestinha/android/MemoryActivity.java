package org.pestinha.android;

import android.app.*;
import android.content.*;
import android.net.Uri;
import android.os.*;
import android.graphics.Color;
import android.widget.*;
import org.json.*;
import java.io.*;
import java.util.*;

public class MemoryActivity extends Activity {
    static final String[] FILES = {"nervous.json","drives.json","conditioning.json","protest.json","sad_protest.json","preferences.json","episodes.jsonl","castigo.json","android.json","snapshot.json","progression.json","appearance.json","care.json","cognitive_v3.json","inventory.json","shop.json","daily_reports.json"};
    private TextView body,identity,summary;
    private PetView portrait;
    private String inspected,pendingPet;
    private MetricChart needs,motors,habituation,temperament,usage,interactions;
    private File inspectedDirectory(){return new File(getFilesDir(),"memory/"+inspected);}
    private MetricChart chart(LinearLayout parent,String title){LinearLayout card=Design.card(this,parent);Design.label(card,title);MetricChart v=new MetricChart(this);card.addView(v,new LinearLayout.LayoutParams(-1,-2));return v;}
    private void objectChart(MetricChart chart,JSONObject data,double scale,int tint,String suffix){
        if(data==null)data=new JSONObject();ArrayList<String> keys=new ArrayList<>();Iterator<String> it=data.keys();while(it.hasNext())keys.add(it.next());Collections.sort(keys);String[] labels=new String[keys.size()],formatted=new String[keys.size()];double[] values=new double[keys.size()];double max=scale;
        for(int i=0;i<keys.size();i++){String key=keys.get(i);labels[i]=label(key);values[i]=data.optDouble(key);max=Math.max(max,values[i]);formatted[i]=suffix.equals("time")?duration(values[i]):String.format(Locale.ROOT,suffix.equals("%")?"%.0f%%":"%.2f%s",suffix.equals("%")?values[i]*100:values[i],suffix.equals("%")?"":suffix);}
        chart.data(labels,values,formatted,max,tint);
    }
    static String label(String key){switch(key){case "game_start":return "Partidas iniciadas";case "game_hit":return "Rebatidas";case "game_brick":return "Blocos quebrados";case "game_life":return "Vidas perdidas";case "game_win":return "Fases vencidas";case "game_over":return "Fins de jogo";case "awake_seconds":return "Acordado";case "sleep_seconds":return "Dormindo";case "notebook_seconds":return "Caderninho";case "corner_seconds":return "Cantinho";case "CURIOUS":return "Curiosidade";case "caress":return "Carinho";case "tap":return "Cutucadas";case "drag":return "Arrastos";default:return key.replace("_seconds","").replace("context_","Contexto: ").replace("->"," → ");}}
    static String duration(double seconds){long n=Math.max(0,(long)seconds);return n>=3600?String.format(Locale.ROOT,"%dh %02dm",n/3600,n/60%60):String.format(Locale.ROOT,"%dm %02ds",n/60,n%60);}

    private final Handler ui = new Handler(Looper.getMainLooper());
    private final Runnable refresh = new Runnable() { public void run() { render(); ui.postDelayed(this, 1500); } };
    public static String petId(Context c) {
        return Characters.normalize(c, c.getSharedPreferences("pet",0).getString("character","bryan"));
    }
    static File directory(Context c) { return new File(c.getFilesDir(), "memory/"+petId(c)); }
    static JSONObject collectRoutineJson(Context c) {
        JSONObject r = new JSONObject();
        try {
            r.put("tasks_raw", c.getSharedPreferences("tasks", 0).getString("items", "[]"));
            r.put("hydration_cups", c.getSharedPreferences("hydration", 0).getInt("cups", 0));
            JSONObject arcade = new JSONObject();
            for (Map.Entry<String, ?> e : c.getSharedPreferences("arcade", 0).getAll().entrySet()) {
                if (e.getValue() instanceof Number) arcade.put(e.getKey(), ((Number) e.getValue()).intValue());
            }
            r.put("arcade_records", arcade);
        } catch (Exception ignored) {}
        return r;
    }
    static void applyRoutineJson(Context c, JSONObject r) {
        if (r == null) return;
        try {
            if (r.has("tasks_raw")) c.getSharedPreferences("tasks", 0).edit().putString("items", r.optString("tasks_raw", "[]")).apply();
            if (r.has("hydration_cups")) c.getSharedPreferences("hydration", 0).edit().putInt("cups", r.optInt("hydration_cups", 0)).apply();
            JSONObject arcade = r.optJSONObject("arcade_records");
            if (arcade != null) {
                SharedPreferences.Editor ed = c.getSharedPreferences("arcade", 0).edit();
                Iterator<String> it = arcade.keys();
                while (it.hasNext()) { String k = it.next(); ed.putInt(k, arcade.optInt(k, 0)); }
                ed.apply();
            }
        } catch (Exception ignored) {}
    }
    static String read(InputStream in) throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream(); byte[] b=new byte[8192]; int n;
        while ((n=in.read(b))!=-1) { out.write(b,0,n); if(out.size()>4_000_000) throw new IOException("Arquivo maior que 4 MB"); }
        return out.toString("UTF-8");
    }
    static String read(File file) throws IOException { try(InputStream in=new FileInputStream(file)) { return read(in); } }
    static void write(File f,String s) throws IOException {
        try(OutputStream out=new FileOutputStream(f)) { out.write(s.getBytes(java.nio.charset.StandardCharsets.UTF_8)); }
    }
    static void backup(Context c, Uri uri) throws Exception {backupFor(c,uri,petId(c));}
    static void backupFor(Context c,Uri uri,String id) throws Exception {
        String norm = Characters.normalize(c, id);
        JSONObject root=new JSONObject(), entries=new JSONObject();
        root.put("format","pestinha-plus"); root.put("version",2); root.put("origin","android");
        root.put("scope","full"); root.put("pet_id",norm); root.put("pet",norm);
        root.put("custom_name", Characters.customName(c, norm));
        root.put("exported_at",System.currentTimeMillis());
        File memDir = new File(c.getFilesDir(),"memory/"+norm);
        for(String name:FILES) { File f=new File(memDir,name); if(f.isFile()) entries.put(name,read(f)); }
        root.put("brain_files",entries);
        root.put("files",entries);
        try { root.put("pet_definition", Characters.definition(c, norm)); } catch (Exception ignored) {}
        try { root.put("appearance", Characters.appearance(c, norm)); } catch (Exception ignored) {}
        root.put("routine", collectRoutineJson(c));
        JSONObject customPets = new JSONObject();
        for (String cid : Characters.allIds(c)) {
            if (!Characters.isBuiltin(cid)) {
                try { customPets.put(cid, Characters.definition(c, cid)); } catch (Exception ignored) {}
            }
        }
        root.put("custom_pets", customPets);
        try(OutputStream out=c.getContentResolver().openOutputStream(uri,"wt")) {
            if(out==null) throw new IOException("Não foi possível abrir o destino");
            out.write(root.toString(2).getBytes(java.nio.charset.StandardCharsets.UTF_8));
        }
    }
    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);inspected=saved==null?petId(this):Characters.normalize(this,saved.getString("inspected",petId(this)));
        if(saved!=null)pendingPet=saved.getString("pendingPet");
        ScrollView scroll=new ScrollView(this); scroll.setBackgroundColor(Design.bg(this));
        LinearLayout layout=new LinearLayout(this); layout.setOrientation(LinearLayout.VERTICAL); layout.setPadding(Design.dp(this,22),Design.dp(this,30),Design.dp(this,22),Design.dp(this,40)); scroll.addView(layout);
        Design.label(layout,"MEMÓRIA E CÉREBRO");TextView heading=Design.text(this,"Como ele aprende",28,Design.TEXT);heading.setPadding(0,0,0,Design.dp(this,20));layout.addView(heading);
        Spinner selector=new Spinner(this);selector.setAdapter(new ArrayAdapter<String>(this,android.R.layout.simple_spinner_dropdown_item,Characters.names(this)));selector.setSelection(Characters.index(this,inspected));layout.addView(selector);
        selector.setOnItemSelectedListener(new android.widget.AdapterView.OnItemSelectedListener(){public void onNothingSelected(android.widget.AdapterView<?> p){}public void onItemSelected(android.widget.AdapterView<?> p,android.view.View v,int position,long id){inspected=Characters.id(MemoryActivity.this,position);if(body!=null)render();}});
        portrait=new PetView(this);layout.addView(portrait,new LinearLayout.LayoutParams(-1,Design.dp(this,150)));
        identity=Design.text(this,"",16,Design.MUTED);identity.setPadding(0,Design.dp(this,16),0,Design.dp(this,20));layout.addView(identity);
        Design.label(layout,"Os contadores do pet medem tempo ativo com a tela ligada desde esta versão. Contextos e atividades podem se sobrepor; não some todas as barras.");
        summary=Design.text(this,"",20,Design.TEXT);layout.addView(summary);
        needs=chart(layout,"Necessidades • 0–100%");temperament=chart(layout,"Temperamento de origem • multiplicadores");motors=chart(layout,"Motores da rede • Hz");habituation=chart(layout,"Habituação • 1 = sensibilidade plena");usage=chart(layout,"Tempo acumulado deste pet");interactions=chart(layout,"Interações deste pet");
        Design.button(layout,"Mostrar / ocultar dados técnicos e episódios","secondary",()->body.setVisibility(body.getVisibility()==android.view.View.GONE?android.view.View.VISIBLE:android.view.View.GONE));
        Button export=new Button(this); export.setText("Exportar memória / backup JSON"); layout.addView(export);
        export.setOnClickListener(v -> {pendingPet=inspected;startActivityForResult(new Intent(Intent.ACTION_CREATE_DOCUMENT).setType("application/json")
                .addCategory(Intent.CATEGORY_OPENABLE).putExtra(Intent.EXTRA_TITLE,"pestinha-"+inspected+"-"+System.currentTimeMillis()+".json"),20);});
        Button restore=new Button(this); restore.setText("Restaurar backup (pet guardado)"); layout.addView(restore);
        restore.setOnClickListener(v -> { if(PetService.busy) { toast("Guarde o pet e aguarde alguns segundos."); return; }
            pendingPet=inspected;startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).setType("application/json").addCategory(Intent.CATEGORY_OPENABLE),21); });
        Button consolidate=new Button(this); consolidate.setText("Consolidar lembranças agora"); layout.addView(consolidate);
        consolidate.setOnClickListener(v -> { if(PetService.running&&inspected.equals(petId(this))) startService(new Intent(this,PetService.class).setAction("consolidate")); else toast("Solte este personagem para consolidar suas lembranças."); });
        Button clear=new Button(this);clear.setTag("danger"); clear.setText("Apagar memória deste personagem…"); layout.addView(clear);
        clear.setOnClickListener(v -> {
            if(PetService.busy) { toast("Guarde o pet e aguarde alguns segundos."); return; }
            new AlertDialog.Builder(this).setTitle("Apagar memória de "+inspected+"?")
                .setMessage("Isso apaga pesos aprendidos, necessidades e histórico deste personagem. Exporte um backup para guardar uma cópia.")
                .setNegativeButton("Cancelar",null).setPositiveButton("Apagar",(d,w)-> {
                    if(PetService.busy) { toast("Guarde o pet primeiro."); return; }
                    for(String name:FILES) new File(inspectedDirectory(),name).delete();
                    toast("Memória apagada."); render();
                }).show();
        });
        body=new TextView(this); body.setTextColor(Design.textColor(this)); body.setTextSize(15); body.setTextIsSelectable(true); body.setPadding(Design.dp(this,16),Design.dp(this,18),Design.dp(this,16),Design.dp(this,18));body.setBackground(Design.shape(this,Design.cardColor(this),20,Design.border(this)));LinearLayout.LayoutParams bodyParams=new LinearLayout.LayoutParams(-1,-2);bodyParams.topMargin=Design.dp(this,18);layout.addView(body,bodyParams);
        body.setVisibility(android.view.View.GONE);setContentView(scroll);Design.install(this,scroll);
    }
    private void toast(String s) { Toast.makeText(this,s,Toast.LENGTH_LONG).show(); }
    @Override protected void onActivityResult(int request,int result,Intent data) {
        super.onActivityResult(request,result,data); if(result!=RESULT_OK||data==null||data.getData()==null)return;
        Uri uri=data.getData();if(pendingPet!=null)inspected=pendingPet;
        if(request==20) {
            if(PetService.running&&inspected.equals(petId(this))) startService(new Intent(this,PetService.class).setAction("export").putExtra("uri",uri.toString()));
            else if(PetService.busy) toast("Aguarde o salvamento e tente novamente.");
            else {String exportedPet=inspected;new Thread(()->{ try { backupFor(this,uri,exportedPet); ui.post(()->toast("Backup salvo.")); } catch(Exception e){ui.post(()->toast("Erro: "+e.getMessage()));} }).start();}
        } else if(request==21) {
            if(PetService.busy){toast("Guarde o pet antes de restaurar.");return;}
            new AlertDialog.Builder(this).setTitle("Substituir a memória de "+inspected+"?")
                .setMessage("O backup deve ser do mesmo personagem. A memória atual será substituída.")
                .setNegativeButton("Cancelar",null).setPositiveButton("Restaurar",(d,w)->restore(uri)).show();
        }
    }
    private void restore(Uri uri) {
        if(PetService.busy){toast("Guarde o pet primeiro.");return;}
        final String targetPet = inspected;
        final File dest = inspectedDirectory();
        new Thread(() -> {
            try(InputStream in=getContentResolver().openInputStream(uri)) {
                if(in==null) throw new IOException("Arquivo indisponível");
                JSONObject data=new JSONObject(read(in));
                String fmt = data.optString("format");
                int ver = data.optInt("version");
                boolean isV2 = "pestinha-plus".equals(fmt) && ver == 2;
                boolean isV1 = "pestinha-android".equals(fmt) && ver == 1;
                String backupPet = isV2 ? data.optString("pet_id", data.optString("pet")) : data.optString("pet");
                if((!isV2 && !isV1) || !targetPet.equals(backupPet)) throw new IOException("Formato ou personagem incompatível");
                JSONObject files = isV2 && data.has("brain_files") ? data.getJSONObject("brain_files") : data.getJSONObject("files");
                if(!files.has("nervous.json")||!files.has("drives.json"))throw new IOException("Backup incompleto");
                Set<String> allowed=new HashSet<>(Arrays.asList(FILES));
                Iterator<String> keys=files.keys();
                while(keys.hasNext()) {
                    String key=keys.next(); if(!allowed.contains(key)) throw new IOException("Entrada desconhecida: "+key);
                    String value=files.getString(key);
                    if(key.endsWith(".json")) new JSONObject(value);
                    else for(String line:value.split("\n")) if(!line.trim().isEmpty()) new JSONObject(line);
                }
                JSONObject neural=new JSONObject(files.getString("nervous.json"));
                if(neural.optInt("seed")!=Characters.definition(this,targetPet).getInt("seed")||neural.optInt("version")!=1)throw new IOException("Rede incompatível");
                File parent=dest.getParentFile(); if(!parent.exists()&&!parent.mkdirs())throw new IOException("Falha ao preparar pasta");
                File stage=new File(parent,"restore-"+System.nanoTime()); if(!stage.mkdir())throw new IOException("Falha ao preparar backup");
                for(String key:allowed) if(files.has(key))write(new File(stage,key),files.getString(key));
                File previous=new File(parent,"previous-"+System.nanoTime());
                boolean existed=dest.exists(); if(existed&&!dest.renameTo(previous))throw new IOException("Falha ao guardar memória atual");
                if(!stage.renameTo(dest)) { if(existed)previous.renameTo(dest); throw new IOException("Falha ao restaurar"); }
                if(existed) { File[] oldFiles = previous.listFiles(); if(oldFiles!=null) for(File f:oldFiles)f.delete(); previous.delete(); }
                if(isV2) {
                    if(data.has("appearance")) Characters.saveAppearanceFromJson(this, targetPet, data.optJSONObject("appearance"));
                    if(data.has("routine")) applyRoutineJson(this, data.optJSONObject("routine"));
                    String cname = data.optString("custom_name", "").trim();
                    if(!cname.isEmpty()) Characters.setCustomName(this, targetPet, cname);
                    JSONObject customPets = data.optJSONObject("custom_pets");
                    if(customPets != null) {
                        File cdir = Characters.customDir(this); cdir.mkdirs();
                        Iterator<String> cit = customPets.keys();
                        while(cit.hasNext()) { String cid = cit.next(); if(Characters.validId(cid) && !Characters.isBuiltin(cid)) write(new File(cdir, cid+".json"), customPets.getJSONObject(cid).toString(2)); }
                        Characters.invalidateCache();
                    }
                }
                ui.post(() -> { if(!isDestroyed()) { toast("Backup unificado restaurado. Pode soltar o pet."); render(); } });
            } catch(Exception e){
                ui.post(() -> { if(!isDestroyed()) toast("Não restaurado: "+e.getMessage()); });
            }
        }).start();
    }
    private String pct(JSONObject j,String key){return Math.round(j.optDouble(key)*100)+"%";}
    private void render() {
        try {
            boolean live=PetService.running&&inspected.equals(petId(this));
            JSONObject definition=Characters.definition(this,inspected);portrait.jorge=inspected.equals("jorge");portrait.appearance(Characters.appearance(this,inspected));portrait.invalidate();identity.setText(definition.optString("nome")+" • "+(live?"ao vivo":"último estado salvo")+"\n"+definition.optString("descricao","")+"\nConsultar este painel não troca o pet solto.");
            objectChart(temperament,definition.optJSONObject("temperamento"),1,android.graphics.Color.rgb(79,179,255),"×");
            String raw=live?PetService.liveSnapshot:"";
            if(raw.isEmpty()) { File f=new File(inspectedDirectory(),"snapshot.json"); if(!f.exists()){summary.setText("Ainda sem estado salvo para "+Characters.name(this,inspected));for(MetricChart c:new MetricChart[]{needs,motors,habituation,usage,interactions})objectChart(c,null,1,Design.ACCENT,"");body.setText("MEMÓRIA • "+inspected+"\n\nSolte o pet para começar a acompanhar o cérebro. A memória antiga será carregada automaticamente.");return;} raw=read(f); }
            JSONObject s=new JSONObject(raw);
            JSONObject cog = s.optJSONObject("cognitive");
            String iqTxt = cog == null ? "" : (" • QI " + cog.optInt("iq", 90) + " (" + cog.optString("stage", "Esperto") + ")");
            summary.setText(s.optString("emotion","observando")+" • "+s.optInt("neurons")+" neurônios\n"+s.optInt("synapses")+" sinapses • "+s.optString("context","livre")+iqTxt);
            needs.data(new String[]{"Energia","Estimulação","Carência"},new double[]{s.optDouble("energy"),s.optDouble("stimulation"),s.optDouble("contact")},new String[]{pct(s,"energy"),pct(s,"stimulation"),pct(s,"contact")},1,Design.ACCENT);
            objectChart(motors,s.optJSONObject("motors"),1,Color.rgb(255,216,77)," Hz");objectChart(habituation,s.optJSONObject("habituation"),1,Color.rgb(255,179,71),"%");objectChart(usage,s.optJSONObject("durations"),1,Color.rgb(79,179,255),"time");objectChart(interactions,s.optJSONObject("counts"),1,Design.ACCENT,"");

            StringBuilder b=new StringBuilder("MEMÓRIA E CÉREBRO • ").append(s.optString("name",inspected)).append("\n")
                .append(live?"Ao vivo\n":"Último estado salvo • pet guardado\n")
                .append("\nEmoção: ").append(s.optString("emotion")).append("\nEnergia: ").append(pct(s,"energy"))
                .append("\nEstimulação: ").append(pct(s,"stimulation")).append("\nCarência: ").append(pct(s,"contact"))
                .append("\nHumor: ").append(String.format(java.util.Locale.ROOT,"%+.2f",s.optDouble("valence")))
                .append("\nContexto: ").append(s.optString("context")).append("\nProtesto: ").append(s.optString("protest"))
                .append("\nTristeza (estágio): ").append(s.optInt("sad_stage"))
                .append("\n\nRede original: ").append(s.optInt("neurons")).append(" neurônios / ").append(s.optInt("synapses")).append(" sinapses\n");
            b.append("\nINTERAÇÕES\n").append(s.optJSONObject("counts"));
            b.append("\n\nASSOCIAÇÕES APRENDIDAS\nCanal → alvo: peso (não é um pensamento em texto)\n");
            JSONArray learned=s.optJSONArray("learned");
            if(learned==null||learned.length()==0)b.append("Ainda sem associações fortes. Faça carinho durante as atividades.\n");
            else for(int i=0;i<learned.length();i++){JSONArray row=learned.getJSONArray(i);b.append(row.getString(0)).append(" → ").append(row.getString(1)).append(": ").append(String.format(java.util.Locale.ROOT,"%+.5f",row.getDouble(2))).append('\n');}
            b.append("\nCONDICIONAMENTO\n").append(s.optJSONObject("conditioning"));
            b.append("\n\nPREFERÊNCIAS (contexto, ação, resultado médio, experiências)\n").append(s.optJSONArray("preferences"));
            b.append("\n\nMOTORES • atividade em Hz\n").append(String.valueOf(s.optJSONObject("motors")));
            b.append("\n\nHABITUAÇÃO • 1 = sensibilidade cheia\n").append(String.valueOf(s.optJSONObject("habituation")));
            b.append("\n\nÚLTIMOS EPISÓDIOS\n");
            JSONArray recent=s.optJSONArray("recent");
            if(recent!=null) for(int i=recent.length()-1;i>=0;i--){JSONObject ep=recent.getJSONObject(i);b.append(ep.optString("quando")).append(" • ").append(ep.optString("contexto")).append("\n").append(ep.optString("acao")).append(" → ").append(ep.optString("resultado")).append("\n\n");}
            b.append("\nOs arquivos ficam na área privada do app, separados por personagem. Guardar o pet mantém a memória; desinstalar ou limpar os dados apaga. Exporte um backup para levar a memória com você.");
            body.setText(b);
        }catch(Exception e){body.setText("Ainda sem estado completo salvo. Solte o pet por alguns segundos.\n"+e.getMessage());}
    }
    @Override protected void onSaveInstanceState(Bundle state){super.onSaveInstanceState(state);state.putString("inspected",inspected);state.putString("pendingPet",pendingPet);}
    @Override protected void onResume(){super.onResume();ui.post(refresh);}
    @Override protected void onPause(){ui.removeCallbacks(refresh);super.onPause();}
}
