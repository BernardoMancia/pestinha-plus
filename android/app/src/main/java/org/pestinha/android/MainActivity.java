package org.pestinha.android;

import android.Manifest;
import android.app.*;
import android.content.*;
import android.graphics.Color;
import android.net.Uri;
import android.os.*;
import android.provider.Settings;
import android.view.View;
import android.widget.*;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class MainActivity extends Activity {
    private TextView status,nameTitle,energyLabel,characterDescription;
    private PetView preview;
    private ProgressBar energyBar;
    private Button launch,retract,permission;
    private final ExecutorService io = Executors.newSingleThreadExecutor();
    private boolean pendingStartAfterPermission = false;
    private final Handler handler = new Handler(Looper.getMainLooper());
    private final Runnable refresh = new Runnable() {
        public void run() { updateStatus(); handler.postDelayed(this, 1500); }
    };
    private int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }
    private static String readText(java.io.InputStream in) throws java.io.IOException {
        java.io.ByteArrayOutputStream out = new java.io.ByteArrayOutputStream();
        byte[] buffer = new byte[8192]; int count;
        while ((count = in.read(buffer)) != -1) out.write(buffer, 0, count);
        return out.toString("UTF-8");
    }

    private android.app.Dialog radarDialog;private boolean radarRestore;
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);radarRestore=state!=null&&state.getBoolean("radarOpen",false);LocalAssistant.rearm(this);Tasks.rearm(this);
        ScrollView scroll=new ScrollView(this);scroll.setFillViewport(true);scroll.setClipToPadding(false);
        LinearLayout layout=Design.column(this);layout.setPadding(dp(20),dp(20),dp(20),dp(28));scroll.addView(layout);
        LinearLayout topBar = new LinearLayout(this);
        topBar.setOrientation(LinearLayout.HORIZONTAL);
        topBar.setGravity(android.view.Gravity.CENTER_VERTICAL);
        TextView brand=Design.text(this,"PESTINHA+ • v"+BuildConfig.VERSION_NAME,13,Design.ACCENT);brand.setLetterSpacing(.16f);brand.setPadding(dp(4),dp(4),0,dp(12));
        topBar.addView(brand, new LinearLayout.LayoutParams(0, -2, 1));
        Button themeBtn = new Button(this);
        themeBtn.setText(Design.isLight(this) ? "Tema Escuro" : "Tema Claro");
        themeBtn.setTag("secondary");
        Design.applyButtonIcon(themeBtn, "theme");
        themeBtn.setOnClickListener(v -> { Design.toggleTheme(this); recreate(); });
        topBar.addView(themeBtn);
        layout.addView(topBar);
        LinearLayout hero=Design.card(this,layout);
        Design.label(hero,"SEU COMPANHEIRO DE TELA");
        nameTitle=Design.text(this,"Bryan",32,Design.TEXT);nameTitle.setTag("character_name");nameTitle.setTypeface(android.graphics.Typeface.create("sans-serif-medium",android.graphics.Typeface.NORMAL));hero.addView(nameTitle);
        preview=new PetView(this);preview.autoAnimate=true;
        LinearLayout.LayoutParams portrait=new LinearLayout.LayoutParams(-1,dp(110));portrait.gravity=android.view.Gravity.CENTER;hero.addView(preview,portrait);
        Design.label(hero,"ESCOLHA SEU PET");
        Spinner character=new Spinner(this);character.setTag("character_picker");
        ArrayAdapter<String> adapter=new ArrayAdapter<String>(this,android.R.layout.simple_spinner_dropdown_item,Characters.names(this)){
            @Override public View getView(int position,View convert,android.view.ViewGroup parent){View v=super.getView(position,convert,parent);if(v instanceof TextView){((TextView)v).setTextColor(Design.textColor(MainActivity.this));((TextView)v).setTextSize(18);}return v;}
            @Override public View getDropDownView(int position,View convert,android.view.ViewGroup parent){View v=super.getDropDownView(position,convert,parent);v.setBackgroundColor(Design.raised(MainActivity.this));if(v instanceof TextView)((TextView)v).setTextColor(Design.textColor(MainActivity.this));return v;}
        };
        character.setAdapter(adapter);character.setSelection(Characters.index(this,MemoryActivity.petId(this)));hero.addView(character);
        character.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener(){
            public void onNothingSelected(AdapterView<?> p){}
            public void onItemSelected(AdapterView<?> p,View v,int index,long id){String selected=Characters.id(MainActivity.this,index);if(selected.equals(MemoryActivity.petId(MainActivity.this)))return;
                if(PetService.busy){Toast.makeText(MainActivity.this,"Recolha o pet antes de trocar.",Toast.LENGTH_LONG).show();character.setSelection(Characters.index(MainActivity.this,MemoryActivity.petId(MainActivity.this)));return;}
                getSharedPreferences("pet",0).edit().putString("character",selected).remove("error").apply();loadAppearance();updateStatus();PetWidgetProvider.refreshAll(MainActivity.this);
            }
        });
        status=Design.text(this,"Pronto para ficar por perto.",17,Design.TEXT);hero.addView(status);
        energyLabel=Design.text(this,"Sua memória fica guardada neste aparelho.",13,Design.MUTED);energyLabel.setPadding(0,dp(6),0,dp(8));hero.addView(energyLabel);
        energyBar=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);energyBar.setMax(100);energyBar.setProgress(100);energyBar.setProgressTintList(android.content.res.ColorStateList.valueOf(Design.ACCENT));hero.addView(energyBar,new LinearLayout.LayoutParams(-1,dp(4)));
        LinearLayout controls=new LinearLayout(this);controls.setOrientation(LinearLayout.HORIZONTAL);hero.addView(controls);
        launch=Design.iconButton(controls,"play","Mostrar pet","primary",this::startPet);
        retract=Design.iconButton(controls,"stop_pet","Recolher pet","secondary",()->{stopService(new Intent(this,PetService.class));retract.setEnabled(false);});
        LinearLayout.LayoutParams showParams=new LinearLayout.LayoutParams(0,-2,1);showParams.topMargin=dp(8);showParams.rightMargin=dp(8);launch.setLayoutParams(showParams);
        LinearLayout.LayoutParams hideParams=new LinearLayout.LayoutParams(0,-2,1);hideParams.topMargin=dp(8);retract.setLayoutParams(hideParams);retract.setTag("retract");
        permission=Design.iconButton(hero,"shield","Permitir aparecer sobre outros apps","secondary",()->startActivity(new Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION,Uri.parse("package:"+getPackageName()))));
        TextView hint=Design.text(this,"Segure para abrir os atalhos. Dois toques fazem carinho.",14,Design.MUTED);hint.setPadding(0,dp(12),0,0);hero.addView(hint);
        LinearLayout customize=Design.fold(this,layout,"customization","studio","Personalização & Studio","Cores, acessórios em camadas e criar personagens",false);
        navigation(customize,"caress","Cores e acessórios em camadas","Combine vários itens e desbloqueáveis",()->startActivity(new Intent(this,CareActivity.class).putExtra("section","appearance")));
        navigation(customize,"studio","Pet Studio (Criar personagem)","Crie pets ilimitados com personalidade própria",()->startActivity(new Intent(this,PetStudioActivity.class)));
        LinearLayout plusCat=Design.fold(this,layout,"plus","panel","Recursos Pestinha+","PetOS, Mochila & Loja, Notícias PT-BR, Diversão, Cérebro v4, Chat IA e Portal QR",true);
        navigation(plusCat,"terminal","Notebook PetOS & Terminal /comandos","Jornal PT-BR, Saúde do Celular, Clima, Cotações BRL, Foco, Estúdio e Relatório Diário",()->startActivity(new Intent(this,PetComputerActivity.class)));
        navigation(plusCat,"backpack","Mochila Autônoma & Loja de Pesticoins","Pegar/guardar itens, travar itens, Laser, Caixa de Música, Petiscos e Temas",()->startActivity(new Intent(this,BackpackShopActivity.class)));
        navigation(plusCat,"news","Radar de Notícias 100% PT-BR","16 fontes brasileiras oficiais (g1, Agência Brasil, BBC Brasil, Tecnoblog, IGN, ge)",()->startActivity(new Intent(this,NewsActivity.class)));
        navigation(plusCat,"fun","Diversão, Comédia & Mini-Games","Roleta da Zueira, Piadas, Caça-Bugs, Jokenpô Trapaceiro, Quiz e Missões",()->startActivity(new Intent(this,FunArcadeActivity.class)));
        navigation(plusCat,"brain","Super Cérebro v4 & Truques","1.340 neurônios, >120k sinapses, QI, 6 traços, rotina e truques ensináveis",()->startActivity(new Intent(this,BrainTricksActivity.class)));
        navigation(plusCat,"lock","Tela Viva sobre Tela Bloqueada","Relógio interativo com seu pet sem precisar desbloquear o celular",()->startActivity(new Intent(this,LockScreenActivity.class)));
        navigation(plusCat,"trophy","XP, Níveis e Conquistas","Evolução, 17 acessórios combináveis (incl. Jetpack), missões e diário",()->startActivity(new Intent(this,ProgressionActivity.class)));
        navigation(plusCat,"chat","Chat Inteligente (Opt-in)","Offline com memória de fatos, Gemini API ou Ollama local",()->startActivity(new Intent(this,ChatActivity.class)));
        navigation(plusCat,"qr_scan","Teletransporte & Sync PC ↔ Android","Escaneie o QR Code do PC para puxar ou sincronizar em 2 vias (cifrado)",()->startActivity(new Intent(this,TeleportActivity.class)));
        navigation(plusCat,"duo","Modo Duo (2 Pets na tela)","Coloque um segundo pet para interagir junto",this::openDuoPicker);
        LinearLayout routine=Design.fold(this,layout,"routine","assistant","Rotina","Tarefas, água, foco e lembretes",false);
        navigation(routine,"note","Tarefas e prazos","Criar tarefas e acompanhar entregas",()->startActivity(new Intent(this,TaskActivity.class)));
        navigation(routine,"assistant","Água, foco e lembretes","Organize seus avisos locais",()->startActivity(new Intent(this,AssistantActivity.class)));
        navigation(routine,"caress","Cuidados do pet","Lanche, descanso e conforto simulado",()->startActivity(new Intent(this,CareActivity.class)));
        navigation(routine,"activity","Pausas conscientes","Tempo nos aplicativos escolhidos",()->startActivity(new Intent(this,UsageActivity.class)));
        LinearLayout newsCategory=Design.fold(this,layout,"news","note","Notícias","Interesses do dia, manchetes e fontes RSS",false);
        navigation(newsCategory,"note","Meu radar","Escolher assuntos e ler manchetes",()->startActivity(new Intent(this,NewsActivity.class)));
        navigation(newsCategory,"assistant","Gerenciar fontes RSS","Adicionar e organizar feeds",()->startActivity(new Intent(this,AssistantActivity.class).putExtra("section","Notícias • RSS / Atom")));
        LinearLayout memoryCategory=Design.fold(this,layout,"memory","memory","Memória","Personalidade, gráficos e backups",false);
        navigation(memoryCategory,"memory","Memória e cérebro","Estado e aprendizado de cada personagem",()->startActivity(new Intent(this,MemoryActivity.class)));
        LinearLayout play=Design.fold(this,layout,"play","fun","Jogos e interações","Caça-Bugs, Jetpack, Estilingue, Quebra-blocos, Dança, Ninja e atividades",false);
        iconButton(play,"bughunt","Jogar Caça-Bugs Transparente",()->send("bughunt"));
        iconButton(play,"jetpack","Voar com Jetpack Agora!",()->send("jetpack_fly"));
        iconButton(play,"jetpack","Equipar / Tirar Jetpack Voador",()->send("jetpack_toggle"));
        iconButton(play,"dance","Show de Dança & Karaokê",()->send("dance"));
        iconButton(play,"ninja","Modo Ninja / Espiar Borda",()->send("ninja"));
        iconButton(play,"drama","Fingir de Morto (Drama)",()->send("drama"));
        iconButton(play,"slingshot","Jogar Estilingue Transparente",()->send("slingshot"));
        iconButton(play,"arcade","Jogar Quebra-blocos • o pet é a plataforma",()->send("arcade"));
        iconButton(play,"note","Bandeiras e faixas • prévia",()->new AlertDialog.Builder(this).setTitle("Prévia do protesto").setItems(new String[]{"Cartaz","Faixa","Bandeira"},(d,n)->send("protest_demo:"+new String[]{"placard","banner","flag"}[n])).show());
        iconButton(play,"caress","Fazer carinho",()->send("caress"));
        iconButton(play,"ball","Mostrar / guardar bolinha",()->send("ball"));
        iconButton(play,"sleep","Dormir / acordar",()->send("sleep"));
        iconButton(play,"work","Trabalhar no notebook",()->send("work"));
        iconButton(play,"note","Deixar um bilhete",()->send("note"));
        iconButton(play,"pin","Entrar / sair do cantinho",()->send("corner"));
        iconButton(play,"meme","Escolher imagem para memes",()->startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).setType("image/*").addCategory(Intent.CATEGORY_OPENABLE),30));
        iconButton(play,"meme","Mostrar meu meme",()->{if(new java.io.File(MemoryActivity.directory(this),"custom-meme.png").exists())send("meme");else Toast.makeText(this,"Escolha uma imagem primeiro.",Toast.LENGTH_LONG).show();});
        iconButton(play,"activity","Escolher atividade",()->new AlertDialog.Builder(this).setTitle("O que estamos fazendo?").setItems(new String[]{"Livre","Trabalho","Jogo","Música","Social"},(d,which)->{
            String value=new String[]{"livre","trabalho","jogo","musica","social"}[which];getSharedPreferences("pet",0).edit().putString("context",value).apply();if(PetService.running)send("context:"+value);
        }).show());
        LinearLayout appearance=Design.fold(this,customize,"appearance","speed","Ajustes de aparência","Tamanho, velocidade e comportamento",false);
        text(appearance,"Escolha o personagem no cartão superior. Recolha o pet antes de trocar; cada um mantém sua própria memória.",14,Design.MUTED);
        characterDescription=text(appearance,"",14,Design.MUTED);
        slider(appearance,"Tamanho","size",60,160);slider(appearance,"Velocidade","speed",25,200);
        String curMob=getSharedPreferences("pet",0).getString("mobility_mode","ativo");
        iconButton(appearance,"speed","Ritmo de mobilidade: "+curMob.toUpperCase(java.util.Locale.ROOT)+" (Calmo / Ativo / Hiperativo)",()->new AlertDialog.Builder(this)
                .setTitle("Ritmo de mobilidade")
                .setItems(new String[]{"Calmo","Ativo (Recomendado)","Hiperativo"},(d,which)->{
                    String val=new String[]{"calmo","ativo","hiperativo"}[which];
                    getSharedPreferences("pet",0).edit().putString("mobility_mode",val).apply();
                    if(PetService.running)send("settings");
                    Toast.makeText(this,"Mobilidade ajustada para "+val.toUpperCase(java.util.Locale.ROOT),Toast.LENGTH_SHORT).show();
                }).show());
        CheckBox mischief=check(appearance,"Travessuras automáticas","mischief",false);mischief.setOnCheckedChangeListener((b,value)->{getSharedPreferences("pet",0).edit().putBoolean("mischief",value).apply();if(PetService.running)send("mischief");});
        CheckBox fireworks=check(appearance,"Fogos quando ficar feliz","fireworks",true);fireworks.setOnCheckedChangeListener((b,value)->getSharedPreferences("pet",0).edit().putBoolean("fireworks",value).apply());
        LinearLayout settings=Design.fold(this,layout,"settings","settings","Configurações","Autostart, Tela Bloqueada, som retrô, movimento, sensores e privacidade",false);
        LinearLayout bootLockBox=Design.fold(this,settings,"boot_lock","lock","Iniciar com o Celular & Tela Bloqueada","Inicialização automática, Tela Viva, Protetor de Tela e Card na tela bloqueada",true);
        CheckBox autoBoot=check(bootLockBox,"Iniciar pet automaticamente ao ligar o celular","autostart",false);
        autoBoot.setOnCheckedChangeListener((b,v)->getSharedPreferences("pet",0).edit().putBoolean("autostart",v).apply());
        CheckBox lockNotif=check(bootLockBox,"Mostrar Card Rico interativo na Tela Bloqueada (Carinho/Piada/Tela Viva)","lockscreen_notif",true);
        lockNotif.setOnCheckedChangeListener((b,v)->getSharedPreferences("pet",0).edit().putBoolean("lockscreen_notif",v).apply());
        iconButton(bootLockBox,"lock","Abrir Tela Viva sobre Bloqueio agora",()->startActivity(new Intent(this,LockScreenActivity.class)));
        iconButton(bootLockBox,"settings","Ativar Protetor de Tela do Android (Pestinha+)",()->{
            try{startActivity(new Intent(Settings.ACTION_DREAM_SETTINGS));}
            catch(Exception ex){Toast.makeText(this,"Abra Configurações > Tela > Protetor de tela > Pestinha+",Toast.LENGTH_LONG).show();}
        });
        text(bootLockBox,"Dica: você também pode adicionar o bloco 'Pestinha+ Tela Viva' nas Configurações Rápidas da barra de notificações (acessível na tela bloqueada).",13,Design.MUTED);
        LinearLayout audioBox=Design.fold(this,settings,"audio","audio","Áudio Retrô & Ambiente","Efeitos sonoros chiptune e volume",false);
        CheckBox soundToggle=check(audioBox,"Ativar efeitos sonoros retrô","sound_enabled",true);
        soundToggle.setOnCheckedChangeListener((b,v)->SoundEngine.setEnabled(this,v));
        slider(audioBox,"Volume dos efeitos","sound_volume",0,100);
        iconButton(audioBox,"audio","Testar som retrô",()->SoundEngine.play(this,"caress"));
        LinearLayout physics=Design.fold(this,settings,"motion","speed","Movimento e inclinação","Sensibilidade e calibração",false);
        text(physics,"Segure o pet → Fixar no lugar. Ele fica onde você soltar ao arrastar. Use Soltar posição para voltar ao movimento normal.",14,Design.MUTED);
        android.hardware.SensorManager sensors=getSystemService(android.hardware.SensorManager.class);
        boolean hasTilt=sensors!=null&&(sensors.getDefaultSensor(android.hardware.Sensor.TYPE_GRAVITY)!=null||sensors.getDefaultSensor(android.hardware.Sensor.TYPE_ACCELEROMETER)!=null);
        CheckBox tilt=check(physics,"Mover ao inclinar o celular","tilt",false);tilt.setEnabled(hasTilt);
        tilt.setOnCheckedChangeListener((b,value)->{getSharedPreferences("pet",0).edit().putBoolean("tilt",value).apply();if(PetService.running)send("settings");});
        text(physics,hasTilt?"Incline devagar para mover o pet e a bolinha. Calibre para escolher uma posição neutra.":"Sensor de inclinação indisponível. Você pode continuar arrastando o pet.",14,Design.MUTED);
        slider(physics,"Sensibilidade","sensitivity",25,200);
        iconButton(physics,"speed","Calibrar nesta posição",()->send("calibrate"));iconButton(physics,"sync","Restaurar gravidade natural",()->send("reset_tilt"));
        LinearLayout about=Design.fold(this,settings,"privacy","shield","Privacidade e informações","Dados locais, permissões e licença",false);
        text(about,"A memória fica no aparelho. A internet consulta somente os feeds escolhidos ou o provedor de IA que você ativar. A sincronização Wi-Fi com o PC usa criptografia local ponto a ponto. Sem leitura de tela ou da agenda. Sensores desligam com a tela apagada.",14,Design.MUTED);
        text(about,"Pestinha+ Android • v"+BuildConfig.VERSION_NAME+" (org.pestinha.plus) • Super Cérebro LIF v4 (1.340 neurônios / >120k sinapses) + Jetpack Voador\nBaseado em duOCELOT/pestinha-duOCELOT e mille-okws/pestinha (GPL-3.0-or-later).",14,Design.MUTED);
        iconButton(about,"speed","Modo de teste • tempos curtos",()->send("fast"));
        iconButton(about,"shield","Licença e projeto original",()->new AlertDialog.Builder(this).setTitle("Pestinha • GPL-3.0-or-later").setMessage("Adaptação independente de mille-okws/pestinha. Código-fonte: github.com/duOCELOT/pestinha-duOCELOT, branch android.\n\n"+license()).setPositiveButton("Fechar",null).show());
        setContentView(scroll);Design.install(this,scroll);loadAppearance();updateStatus();
        if (getIntent() != null && getIntent().getBooleanExtra("auto_launch", false) && !PetService.running && Settings.canDrawOverlays(this)) {
            startPet();
        }
    }
    private void openDuoPicker() {
        if (!PetService.running) { Toast.makeText(this, "Toque em Mostrar pet primeiro.", Toast.LENGTH_SHORT).show(); return; }
        if (PetService.duoActive) { send("duo"); return; }
        String activeId = MemoryActivity.petId(this);
        java.util.List<String> all = Characters.allIds(this);
        java.util.ArrayList<String> ids = new java.util.ArrayList<>();
        java.util.ArrayList<String> labels = new java.util.ArrayList<>();
        for (String id : all) {
            if (!id.equals(activeId)) { ids.add(id); labels.add(Characters.name(this, id)); }
        }
        new AlertDialog.Builder(this).setTitle("Escolha o segundo pet (Modo Duo)")
                .setItems(labels.toArray(new String[0]), (d, which) ->
                        startService(new Intent(this, PetService.class).setAction("duo").putExtra("buddy", ids.get(which))))
                .show();
    }
    private void startPet(){
        if(PetService.busy&&!PetService.running){Toast.makeText(this,"Aguarde o início ou salvamento do pet.",Toast.LENGTH_LONG).show();return;}
        if(!Settings.canDrawOverlays(this)){Toast.makeText(this,"Permita aparecer sobre outros apps primeiro.",Toast.LENGTH_LONG).show();return;}
        if(Build.VERSION.SDK_INT>=33&&checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)!=android.content.pm.PackageManager.PERMISSION_GRANTED){
            pendingStartAfterPermission=true;
            requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS},7);
            return;
        }
        launchPetServiceNow();
    }
    private void launchPetServiceNow(){
        try{startForegroundService(new Intent(this,PetService.class));}catch(RuntimeException e){new AlertDialog.Builder(this).setMessage("Não foi possível iniciar: "+e.getMessage()).setPositiveButton("OK",null).show();}
    }
    @Override public void onRequestPermissionsResult(int requestCode,String[] permissions,int[] grantResults){
        super.onRequestPermissionsResult(requestCode,permissions,grantResults);
        if(requestCode==7&&pendingStartAfterPermission){
            pendingStartAfterPermission=false;
            if(Settings.canDrawOverlays(this))launchPetServiceNow();
        }
    }
    private void loadAppearance(){
        String id=MemoryActivity.petId(this);nameTitle.setText(Characters.name(this,id));preview.jorge=id.equals("jorge");
        launch.setContentDescription("Mostrar "+nameTitle.getText());retract.setContentDescription("Recolher "+nameTitle.getText());
        try{org.json.JSONObject pet=Characters.definition(this,id);if(characterDescription!=null)characterDescription.setText(pet.optString("descricao",nameTitle.getText()+" tem temperamento e memória próprios."));}catch(Exception ignored){}
        try{preview.appearance(Characters.appearance(this,id));}catch(Exception ignored){preview.appearance(null);}
    }
    private CheckBox check(LinearLayout box,String title,String key,boolean fallback){CheckBox b=new CheckBox(this);b.setText(title);b.setChecked(getSharedPreferences("pet",0).getBoolean(key,fallback));box.addView(b);return b;}
    private void navigation(LinearLayout parent,String icon,String title,String subtitle,Runnable action){LinearLayout row=new LinearLayout(this);row.setGravity(android.view.Gravity.CENTER_VERTICAL);row.setPadding(dp(18),dp(18),dp(16),dp(18));row.setBackground(Design.touch(this,Design.CARD,Design.BORDER));row.setFocusable(true);row.setContentDescription(title+". "+subtitle);
        ActionIcon graphic=new ActionIcon(this,icon);row.addView(graphic,new LinearLayout.LayoutParams(dp(28),dp(28)));LinearLayout labels=Design.column(this);LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(0,-2,1);lp.leftMargin=dp(16);row.addView(labels,lp);labels.addView(Design.text(this,title,18,Design.TEXT));TextView sub=Design.text(this,subtitle,13,Design.MUTED);sub.setPadding(0,dp(3),0,0);labels.addView(sub);row.addView(Design.text(this,"›",24,Design.MUTED));LinearLayout.LayoutParams rp=new LinearLayout.LayoutParams(-1,-2);rp.bottomMargin=dp(12);parent.addView(row,rp);row.setOnClickListener(v->action.run());}
    private void slider(LinearLayout layout,String label,String key,int min,int max){
        TextView title=text(layout,label+": "+getSharedPreferences("pet",0).getInt(key,100)+"%",15,Design.TEXT);
        SeekBar bar=new SeekBar(this);bar.setMax(max-min);bar.setProgress(getSharedPreferences("pet",0).getInt(key,100)-min);layout.addView(bar);
        bar.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener(){
            public void onStartTrackingTouch(SeekBar b){}
            public void onProgressChanged(SeekBar b,int value,boolean fromUser){if(fromUser)title.setText(label+": "+(value+min)+"%");}
            public void onStopTrackingTouch(SeekBar b){getSharedPreferences("pet",0).edit().putInt(key,b.getProgress()+min).apply();if(PetService.running)send("settings");}
        });
    }
    @Override protected void onActivityResult(int request,int result,Intent data){
        super.onActivityResult(request,result,data);if(request!=30||result!=RESULT_OK||data==null||data.getData()==null)return;
        android.net.Uri uri=data.getData();java.io.File targetDir=MemoryActivity.directory(this);
        io.execute(()->{try{
            android.graphics.BitmapFactory.Options opt=new android.graphics.BitmapFactory.Options();opt.inJustDecodeBounds=true;
            try(java.io.InputStream in=getContentResolver().openInputStream(uri)){android.graphics.BitmapFactory.decodeStream(in,null,opt);}
            if(opt.outWidth<1||opt.outHeight<1)throw new java.io.IOException("Imagem inválida");
            opt.inSampleSize=1;while(Math.max(opt.outWidth,opt.outHeight)/opt.inSampleSize>1024)opt.inSampleSize*=2;opt.inJustDecodeBounds=false;
            android.graphics.Bitmap bitmap;try(java.io.InputStream in=getContentResolver().openInputStream(uri)){bitmap=android.graphics.BitmapFactory.decodeStream(in,null,opt);}
            if(bitmap==null)throw new java.io.IOException("Imagem não suportada");
            if(!targetDir.exists()&&!targetDir.mkdirs())throw new java.io.IOException("Falha ao criar pasta");
            java.io.File temp=new java.io.File(targetDir,"custom-meme.tmp");
            try(java.io.OutputStream out=new java.io.FileOutputStream(temp)){if(!bitmap.compress(android.graphics.Bitmap.CompressFormat.PNG,100,out))throw new java.io.IOException("Falha ao salvar imagem");}finally{bitmap.recycle();}
            if(!temp.renameTo(new java.io.File(targetDir,"custom-meme.png")))throw new java.io.IOException("Falha ao guardar imagem");
            handler.post(()->{if(!isFinishing()&&!isDestroyed())Toast.makeText(this,"Imagem guardada para este personagem.",android.widget.Toast.LENGTH_LONG).show();});
        }catch(Exception e){handler.post(()->{if(!isFinishing()&&!isDestroyed())Toast.makeText(this,"Erro na imagem: "+e.getMessage(),android.widget.Toast.LENGTH_LONG).show();});}});
    }
    private String license() {
        try (java.io.InputStream in = getAssets().open("LICENSE")) {
            return readText(in);
        } catch (Exception e) { return "GNU GPL versão 3 ou posterior."; }
    }
    private void send(String action) {
        if (!PetService.running) {
            Toast.makeText(this, "Toque em Mostrar pet primeiro.", Toast.LENGTH_SHORT).show();
            return;
        }
        startService(new Intent(this, PetService.class).setAction(action));
    }
    private TextView text(LinearLayout parent, String value, int size, int color) {
        TextView view = new TextView(this);
        view.setText(value); view.setTextSize(size); view.setTextColor(color);
        view.setPadding(0, dp(10), 0, dp(14)); parent.addView(view); return view;
    }
    private void iconButton(LinearLayout parent,String iconKind,String title,Runnable action){Design.iconButton(parent,iconKind,title,"secondary",action);}
    private void updateStatus(){
        if(status==null)return;
        String error=getSharedPreferences("pet",0).getString("error","");
        boolean running=PetService.running;
        if(!error.isEmpty())status.setText("Não foi possível iniciar: "+error);
        else status.setText(running?nameTitle.getText()+" está "+PetService.emotion+".":"Pronto para ficar por perto.");
        energyLabel.setText(running?"Energia • "+Math.round(PetService.energy*100)+"%":"Sua memória continua salva.");energyBar.setProgress(running?(int)Math.round(PetService.energy*100):100);
        permission.setVisibility(Settings.canDrawOverlays(this)?View.GONE:View.VISIBLE);
        launch.setText(PetService.busy&&!running?"Aguarde…":"Mostrar "+nameTitle.getText());retract.setText("Recolher "+nameTitle.getText());launch.setEnabled(!running&&!PetService.busy);launch.setAlpha(launch.isEnabled()?1:.5f);retract.setEnabled(running);retract.setAlpha(running?1:.5f);
        if(running){try{org.json.JSONObject state=new org.json.JSONObject(PetService.liveSnapshot);preview.emotion=PetService.emotion;preview.face(state.optJSONObject("face"),state.optBoolean("caressing"));preview.notebook=state.optBoolean("notebook");}catch(Exception ignored){}}
        else {preview.emotion="observando";preview.caressing=false;preview.notebook=false;preview.face(null,false);}
        preview.invalidate();
    }
    @Override protected void onResume() { super.onResume(); loadAppearance();handler.post(refresh);handler.post(()->{if(!isFinishing()&&!isDestroyed()&&(radarDialog==null||!radarDialog.isShowing())&&(radarRestore||NewsRepository.askToday(this))){radarRestore=false;radarDialog=InterestsDialog.show(this,()->android.widget.Toast.makeText(this,"Radar salvo. Mostre o pet para receber as manchetes.",android.widget.Toast.LENGTH_LONG).show());}}); }
    @Override protected void onPause() { handler.removeCallbacks(refresh); super.onPause(); }
    @Override protected void onSaveInstanceState(Bundle state){super.onSaveInstanceState(state);state.putBoolean("radarOpen",radarDialog!=null&&radarDialog.isShowing());}
    @Override protected void onDestroy(){handler.removeCallbacksAndMessages(null);io.shutdownNow();if(radarDialog!=null)radarDialog.dismiss();super.onDestroy();}

}
