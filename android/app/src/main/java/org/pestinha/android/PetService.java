package org.pestinha.android;

import android.app.*;
import android.content.*;
import android.content.pm.ServiceInfo;
import android.content.res.Configuration;
import android.graphics.PixelFormat;
import android.os.*;
import android.provider.Settings;
import android.view.*;
import com.chaquo.python.*;
import com.chaquo.python.android.AndroidPlatform;
import org.json.JSONObject;
import java.nio.charset.StandardCharsets;

public class PetService extends Service {
    private static volatile PetService instance;
    static void assistantNotice(String text,String event){
        PetService service=instance;if(service==null||service.closed)return;
        if(event!=null)service.event(event);if(playing)return;String spoken=Characters.speak(service,text);
        service.ui.post(()->{if(!service.closed&&service.world!=null&&service.screenOn){lastNoticeAt=SystemClock.uptimeMillis();service.world.message(spoken,false,service.pos.x,service.pos.y,()->{});}});
    }
    private static volatile long lastNoticeAt=0;
    static void newsSettingsChanged(){PetService service=instance;if(service!=null)service.ui.post(()->{if(!service.closed&&service.newsMonitor!=null)service.newsMonitor.update(service.screenOn);});}
    static void newsNotice(JSONObject row,String generation,boolean manual){PetService service=instance;if(service==null||service.closed)return;
        service.ui.post(()->{if(service.closed||playing||!running||service.world==null||!service.screenOn||!UsageRepository.interactive(service)||InterestsDialog.visible||!generation.equals(NewsRepository.generation(service)))return;
            if(!manual&&(!NewsRepository.prefs(service).getBoolean("radarAuto",false)||service.pressed||service.dragging||(service.quickMenu!=null&&service.quickMenu.isShowing())||SystemClock.uptimeMillis()-lastNoticeAt<30000))return;
            if(!manual&&NewsRepository.candidate(service,System.currentTimeMillis())==null)return;
            NewsRepository.shown(service,row);lastNoticeAt=SystemClock.uptimeMillis();service.world.messageAction(NewsRepository.message(service,row).replace("\nToque para ler a notícia.",""),false,service.pos.x,service.pos.y,()->{},"Ler notícia",()->service.startActivity(new Intent(service,NewsActivity.class).putExtra("article",row.toString()).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)));
        });
    }
    static void taskNotice(String text,String taskId,boolean create){
        PetService service=instance;if(service==null||service.closed)return;
        service.ui.post(()->{if(service.closed||playing||service.world==null||!service.screenOn||service.getSystemService(KeyguardManager.class).isKeyguardLocked())return;
            lastNoticeAt=SystemClock.uptimeMillis();service.world.message(text,false,service.pos.x,service.pos.y,()->service.startActivity(new Intent(service,TaskActivity.class).putExtra("task",taskId).putExtra("new",create).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)));
        });
    }
    private final Runnable taskInvitation=new Runnable(){public void run(){
        if(closed)return;
        if(running&&!playing&&screenOn&&world!=null&&!getSystemService(KeyguardManager.class).isKeyguardLocked()&&Tasks.invitationDue(PetService.this,System.currentTimeMillis())){
            Tasks.prefs(PetService.this).edit().putLong("invitedAt",System.currentTimeMillis()).apply();taskNotice(TaskActivity.invitation(),null,true);
        }
        ui.postDelayed(this,60000);
    }};
    static void usageSettingsChanged(){PetService service=instance;if(service!=null)service.ui.post(()->{if(!service.closed&&service.usageMonitor!=null)service.usageMonitor.update(service.screenOn);});}
    public static volatile boolean running = false, busy = false, playing=false;
    public static volatile String liveSnapshot = "";
    public static volatile String emotion = "observando";
    public static volatile double energy = 1.0;
    private final Handler ui = new Handler(Looper.getMainLooper());
    private HandlerThread thread;
    private Handler worker;
    private PyObject brain;
    private WindowManager wm;
    private WindowManager.LayoutParams pos;
    private PetView pet;
    private PetWorld world;
    private UsageMonitor usageMonitor;
    private NewsMonitor newsMonitor;
    private QuickMenu quickMenu;
    private BrickGameOverlay arcade;
    private SlingshotGameOverlay slingshot;
    private BugHuntOverlay bugHunt;
    private String lastNotifQuote = "Toque para abrir os controles ou use os botões abaixo na tela bloqueada.";
    private PetView buddyPet;
    private WindowManager.LayoutParams buddyPos;
    private PyObject buddyBrain;
    private String buddyId;
    private float buddyX = 120, buddyY = 260, buddyVx = 40, buddyVy = 0;
    private long nextDuoChat = 0;
    public static volatile boolean duoActive = false;
    private int beforeGameX,beforeGameY;
    private boolean menuOpenedByHold=false;
    private MotionSensors motion;
    private boolean tiltEnabled=false,fixed=false;
    private float tiltSensitivity=1;
    private long lastImpact=0;
    private String petId;
    private float xFloat, yFloat, userSpeed=1;
    private String mobilityMode = "ativo";
    private float roamTargetX = -1f;
    private long nextRoamAt = 0L;
    private boolean jetpackFlying = false, jetpackLanding = false;
    private float jetpackFuel = 1.0f, jetpackTargetX = 200f, jetpackTargetY = 200f;
    private long jetpackUntil = 0L, jetpackCooldownUntil = 0L;
    private long lastAction=0;
    private boolean inCorner=false, notebook=false, facingSleep=false;
    private volatile boolean closed = false, screenOn = true;
    private boolean dragging = false, pressed = false, receiverRegistered = false;
    private double speed = 20, drive = 0;
    private float vx = 0, vy = 0;
    private long lastFrame, lastSave;
    private final BroadcastReceiver screen = new BroadcastReceiver() {
        public void onReceive(Context c, Intent i) {
            screenOn = Intent.ACTION_SCREEN_ON.equals(i.getAction());
            updateMotion();
            if(usageMonitor!=null)usageMonitor.update(screenOn);if(newsMonitor!=null)newsMonitor.update(screenOn);
            if(!screenOn){pressed=dragging=false;event("release");if(quickMenu!=null)quickMenu.dismiss();}
            ui.removeCallbacks(frame);
            if (screenOn) { lastFrame = SystemClock.uptimeMillis(); ui.post(frame); }
            if(arcade!=null)arcade.screen(screenOn);
            if(world!=null)world.show(screenOn&&!playing);
            if(pet!=null)pet.setVisibility(screenOn?View.VISIBLE:View.INVISIBLE);
            if(buddyPet!=null)buddyPet.setVisibility(screenOn&&!playing?View.VISIBLE:View.INVISIBLE);
            if (worker != null) worker.post(() -> { if(brain!=null)brain.callAttr("event",screenOn?"resume":"pause"); save(); });
        }
    };
    private static String readText(java.io.InputStream in) throws java.io.IOException {
        java.io.ByteArrayOutputStream out = new java.io.ByteArrayOutputStream();
        byte[] buffer = new byte[8192]; int count;
        while ((count = in.read(buffer)) != -1) out.write(buffer, 0, count);
        return out.toString("UTF-8");
    }

    @Override public void onCreate() {
        super.onCreate();
        instance=this;
        busy = true; liveSnapshot = "";
        petId = MemoryActivity.petId(this);
        getSharedPreferences("pet", 0).edit().remove("error").apply();
        if (!Settings.canDrawOverlays(this)) { stopSelf(); return; }
        NotificationManager nm = getSystemService(NotificationManager.class);
        nm.createNotificationChannel(new NotificationChannel("pet", "Pet flutuante", NotificationManager.IMPORTANCE_LOW));
        Notification note = buildPetNotification(lastNotifQuote);
        if (Build.VERSION.SDK_INT >= 34) startForeground(1, note, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE);
        else startForeground(1, note);
        wm = getSystemService(WindowManager.class);
        pet = new PetView(this);
        pet.jorge = petId.equals("jorge");
        world = new PetWorld(this, wm, this::event);
        usageMonitor=new UsageMonitor(this);newsMonitor=new NewsMonitor(this);
        quickMenu = new QuickMenu(this,wm,action->{
            if(action.equals("stop"))stopSelf();
            else if(action.equals("pin"))setFixed(!fixed);
            else if(action.equals("jetpack"))triggerJetpackFlight(true);
            else if(action.equals("arcade"))startArcade();
            else if(action.equals("slingshot"))startSlingshot();
            else if(action.equals("bughunt"))startBugHunt();
            else if(action.equals("fun"))startActivity(new Intent(this,FunArcadeActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            else if(action.equals("brain"))startActivity(new Intent(this,BrainTricksActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            else if(action.equals("dance")){if(pet!=null)pet.startDance(5000);SoundEngine.play(this,"dance");event("dance");}
            else if(action.equals("duo"))toggleDuo(null);
            else if(action.equals("chat"))startActivity(new Intent(this,ChatActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            else if(action.equals("care"))startActivity(new Intent(this,CareActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            else if(action.equals("panel")||action.equals("memory")||action.equals("assistant")){
                Class<?> screen=action.equals("panel")?MainActivity.class:action.equals("memory")?MemoryActivity.class:AssistantActivity.class;
                startActivity(new Intent(this,screen).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            }else if(action.equals("ball"))world.toggleBall(pos.x,pos.y);
            else {
                if(action.equals("caress")){pet.emitParticles("hearts",6);SoundEngine.play(this,"caress");}
                event(action);
            }
        });
        motion = new MotionSensors(this, () -> {
            if(!closed && !playing && !fixed && running && !dragging && !pressed && !inCorner && !notebook){
                vy=-180*getResources().getDisplayMetrics().density;event("motion");
            }
        });
        float density = getResources().getDisplayMetrics().density;
        pos = new WindowManager.LayoutParams((int)(150*density), (int)(122*density),
                WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
                WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE, PixelFormat.TRANSLUCENT);
        pos.gravity = Gravity.TOP | Gravity.LEFT;
        android.content.SharedPreferences prefs = getSharedPreferences("pet", 0);
        pos.x = prefs.getInt("x", 20); pos.y = prefs.getInt("y", 220);
        xFloat=pos.x; yFloat=pos.y; applySettings();
        try { wm.addView(pet, pos); clamp(); } catch (RuntimeException e) { fail(e); return; }
        GestureDetector gestures = new GestureDetector(this, new GestureDetector.SimpleOnGestureListener() {
            @Override public boolean onDown(android.view.MotionEvent e) { return true; }
            @Override public boolean onSingleTapConfirmed(android.view.MotionEvent e) { SoundEngine.play(PetService.this,"poke"); event("poke"); return true; }
            @Override public boolean onDoubleTap(android.view.MotionEvent e) { pet.emitParticles("hearts",6); SoundEngine.play(PetService.this,"caress"); event("caress"); return true; }
            @Override public void onLongPress(android.view.MotionEvent e) {
                if (!dragging && running){
                    menuOpenedByHold=true;vx=vy=0;
                    pet.performHapticFeedback(HapticFeedbackConstants.LONG_PRESS);
                    quickMenu.show(pos.x,pos.y,pos.width,pos.height,emotion.equals("dormindo"),notebook,world.ball!=null);
                }
            }
        });
        pet.setOnTouchListener(new View.OnTouchListener() {
            float x, y, previousX, previousY, flingX, flingY; long movedAt; int initialX, initialY;
            public boolean onTouch(View v, android.view.MotionEvent e) {
                if(playing&&arcade!=null)return arcade.touch(e);
                gestures.onTouchEvent(e);
                switch (e.getActionMasked()) {
                    case MotionEvent.ACTION_DOWN:
                        pressed=true;
                        x = e.getRawX(); y = e.getRawY(); initialX = pos.x; initialY = pos.y;
                        vx = vy = 0; dragging = false;
                        previousX=x; previousY=y; movedAt=e.getEventTime(); flingX=flingY=0;
                        menuOpenedByHold=false;if(quickMenu!=null)quickMenu.dismiss();
                        event("press"); break;
                    case MotionEvent.ACTION_MOVE:
                        if(menuOpenedByHold)return true;
                        float dx = e.getRawX() - x, dy = e.getRawY() - y;
                        if (!dragging && Math.hypot(dx, dy) > ViewConfiguration.get(PetService.this).getScaledTouchSlop()) {
                            dragging = true; event("drag");
                        }
                        if (dragging) {
                            long delta=e.getEventTime()-movedAt;
                            if(delta>0){flingX=(e.getRawX()-previousX)*1000/delta;flingY=(e.getRawY()-previousY)*1000/delta;}
                            movedAt=e.getEventTime();previousX=e.getRawX();previousY=e.getRawY();
                            pos.x = initialX + (int)dx; pos.y = initialY + (int)dy; clamp(); xFloat=pos.x;yFloat=pos.y;
                        }
                        break;
                    case MotionEvent.ACTION_UP:
                        if(!fixed && !menuOpenedByHold && dragging && e.getEventTime()-movedAt<150 && Math.hypot(flingX,flingY)>500*density){
                            vx=Math.max(-1500*density,Math.min(1500*density,flingX));
                            vy=Math.max(-1500*density,Math.min(1500*density,flingY)); event("throw");
                        }
                    case MotionEvent.ACTION_CANCEL:
                        event("release"); pressed=false; dragging = false; storePosition(); break;
                }
                return true;
            }
        });
        IntentFilter filter = new IntentFilter(Intent.ACTION_SCREEN_OFF); filter.addAction(Intent.ACTION_SCREEN_ON);
        if (Build.VERSION.SDK_INT >= 33) registerReceiver(screen, filter, Context.RECEIVER_NOT_EXPORTED);
        else registerReceiver(screen, filter);
        receiverRegistered = true;
        screenOn = getSystemService(PowerManager.class).isInteractive();
        updateMotion();usageMonitor.update(screenOn);newsMonitor.update(screenOn);
        thread = new HandlerThread("PestinhaBrain"); thread.start(); worker = new Handler(thread.getLooper());
        worker.post(() -> {
            try {
                if (!Python.isStarted()) Python.start(new AndroidPlatform(this));
                String definition = Characters.definition(this, petId).toString();
                JSONObject appearance=Characters.appearance(this,petId);
                ui.post(()->{if(!closed){pet.appearance(appearance);PetWidgetProvider.refreshAll(PetService.this);}});
                brain = Python.getInstance().getModule("android_brain").get("AndroidBrain")
                        .call(new java.io.File(getFilesDir(), "memory/"+petId).toString(), definition);
                brain.callAttr("event", "context:"+getSharedPreferences("pet",0).getString("context","livre"));
                if(getSharedPreferences("pet",0).getBoolean("mischief",false))brain.callAttr("event","mischief");
                JSONObject focus=LocalAssistant.focus(this);
                if(focus!=null&&focus.optLong("when")>System.currentTimeMillis()&&focus.optString("kind").equals("focus"))brain.callAttr("event","focus_start");
                if (!closed) { running = true; worker.post(tick); }
            } catch (Exception e) { ui.post(() -> fail(e)); }
        });
        lastFrame = SystemClock.uptimeMillis(); if (screenOn) ui.post(frame);ui.postDelayed(taskInvitation,20000);
    }
    private void event(String kind) { if (worker != null && !closed) worker.post(() -> {
        if (brain != null) try { brain.callAttr("event", kind); } catch (Exception e) { ui.post(() -> fail(e)); }
    }); }
    private final Runnable tick = new Runnable() {
        public void run() {
            if (closed) return;
            try {
                if (screenOn && brain != null) {
                    JSONObject data = new JSONObject(brain.callAttr("tick", 0.2).toString());
                    String next = data.getString("emotion"); double en = data.getDouble("energy");
                    double sp = data.getDouble("speed"), dr = data.getDouble("drive");
                    String snapshot=data.toString();
                    ui.post(() -> { if (!closed) {
                        boolean celebrate=next.equals("feliz")&&!emotion.equals("feliz");
                        liveSnapshot=snapshot; emotion=next; energy=en; speed=sp; drive=dr; if(!playing){pet.emotion=next;pet.face(data.optJSONObject("face"),data.optBoolean("caressing"));}
                        boolean wasCorner=inCorner; inCorner=data.optBoolean("corner"); notebook=data.optBoolean("notebook");
                        if(!playing){pet.notebook=notebook; pet.corner=inCorner;}
                        if(!playing&&!fixed&&inCorner&&!wasCorner){pos.x=0;clamp();xFloat=pos.x;yFloat=pos.y;}
                        if(!playing&&celebrate&&getSharedPreferences("pet",0).getBoolean("fireworks",true))world.fireworks(pos.x,pos.y);
                        JSONObject action=data.optJSONObject("action");
                        if(action!=null&&action.optLong("id")!=lastAction){
                            lastAction=action.optLong("id");String kind=action.optString("kind");
                            if(!playing&&kind.equals("care")){pet.emitParticles("hearts",5);SoundEngine.play(PetService.this,"care");world.message(action.optString("text"),false,pos.x,pos.y,()->{});}
                            if(!playing&&(kind.equals("achievement")||kind.equals("level_up"))){pet.emitParticles("stars",10);SoundEngine.play(PetService.this,"achievement");world.message(action.optString("text"),false,pos.x,pos.y,()->{});}
                            if(!playing&&kind.equals("sign")){pet.emitParticles("sparks",5);SoundEngine.play(PetService.this,"protest");world.sign(action.optString("text"),action.optString("style","placard"),pos.x,pos.y,()->event("dismiss"));}
                            if(!playing&&(kind.equals("note")||kind.equals("image")))world.message(action.optString("text"),kind.equals("image"),pos.x,pos.y,()->event("dismiss"));
                            if(!playing&&!fixed&&kind.equals("roam"))vx=(float)(getResources().getDisplayMetrics().density*speed);
                        }
                        if (duoActive && buddyBrain != null && buddyPet != null) {
                            worker.post(() -> {
                                try {
                                    if (buddyBrain != null) {
                                        JSONObject bd = new JSONObject(buddyBrain.callAttr("tick", 0.2).toString());
                                        ui.post(() -> {
                                            if (buddyPet != null && !closed) {
                                                buddyPet.emotion = bd.optString("emotion", "observando");
                                                buddyPet.face(bd.optJSONObject("face"), bd.optBoolean("caressing"));
                                            }
                                        });
                                    }
                                } catch (Exception ignored) {}
                            });
                        }
                    } });
                }
                if (!screenOn && brain != null) brain.callAttr("rest", 3.0);
                if (SystemClock.uptimeMillis() - lastSave > 15000) { save(); PetWidgetProvider.refreshAll(PetService.this); lastSave = SystemClock.uptimeMillis(); }
                worker.postDelayed(this, screenOn ? 200 : 3000);
            } catch (Exception e) { ui.post(() -> fail(e)); }
        }
    };
    private void save() { if (brain != null) try { brain.callAttr("save"); } catch (Exception e) { android.util.Log.e("Pestinha", "Saving memory", e); } }
    private final Runnable frame = new Runnable() {
        public void run() {
            if (closed || pet == null || !screenOn) return;
            if(playing){pet.invalidate();ui.postDelayed(this,100);return;}
            long now = SystemClock.uptimeMillis(); float dt = Math.min(0.05f, (now-lastFrame)/1000f); lastFrame = now;
            boolean useTilt=tiltEnabled && motion!=null && motion.active;
            if(fixed){vx=vy=0;xFloat=pos.x;yFloat=pos.y;}
            float density=getResources().getDisplayMetrics().density;
            float[] force=useTilt?motion.force(displayRotation()):new float[]{0,0};
            if (!fixed && !dragging && !pressed && running && !inCorner && !notebook && !quickMenu.isShowing() && (useTilt || !emotion.equals("dormindo"))) {
                android.graphics.Rect scBounds = currentScreenBounds();
                int maxX = Math.max(1, scBounds.width() - pos.width);
                int maxY = Math.max(1, scBounds.height() - pos.height - 36);
                boolean hasJp = pet.hasJetpack();
                if (!hasJp && (jetpackFlying || jetpackLanding)) {
                    jetpackFlying = false;
                    jetpackLanding = false;
                    pet.jetpackThrust = 0f;
                }
                if (useTilt) {
                    jetpackFlying = false;
                    jetpackLanding = false;
                    pet.jetpackThrust = 0f;
                    vx = TiltPhysics.velocity(vx, force[0] * 90 * density * tiltSensitivity, dt, 650 * density);
                    vy = TiltPhysics.velocity(vy, force[1] * 90 * density * tiltSensitivity, dt, 650 * density);
                } else if (jetpackFlying) {
                    float burn = "hiperativo".equals(mobilityMode) ? 0.11f : 0.14f;
                    jetpackFuel = Math.max(0f, jetpackFuel - burn * dt);
                    if (jetpackFuel <= 0.08f || now >= jetpackUntil) {
                        jetpackFlying = false;
                        jetpackLanding = true;
                    } else {
                        float dx = jetpackTargetX - xFloat;
                        float dy = (jetpackTargetY + (float) Math.sin(now / 260.0) * 18f * density) - yFloat;
                        if (Math.hypot(dx, dy) < 38f * density) {
                            jetpackTargetX = (float) (Math.random() * maxX);
                            jetpackTargetY = (float) (maxY * (0.12 + Math.random() * 0.48));
                            dx = jetpackTargetX - xFloat;
                            dy = jetpackTargetY - yFloat;
                        }
                        float maxSpd = ("hiperativo".equals(mobilityMode) ? 310f : "calmo".equals(mobilityMode) ? 200f : 255f) * density * userSpeed;
                        float dvx = Math.max(-maxSpd, Math.min(maxSpd, dx * 2.1f));
                        float dvy = Math.max(-maxSpd * 0.85f, Math.min(maxSpd * 0.85f, dy * 2.3f));
                        vx += (dvx - vx) * Math.min(1f, dt * 4.5f);
                        vy += (dvy - vy) * Math.min(1f, dt * 4.5f);
                        pet.jetpackThrust = 0.88f;
                        pet.emitJetpackExhaust(pet.jetpackThrust);
                    }
                } else if (jetpackLanding) {
                    vx *= Math.max(0f, 1f - dt * 2.6f);
                    vy = Math.min(180f * density, vy + 360f * density * dt);
                    pet.jetpackThrust = 0.35f;
                    pet.emitJetpackExhaust(0.35f);
                    if (yFloat >= maxY - 8f) {
                        jetpackLanding = false;
                        pet.jetpackThrust = 0f;
                        jetpackCooldownUntil = now + (long) ((4.0 + Math.random() * 3.5) * 1000.0);
                    }
                } else {
                    pet.jetpackThrust = Math.max(0f, pet.jetpackThrust - dt * 4f);
                    if (hasJp) {
                        jetpackFuel = Math.min(1f, jetpackFuel + dt * 0.25f);
                        float jpRate = "hiperativo".equals(mobilityMode) ? 0.10f : "calmo".equals(mobilityMode) ? 0.018f : 0.05f;
                        if (yFloat >= maxY - 12f && jetpackFuel >= 0.48f && now >= jetpackCooldownUntil
                                && !emotion.equals("triste") && !emotion.equals("assustado")
                                && Math.random() < dt * jpRate * (1.0 + drive * 0.8)) {
                            triggerJetpackFlight(false);
                        }
                    }
                    if (!jetpackFlying) {
                        boolean hyper = "hiperativo".equals(mobilityMode);
                        boolean calm = "calmo".equals(mobilityMode);
                        if (now >= nextRoamAt || roamTargetX < 0f) {
                            double minIv = hyper ? 0.8 : calm ? 4.2 : 1.6;
                            double maxIv = hyper ? 2.1 : calm ? 9.0 : 4.2;
                            nextRoamAt = now + (long) ((minIv + Math.random() * (maxIv - minIv)) * 1000.0);
                            float cand = (float) (Math.random() * maxX);
                            if (Math.abs(cand - xFloat) < maxX * 0.24f) {
                                cand = xFloat < maxX * 0.5f ? maxX * (0.68f + (float) Math.random() * 0.28f) : maxX * (0.04f + (float) Math.random() * 0.28f);
                            }
                            roamTargetX = Math.max(0f, Math.min(maxX, cand));
                            double hopP = hyper ? 0.36 : calm ? 0.08 : 0.20;
                            if (yFloat >= maxY - 10f && Math.random() < hopP) {
                                vy = -(float) ((hyper ? 260 : 210) * density);
                            }
                        }
                        if (roamTargetX >= 0f) {
                            float dx = roamTargetX - xFloat;
                            if (Math.abs(dx) < 12f * density) {
                                roamTargetX = -1f;
                                vx *= 0.5f;
                            } else {
                                float baseWalk = (float) (Math.max(hyper ? 135.0 : calm ? 45.0 : 95.0, speed * (hyper ? 1.45 : calm ? 0.75 : 1.15)));
                                vx = (dx > 0 ? 1f : -1f) * baseWalk * density * userSpeed;
                            }
                        }
                        vy += dt * 420 * density;
                    }
                }
                xFloat += vx * dt;
                yFloat += vy * dt;
                pos.x = Math.round(xFloat);
                pos.y = Math.round(yFloat);
                clamp();
            } else if (jetpackFlying || jetpackLanding) {
                jetpackFlying = false;
                jetpackLanding = false;
                pet.jetpackThrust = 0f;
            }
            float angle = jetpackFlying ? Math.max(-16f, Math.min(16f, vx / Math.max(1f, 18f * density)))
                    : (!fixed && useTilt && !dragging && !pressed && !quickMenu.isShowing() ? motion.angle(displayRotation()) : 0f);
            pet.bodyAngle += (angle - pet.bodyAngle) * Math.min(1, dt * 8);
            world.gravity(useTilt, force[0] * 90 * tiltSensitivity, force[1] * 90 * tiltSensitivity);
            world.frame(dt, pos.x, pos.y, pos.width, pos.height);
            stepBuddy(dt, density, now);
            pet.invalidate();
            long delay = (jetpackFlying || jetpackLanding) ? 24 : (emotion.equals("dormindo") && !useTilt ? 200 : (Math.abs(vx) < 2 && Math.abs(vy) < 2 && !dragging ? 66 : 33));
            ui.postDelayed(this, delay);
        }
    };
    private android.graphics.Rect currentScreenBounds() {
        if (Build.VERSION.SDK_INT >= 30) return wm.getCurrentWindowMetrics().getBounds();
        android.util.DisplayMetrics metrics = new android.util.DisplayMetrics();
        wm.getDefaultDisplay().getMetrics(metrics);
        return new android.graphics.Rect(0, 0, metrics.widthPixels, metrics.heightPixels);
    }

    private boolean toggleJetpackEquipped(Boolean forceEquip) {
        try {
            SharedPreferences apPrefs = getSharedPreferences("appearance_" + petId, 0);
            JSONObject layers = new JSONObject();
            String raw = apPrefs.getString("layers_json", "");
            if (!raw.isEmpty()) {
                layers = new JSONObject(raw);
            } else {
                JSONObject cur = Characters.appearance(this, petId).optJSONObject("acessorios");
                if (cur != null) {
                    java.util.Iterator<String> it = cur.keys();
                    while (it.hasNext()) {
                        String k = it.next();
                        layers.put(k, cur.optString(k, Characters.defaultAccessoryColor(k)));
                    }
                }
            }
            boolean has = layers.has("jetpack");
            boolean want = forceEquip == null ? !has : forceEquip;
            if (want) layers.put("jetpack", Characters.defaultAccessoryColor("jetpack"));
            else {
                layers.remove("jetpack");
                jetpackFlying = false;
                jetpackLanding = false;
                if (pet != null) pet.jetpackThrust = 0f;
            }
            apPrefs.edit().putString("layers_json", layers.toString()).remove("item").apply();
            if (pet != null) pet.appearance(Characters.appearance(this, petId));
            return want;
        } catch (Exception ignored) {
            return false;
        }
    }

    private void triggerJetpackFlight(boolean autoEquip) {
        if (closed || !running || playing || pet == null) return;
        if (!pet.hasJetpack()) {
            if (!autoEquip) return;
            toggleJetpackEquipped(true);
        }
        if (fixed) setFixed(false);
        long now = SystemClock.uptimeMillis();
        android.graphics.Rect b = currentScreenBounds();
        int maxX = Math.max(1, b.width() - pos.width);
        int maxY = Math.max(1, b.height() - pos.height - 36);
        if (autoEquip) jetpackFuel = Math.max(jetpackFuel, 0.78f);
        double dur = "hiperativo".equals(mobilityMode) ? (5.0 + Math.random() * 4.0)
                : "calmo".equals(mobilityMode) ? (3.0 + Math.random() * 2.5)
                : (4.0 + Math.random() * 3.5);
        jetpackFlying = true;
        jetpackLanding = false;
        jetpackUntil = now + (long) (dur * 1000.0);
        jetpackTargetX = (float) (Math.random() * maxX);
        jetpackTargetY = (float) (maxY * (0.12 + Math.random() * 0.45));
        vy = -190f * getResources().getDisplayMetrics().density;
        pet.clearDrama();
        pet.jetpackThrust = 1f;
        pet.emitJetpackExhaust(1f);
        SoundEngine.play(this, "jetpack");
        event("plus:jetpack_flight");
    }

    private void clamp() {
        if (pet == null || !pet.isAttachedToWindow()||playing) return;
        android.graphics.Rect bounds;
        if (Build.VERSION.SDK_INT >= 30) bounds = wm.getCurrentWindowMetrics().getBounds();
        else { android.util.DisplayMetrics metrics = new android.util.DisplayMetrics(); wm.getDefaultDisplay().getMetrics(metrics); bounds = new android.graphics.Rect(0, 0, metrics.widthPixels, metrics.heightPixels); }
        int maxX = Math.max(0, bounds.width() - pos.width), maxY = Math.max(0, bounds.height() - pos.height - 36);
        world.bounds(bounds.width(),bounds.height());
        if (pos.x <= 0 || pos.x >= maxX) { impact(vx); vx = -vx*.7f; xFloat=Math.max(0,Math.min(maxX,pos.x)); }
        if (pos.y >= maxY) { impact(vy); vy=tiltEnabled?-Math.abs(vy)*.4f:(vy>100?-vy*.3f:0); yFloat=maxY; }
        if(pos.y<0){impact(vy);vy=Math.abs(vy)*.5f;yFloat=0;}
        pos.x = Math.max(0, Math.min(maxX, pos.x)); pos.y = Math.max(0, Math.min(maxY, pos.y));
        try { wm.updateViewLayout(pet, pos); } catch (IllegalArgumentException ignored) { }
    }
    private void applySettings() {
        android.content.SharedPreferences prefs=getSharedPreferences("pet",0);
        boolean nextFixed=prefs.getBoolean("fixed",false);if(nextFixed!=fixed){vx=vy=0;xFloat=pos.x;yFloat=pos.y;if(pet!=null)pet.bodyAngle=0;}fixed=nextFixed;
        float scale=prefs.getInt("size",100)/100f, density=getResources().getDisplayMetrics().density;
        pos.width=Math.round(150*density*scale);pos.height=Math.round(122*density*scale);
        userSpeed=prefs.getInt("speed",100)/100f;
        mobilityMode=prefs.getString("mobility_mode","ativo");
        tiltEnabled=prefs.getBoolean("tilt",false);
        tiltSensitivity=prefs.getInt("sensitivity",100)/100f;
        updateMotion();
    }
    private void startArcade(){
        if(closed||!running||playing||pet==null)return;
        beforeGameX=pos.x;beforeGameY=pos.y;storePosition();pressed=dragging=false;vx=vy=0;quickMenu.dismiss();world.clearMessage();world.show(false);playing=true;updateMotion();
        arcade=new BrickGameOverlay(this,wm,pet,(x,y,w,h)->{if(closed||!playing)return;pos.x=x;pos.y=y;pos.width=w;pos.height=h;xFloat=x;yFloat=y;if(pet.isAttachedToWindow())try{wm.updateViewLayout(pet,pos);}catch(IllegalArgumentException ignored){}},this::finishArcade,value->event(value.equals("restart")?"game_start":"game_"+value));
        if(!arcade.show()){finishArcade();android.widget.Toast.makeText(this,"Não foi possível abrir o jogo. Confira a permissão de sobreposição.",android.widget.Toast.LENGTH_LONG).show();return;}
        try{if(pet.isAttachedToWindow())wm.removeView(pet);wm.addView(pet,pos);}catch(RuntimeException error){arcade.close();return;}
        event("release");event("game_start");
    }
    private void finishArcade(){
        playing=false;arcade=null;pos.x=beforeGameX;pos.y=beforeGameY;xFloat=pos.x;yFloat=pos.y;vx=vy=0;pet.setScaleX(1);pet.setScaleY(1);pet.bodyAngle=0;pet.caressing=false;
        if(closed)return;
        applySettings();try{if(!pet.isAttachedToWindow())wm.addView(pet,pos);clamp();}catch(RuntimeException error){fail(error);return;}
        pet.emotion=emotion;pet.notebook=notebook;pet.corner=inCorner;world.show(screenOn);updateMotion();storePosition();event("game_end");
    }
    private void setFixed(boolean enabled){
        getSharedPreferences("pet",0).edit().putBoolean("fixed",enabled).apply();
        vx=vy=0;xFloat=pos.x;yFloat=pos.y;storePosition();applySettings();
        android.widget.Toast.makeText(this,enabled?"Posição fixa. Arraste para escolher outro lugar.":"Posição solta. Movimento normal restaurado.",android.widget.Toast.LENGTH_SHORT).show();
    }
    private int displayRotation(){return wm.getDefaultDisplay().getRotation();}
    private void updateMotion(){if(motion!=null){if(tiltEnabled&&screenOn&&!closed&&!playing)motion.start();else motion.stop();}}
    private void impact(float velocity){
        if(Math.abs(velocity)>350*getResources().getDisplayMetrics().density && SystemClock.uptimeMillis()-lastImpact>800){lastImpact=SystemClock.uptimeMillis();event("impact");}
    }
    private void storePosition() { if (pos != null) getSharedPreferences("pet", 0).edit().putInt("x", pos.x).putInt("y", pos.y).apply(); }
    private void fail(Exception e) {
        android.util.Log.e("Pestinha", "Pet failed", e);
        getSharedPreferences("pet", 0).edit().putString("error", String.valueOf(e.getMessage())).apply(); stopSelf();
    }
    @Override public void onConfigurationChanged(Configuration c) { super.onConfigurationChanged(c); pressed=dragging=false; if(quickMenu!=null)quickMenu.dismiss(); if(motion!=null)motion.resetCalibration();if(playing&&arcade!=null)arcade.resized();else clamp(); }
    @Override public int onStartCommand(Intent i, int flags, int id) {
        if (i != null && "stop".equals(i.getAction())) stopSelf();
        else if(i!=null&&"ball".equals(i.getAction())&&world!=null) world.toggleBall(pos.x,pos.y);
        else if(i!=null&&"calibrate".equals(i.getAction())&&motion!=null){motion.calibrate(displayRotation());vx=vy=0;}
        else if(i!=null&&"reset_tilt".equals(i.getAction())&&motion!=null){motion.resetCalibration();vx=vy=0;}
        else if(i!=null&&"settings".equals(i.getAction())) { if(!playing){applySettings();clamp();} }
        else if(i!=null&&"arcade".equals(i.getAction()))startArcade();
        else if(i!=null&&"slingshot".equals(i.getAction()))startSlingshot();
        else if(i!=null&&"bughunt".equals(i.getAction()))startBugHunt();
        else if(i!=null&&"dance".equals(i.getAction())){if(pet!=null)pet.startDance(5000);SoundEngine.play(this,"dance");event("dance");}
        else if(i!=null&&"jetpack_fly".equals(i.getAction())){triggerJetpackFlight(true);}
        else if(i!=null&&"jetpack_toggle".equals(i.getAction())){boolean on=toggleJetpackEquipped(null);android.widget.Toast.makeText(this,on?"Jetpack Voador equipado!":"Jetpack guardado.",android.widget.Toast.LENGTH_SHORT).show();}
        else if(i!=null&&"ninja".equals(i.getAction())){if(pet!=null)pet.startNinja(4500);SoundEngine.play(this,"ninja");event("ninja");}
        else if(i!=null&&"drama".equals(i.getAction())){if(pet!=null)pet.startDrama(5500);SoundEngine.play(this,"drama");event("drama");}
        else if(i!=null&&"caress_notif".equals(i.getAction())){if(pet!=null){pet.clearDrama();pet.emitParticles("hearts",8);}SoundEngine.play(this,"caress");event("caress");refreshLockscreenNotification("Carinho recebido na tela bloqueada! Dopamina lá em cima!");}
        else if(i!=null&&"joke_notif".equals(i.getAction())){postJokeToNotification();}
        else if(i!=null&&"duo".equals(i.getAction()))toggleDuo(i.getStringExtra("buddy"));
        else if(i!=null&&"portal_out".equals(i.getAction())){if(pet!=null)pet.startPortal(true,1100);SoundEngine.play(this,"portal");}
        else if(i!=null&&"portal_in".equals(i.getAction())){if(pet!=null){try{pet.appearance(Characters.appearance(this,MemoryActivity.petId(this)));}catch(Exception ignored){}pet.startPortal(false,1100);}SoundEngine.play(this,"portal");}
        else if(i!=null&&i.getAction()!=null&&i.getAction().startsWith("protest_demo:")&&world!=null){if(!playing){String text=petId.equals("mimir")?"Hmpf. Exijo um descanso!":petId.equals("jorge")?"Meu retorno é um carinho!":petId.equals("luna")?"Mais carinho, por favor!":petId.equals("lula")?"Companheiro, cadê meu carinho?":"Cadê minha bolinha?";world.sign(text,i.getAction().substring("protest_demo:".length()),pos.x,pos.y,()->{});}}
        else if(i!=null&&"appearance".equals(i.getAction())){try{pet.appearance(Characters.appearance(this,petId));}catch(Exception ignored){}}
        else if(i!=null&&"export".equals(i.getAction())&&worker!=null){
            String uri=i.getStringExtra("uri");worker.post(()->{save();try{
                MemoryActivity.backup(this,android.net.Uri.parse(uri));ui.post(()->android.widget.Toast.makeText(this,"Backup salvo.",android.widget.Toast.LENGTH_LONG).show());
            }catch(Exception e){ui.post(()->android.widget.Toast.makeText(this,"Erro no backup: "+e.getMessage(),android.widget.Toast.LENGTH_LONG).show());}});
        }
        else if (i != null && i.getAction() != null) event(i.getAction());
        return START_NOT_STICKY;
    }
    private void startSlingshot() {
        if (closed || !running || playing || pet == null) return;
        quickMenu.dismiss();
        world.clearMessage();
        world.show(false);
        playing = true;
        pet.setVisibility(View.INVISIBLE);
        if (buddyPet != null) buddyPet.setVisibility(View.INVISIBLE);
        try {
            JSONObject ap = Characters.appearance(this, petId);
            slingshot = new SlingshotGameOverlay(this, wm, petId, ap, new SlingshotGameOverlay.Listener() {
                @Override public void onGameEvent(String kind) { event(kind); }
                @Override public void onClosed(int bestScore) {
                    playing = false;
                    slingshot = null;
                    if (!closed) {
                        pet.setVisibility(screenOn ? View.VISIBLE : View.INVISIBLE);
                        if (buddyPet != null) buddyPet.setVisibility(screenOn ? View.VISIBLE : View.INVISIBLE);
                        world.show(screenOn);
                        event("game_end");
                    }
                }
            });
            slingshot.show();
            event("game_start");
        } catch (Exception e) {
            playing = false;
            pet.setVisibility(View.VISIBLE);
            world.show(screenOn);
        }
    }

    private Notification buildPetNotification(String quote) {
        PendingIntent panel = PendingIntent.getActivity(this, 0, new Intent(this, MainActivity.class), PendingIntent.FLAG_IMMUTABLE);
        PendingIntent stop = PendingIntent.getService(this, 1, new Intent(this, PetService.class).setAction("stop"), PendingIntent.FLAG_IMMUTABLE);
        PendingIntent caressAct = PendingIntent.getService(this, 2, new Intent(this, PetService.class).setAction("caress_notif"), PendingIntent.FLAG_IMMUTABLE);
        PendingIntent jokeAct = PendingIntent.getService(this, 3, new Intent(this, PetService.class).setAction("joke_notif"), PendingIntent.FLAG_IMMUTABLE);
        PendingIntent liveLock = PendingIntent.getActivity(this, 4, new Intent(this, LockScreenActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP), PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        boolean richLock = getSharedPreferences("pet", 0).getBoolean("lockscreen_notif", true);
        String title = Characters.name(this, petId) + " • " + emotion + " (" + Math.round(energy * 100) + "%)";
        Notification.Builder nb = new Notification.Builder(this, "pet")
                .setSmallIcon(org.pestinha.android.R.drawable.ic_notification)
                .setContentTitle(title)
                .setContentText(quote)
                .setStyle(new Notification.BigTextStyle().bigText(quote))
                .setVisibility(richLock ? Notification.VISIBILITY_PUBLIC : Notification.VISIBILITY_PRIVATE)
                .setContentIntent(panel)
                .setOngoing(true)
                .addAction(new Notification.Action.Builder(null, "Carinho", caressAct).build())
                .addAction(new Notification.Action.Builder(null, "Piada", jokeAct).build())
                .addAction(new Notification.Action.Builder(null, "Tela Viva", liveLock).build())
                .addAction(new Notification.Action.Builder(null, "Recolher", stop).build());
        return nb.build();
    }

    private void refreshLockscreenNotification(String quote) {
        lastNotifQuote = quote;
        try {
            NotificationManager nm = getSystemService(NotificationManager.class);
            if (nm != null) nm.notify(1, buildPetNotification(quote));
        } catch (Throwable ignored) {}
    }

    private void postJokeToNotification() {
        if (worker == null || closed) return;
        worker.post(() -> {
            try {
                java.io.File mem = new java.io.File(getFilesDir(), "memory/" + petId);
                JSONObject res = new JSONObject(PythonBridge.module(this).callAttr("comedy_joke_api", mem.getAbsolutePath(), petId, "").toString());
                String txt = res.optString("texto", "Oi! Estou de olho na tela bloqueada!");
                ui.post(() -> {
                    SoundEngine.play(this, "caress");
                    refreshLockscreenNotification(txt);
                });
            } catch (Exception ignored) {}
        });
    }

    private void startBugHunt() {
        if (closed || !running || playing || pet == null) return;
        quickMenu.dismiss();
        world.clearMessage();
        world.show(false);
        playing = true;
        pet.setVisibility(View.INVISIBLE);
        if (buddyPet != null) buddyPet.setVisibility(View.INVISIBLE);
        try {
            bugHunt = new BugHuntOverlay(this, wm, new BugHuntOverlay.Listener() {
                @Override public void onBugCaught(int points) { event("bug_caught"); }
                @Override public void onClosed(int score, int caught) {
                    playing = false;
                    bugHunt = null;
                    if (!closed) {
                        pet.setVisibility(screenOn ? View.VISIBLE : View.INVISIBLE);
                        if (buddyPet != null) buddyPet.setVisibility(screenOn ? View.VISIBLE : View.INVISIBLE);
                        world.show(screenOn);
                        event("game_end");
                        if (caught > 0) world.message("Caça-Bugs: " + caught + " bugs (" + score + " pts)!", false, pos.x, pos.y, () -> {});
                    }
                }
            });
            bugHunt.show();
            event("game_start");
        } catch (Exception e) {
            playing = false;
            pet.setVisibility(View.VISIBLE);
            world.show(screenOn);
        }
    }

    private void toggleDuo(String requestedBuddy) {
        if (duoActive && (requestedBuddy == null || requestedBuddy.equals(buddyId))) {
            stopDuo();
            android.widget.Toast.makeText(this, "Modo Duo desligado.", android.widget.Toast.LENGTH_SHORT).show();
            return;
        }
        stopDuo();
        java.util.List<String> ids = Characters.allIds(this);
        String chosen = requestedBuddy;
        if (chosen == null || chosen.equals(petId)) {
            for (String candidate : ids) { if (!candidate.equals(petId)) { chosen = candidate; break; } }
        }
        if (chosen == null || chosen.equals(petId)) return;
        final String partnerId = Characters.normalize(this, chosen);
        buddyId = partnerId;
        float density = getResources().getDisplayMetrics().density;
        buddyPet = new PetView(this);
        buddyPet.jorge = partnerId.equals("jorge");
        buddyPos = new WindowManager.LayoutParams((int) (130 * density), (int) (106 * density),
                WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
                WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE, PixelFormat.TRANSLUCENT);
        buddyPos.gravity = Gravity.TOP | Gravity.LEFT;
        buddyX = Math.max(20, pos.x + 120);
        buddyY = pos.y;
        buddyPos.x = Math.round(buddyX);
        buddyPos.y = Math.round(buddyY);
        buddyPet.setOnClickListener(v -> {
            buddyPet.emitParticles("hearts", 5);
            SoundEngine.play(this, "poke");
            buddyVy = -260 * density;
        });
        try {
            wm.addView(buddyPet, buddyPos);
            duoActive = true;
            nextDuoChat = SystemClock.uptimeMillis() + 5000;
            event("plus:duo_start");
            SoundEngine.play(this, "achievement");
            worker.post(() -> {
                try {
                    String def = Characters.definition(this, partnerId).toString();
                    JSONObject ap = Characters.appearance(this, partnerId);
                    buddyBrain = Python.getInstance().getModule("android_brain").get("AndroidBrain")
                            .call(new java.io.File(getFilesDir(), "memory/" + partnerId).toString(), def);
                    ui.post(() -> {
                        if (buddyPet != null && !closed) {
                            buddyPet.appearance(ap);
                            buddyPet.emitParticles("stars", 8);
                            if (world != null) world.message(Characters.name(this, partnerId) + " chegou no Modo Duo!", false, buddyPos.x, buddyPos.y, () -> {});
                        }
                    });
                } catch (Exception ignored) {}
            });
        } catch (RuntimeException e) {
            stopDuo();
        }
    }

    private void stepBuddy(float dt, float density, long now) {
        if (!duoActive || buddyPet == null || buddyPos == null || !buddyPet.isAttachedToWindow()) return;
        android.graphics.Rect bounds;
        if (Build.VERSION.SDK_INT >= 30) bounds = wm.getCurrentWindowMetrics().getBounds();
        else { android.util.DisplayMetrics m = new android.util.DisplayMetrics(); wm.getDefaultDisplay().getMetrics(m); bounds = new android.graphics.Rect(0, 0, m.widthPixels, m.heightPixels); }
        int maxX = Math.max(0, bounds.width() - buddyPos.width), maxY = Math.max(0, bounds.height() - buddyPos.height - 36);
        float dx = (pos.x + 110 * density) - buddyX;
        if (Math.abs(dx) > 65 * density) buddyVx += Math.max(-140 * density, Math.min(140 * density, dx * 0.7f)) * dt;
        buddyVx *= Math.pow(0.85, dt * 10);
        buddyVy += 420 * density * dt;
        buddyX += buddyVx * dt;
        buddyY += buddyVy * dt;
        if (buddyX < 0) { buddyX = 0; buddyVx = Math.abs(buddyVx) * 0.7f; }
        if (buddyX > maxX) { buddyX = maxX; buddyVx = -Math.abs(buddyVx) * 0.7f; }
        if (buddyY > maxY) { buddyY = maxY; buddyVy = 0; }
        buddyPos.x = Math.round(buddyX);
        buddyPos.y = Math.round(buddyY);
        try { wm.updateViewLayout(buddyPet, buddyPos); } catch (IllegalArgumentException ignored) {}
        buddyPet.invalidate();
        if (now >= nextDuoChat && Math.hypot(pos.x - buddyX, pos.y - buddyY) < 220 * density && world != null && !playing) {
            nextDuoChat = now + 22000;
            buddyPet.emitParticles("hearts", 4);
            world.message(Characters.name(this, buddyId) + " acenou para " + Characters.name(this, petId) + "!", false, buddyPos.x, buddyPos.y, () -> {});
        }
    }

    private void stopDuo() {
        duoActive = false;
        if (buddyPet != null) {
            try { if (buddyPet.isAttachedToWindow()) wm.removeView(buddyPet); } catch (Throwable ignored) {}
            buddyPet = null;
        }
        final PyObject oldBuddy = buddyBrain;
        buddyBrain = null;
        buddyId = null;
        if (oldBuddy != null && worker != null) {
            worker.post(() -> { try { oldBuddy.callAttr("save"); } catch (Throwable ignored) {} });
        }
    }

    @Override public void onDestroy() {
        if(instance==this)instance=null;
        closed = true; running = false;if(arcade!=null)arcade.close();if(slingshot!=null)slingshot.close();stopDuo();playing=false;ui.removeCallbacksAndMessages(null); storePosition();
        PetWidgetProvider.refreshAll(this);
        if (receiverRegistered) unregisterReceiver(screen);
        if(usageMonitor!=null)usageMonitor.stop();if(newsMonitor!=null)newsMonitor.stop();
        if(motion!=null)motion.stop();
        if(quickMenu!=null)quickMenu.dismiss();
        if(world!=null)world.close();
        if (pet != null && pet.isAttachedToWindow()) wm.removeView(pet);
        if (worker != null) { worker.removeCallbacks(tick); worker.post(() -> { save(); busy=false; thread.quitSafely(); }); } else busy=false;
        stopForeground(STOP_FOREGROUND_REMOVE); super.onDestroy();
    }
    @Override public IBinder onBind(Intent i) { return null; }
}
