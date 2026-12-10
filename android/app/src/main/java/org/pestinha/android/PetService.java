package org.pestinha.android;

import android.app.*;
import android.content.*;
import android.content.pm.ServiceInfo;
import android.content.res.Configuration;
import android.graphics.PixelFormat;
import android.graphics.Rect;
import android.os.*;
import android.provider.Settings;
import android.view.*;
import com.chaquo.python.*;
import com.chaquo.python.android.AndroidPlatform;
import org.json.JSONObject;

public class PetService extends Service {
    private static volatile PetService instance;

    static void assistantNotice(String text, String event) {
        PetService service = instance;
        if (service == null || service.closed) return;
        if (event != null) service.event(event);
        if (playing) return;
        String spoken = Characters.speak(service, text);
        service.ui.post(() -> {
            if (!service.closed && service.world != null && service.screenOn) {
                lastNoticeAt = SystemClock.uptimeMillis();
                service.world.message(spoken, false, service.pos.x, service.pos.y, () -> {});
            }
        });
    }

    private static volatile long lastNoticeAt = 0;

    static void newsSettingsChanged() {
        PetService service = instance;
        if (service != null) service.ui.post(() -> {
            if (!service.closed && service.newsMonitor != null) service.newsMonitor.update(service.screenOn);
        });
    }

    static void newsNotice(JSONObject row, String generation, boolean manual) {
        PetService service = instance;
        if (service == null || service.closed) return;
        service.ui.post(() -> {
            if (service.closed || playing || !running || service.world == null || !service.screenOn
                    || !UsageRepository.interactive(service) || InterestsDialog.visible
                    || !generation.equals(NewsRepository.generation(service))) return;
            if (!manual && (!NewsRepository.prefs(service).getBoolean("radarAuto", false)
                    || service.pressed || service.dragging
                    || (service.quickMenu != null && service.quickMenu.isShowing())
                    || SystemClock.uptimeMillis() - lastNoticeAt < 30000)) return;
            if (!manual && NewsRepository.candidate(service, System.currentTimeMillis()) == null) return;
            NewsRepository.shown(service, row);
            lastNoticeAt = SystemClock.uptimeMillis();
            service.world.messageAction(
                    NewsRepository.message(service, row).replace("\nToque para ler a notícia.", ""),
                    false, service.pos.x, service.pos.y, () -> {}, "Ler notícia",
                    () -> service.startActivity(new Intent(service, NewsActivity.class)
                            .putExtra("article", row.toString()).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
            );
        });
    }

    static void taskNotice(String text, String taskId, boolean create) {
        PetService service = instance;
        if (service == null || service.closed) return;
        service.ui.post(() -> {
            if (service.closed || playing || service.world == null || !service.screenOn
                    || service.getSystemService(KeyguardManager.class).isKeyguardLocked()) return;
            lastNoticeAt = SystemClock.uptimeMillis();
            service.world.message(text, false, service.pos.x, service.pos.y,
                    () -> service.startActivity(new Intent(service, TaskActivity.class)
                            .putExtra("task", taskId).putExtra("new", create).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)));
        });
    }

    private final Runnable taskInvitation = new Runnable() {
        public void run() {
            if (closed) return;
            if (running && !playing && screenOn && world != null
                    && !getSystemService(KeyguardManager.class).isKeyguardLocked()
                    && Tasks.invitationDue(PetService.this, System.currentTimeMillis())) {
                Tasks.prefs(PetService.this).edit().putLong("invitedAt", System.currentTimeMillis()).apply();
                taskNotice(TaskActivity.invitation(), null, true);
            }
            ui.postDelayed(this, 60000);
        }
    };

    static void usageSettingsChanged() {
        PetService service = instance;
        if (service != null) service.ui.post(() -> {
            if (!service.closed && service.usageMonitor != null) service.usageMonitor.update(service.screenOn);
        });
    }

    public static volatile boolean running = false, busy = false, playing = false;
    public static volatile String liveSnapshot = "";
    public static volatile String emotion = "observando";
    public static volatile double energy = 1.0;
    public static volatile boolean duoActive = false;

    private final Handler ui = new Handler(Looper.getMainLooper());
    private HandlerThread thread;
    private Handler worker;
    private volatile PyObject brain;
    private WindowManager wm;
    private WindowManager.LayoutParams pos;
    private PetView pet;
    private PetWorld world;
    private UsageMonitor usageMonitor;
    private NewsMonitor newsMonitor;
    private QuickMenu quickMenu;
    private InteractiveCardOverlay interactiveCard;
    private PetMemeOverlay memeOverlay;
    private PetVoiceEngine voiceEngine;
    private final GameOverlayHost games = new GameOverlayHost();
    private final RoamController roam = new RoamController();
    private String lastNotifQuote = "Toque para abrir os controles ou use os botões abaixo na tela bloqueada.";
    private PetView buddyPet;
    private WindowManager.LayoutParams buddyPos;
    private volatile PyObject buddyBrain;
    private volatile int buddyGen = 0;
    private String buddyId;
    private float buddyX = 120, buddyY = 260, buddyVx = 40, buddyVy = 0;
    private int lastBuddyX = Integer.MIN_VALUE, lastBuddyY = Integer.MIN_VALUE;
    private long nextDuoChat = 0;
    private int beforeGameX, beforeGameY;
    private boolean menuOpenedByHold = false;
    private MotionSensors motion;
    private boolean tiltEnabled = false, fixed = false;
    private float tiltSensitivity = 1;
    private long lastImpact = 0;
    private String petId;
    private float xFloat, yFloat, userSpeed = 1;
    private int lastLayoutX = Integer.MIN_VALUE, lastLayoutY = Integer.MIN_VALUE;
    private int lastLayoutW = -1, lastLayoutH = -1;
    private String mobilityMode = "ativo";
    private long lastAction = 0;
    private boolean inCorner = false, notebook = false, caressingState = false;
    private volatile boolean closed = false, screenOn = true;
    private boolean dragging = false, pressed = false, receiverRegistered = false;
    private double speed = 20, drive = 0;
    private float vx = 0, vy = 0;
    private long lastFrame, lastSave, lastFullSnapshot, lastTickAt, screenOffAt;
    private int tickErrors = 0;

    private final BroadcastReceiver screen = new BroadcastReceiver() {
        public void onReceive(Context c, Intent i) {
            boolean nowOn = Intent.ACTION_SCREEN_ON.equals(i.getAction());
            screenOn = nowOn;
            updateMotion();
            if (usageMonitor != null) usageMonitor.update(screenOn);
            if (newsMonitor != null) newsMonitor.update(screenOn);
            if (!screenOn) {
                screenOffAt = SystemClock.elapsedRealtime();
                pressed = dragging = false;
                event("release");
                if (quickMenu != null) quickMenu.dismiss();
            }
            ui.removeCallbacks(frame);
            if (screenOn) {
                lastFrame = SystemClock.uptimeMillis();
                ui.post(frame);
            }
            games.onScreenChanged(screenOn);
            if (world != null) world.show(screenOn && !playing);
            if (pet != null) pet.setVisibility(screenOn && !playing ? View.VISIBLE : View.INVISIBLE);
            if (buddyPet != null) buddyPet.setVisibility(screenOn && !playing ? View.VISIBLE : View.INVISIBLE);
            if (worker != null) {
                worker.removeCallbacks(tick);
                worker.post(() -> {
                    if (brain != null) {
                        if (nowOn) {
                            long offMs = screenOffAt > 0 ? Math.max(0L, SystemClock.elapsedRealtime() - screenOffAt) : 0L;
                            screenOffAt = 0L;
                            if (offMs > 1000L) {
                                try { brain.callAttr("rest", offMs / 1000.0); } catch (Exception ignored) {}
                            }
                            try { brain.callAttr("event", "resume"); } catch (Exception ignored) {}
                            lastTickAt = SystemClock.uptimeMillis();
                            if (!closed) worker.post(tick);
                        } else {
                            try { brain.callAttr("event", "pause"); } catch (Exception ignored) {}
                            save(false);
                        }
                    }
                });
            }
        }
    };

    @Override public void onCreate() {
        super.onCreate();
        instance = this;
        busy = true;
        liveSnapshot = "";
        petId = MemoryActivity.petId(this);
        getSharedPreferences("pet", 0).edit().remove("error").apply();
        NotificationManager nm = getSystemService(NotificationManager.class);
        if (nm != null) {
            nm.createNotificationChannel(new NotificationChannel("pet", "Pet flutuante", NotificationManager.IMPORTANCE_LOW));
        }
        Notification note = buildPetNotification(lastNotifQuote);
        if (Build.VERSION.SDK_INT >= 34) startForeground(1, note, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE);
        else startForeground(1, note);
        if (!Settings.canDrawOverlays(this)) {
            busy = false;
            stopSelf();
            return;
        }
        wm = getSystemService(WindowManager.class);
        pet = new PetView(this);
        pet.jorge = petId.equals("jorge");
        world = new PetWorld(this, wm, this::event);
        usageMonitor = new UsageMonitor(this);
        newsMonitor = new NewsMonitor(this);
        quickMenu = new QuickMenu(this, wm, action -> {
            if (action.equals("stop")) stopSelf();
            else if (action.equals("pin")) setFixed(!fixed);
            else if (action.equals("petos")) startActivity(new Intent(this, PetComputerActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            else if (action.equals("backpack")) startActivity(new Intent(this, BackpackShopActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            else if (action.equals("news")) startActivity(new Intent(this, NewsActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            else if (action.equals("treat")) {
                worker.post(() -> {
                    try {
                        PyObject mod = PythonBridge.module(this);
                        String raw = mod.callAttr("inventory_api", MemoryActivity.directory(this).getAbsolutePath(), "take", "{\"item\":\"treat\"}").toString();
                        JSONObject r = new JSONObject(raw);
                        ui.post(() -> {
                            if (r.optBoolean("ok", false)) {
                                world.spawnTreat(pos.x + 80, pos.y - 20);
                                SoundEngine.play(this, "pickup");
                            } else {
                                android.widget.Toast.makeText(this, r.optString("message", "Sem petiscos no estoque!"), android.widget.Toast.LENGTH_SHORT).show();
                            }
                        });
                    } catch (Throwable ignored) {}
                });
            }
            else if (action.equals("poll")) requestInteractiveCard(null);
            else if (action.equals("jetpack")) triggerJetpackFlight(true);
            else if (action.equals("arcade")) startArcade();
            else if (action.equals("slingshot")) startSlingshot();
            else if (action.equals("bughunt")) startBugHunt();
            else if (action.equals("fun")) startActivity(new Intent(this, FunArcadeActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            else if (action.equals("brain")) startActivity(new Intent(this, BrainTricksActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            else if (action.equals("debug")) startActivity(new Intent(this, EmotionDebugActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            else if (action.equals("dance")) { if (pet != null) pet.startDance(5000); SoundEngine.play(this, "dance"); event("dance"); }
            else if (action.equals("duo")) toggleDuo(null);
            else if (action.equals("chat")) startActivity(new Intent(this, ChatActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            else if (action.equals("care")) startActivity(new Intent(this, CareActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            else if (action.equals("panel") || action.equals("memory") || action.equals("assistant")) {
                Class<?> screenCls = action.equals("panel") ? MainActivity.class : action.equals("memory") ? MemoryActivity.class : AssistantActivity.class;
                startActivity(new Intent(this, screenCls).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            } else if (action.equals("ball")) {
                world.toggleBall(pos.x, pos.y);
                event("ball_state:" + (world.ball != null ? "1" : "0"));
            }
            else {
                if (action.equals("caress")) { pet.clearDrama(); pet.triggerLivingAnim("purr_glow", 1500L); SoundEngine.play(this, "caress"); }
                event(action);
            }
        });
        interactiveCard = new InteractiveCardOverlay(this, wm);
        memeOverlay = new PetMemeOverlay(this, wm);
        voiceEngine = new PetVoiceEngine(this);
        voiceEngine.setPetId(petId);
        voiceEngine.setEnabled(getSharedPreferences("pet", 0).getBoolean("voice_enabled", true));
        voiceEngine.setAllowDynamicVolume(getSharedPreferences("pet", 0).getBoolean("voice_dynamic_vol", true));
        motion = new MotionSensors(this, () -> {
            if (!closed && !playing && !fixed && running && !dragging && !pressed && !inCorner && !notebook) {
                vy = -180 * getResources().getDisplayMetrics().density;
                event("motion");
            }
        });
        float density = getResources().getDisplayMetrics().density;
        pos = new WindowManager.LayoutParams((int) (150 * density), (int) (122 * density),
                WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
                WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE, PixelFormat.TRANSLUCENT);
        pos.gravity = Gravity.TOP | Gravity.LEFT;
        SharedPreferences prefs = getSharedPreferences("pet", 0);
        pos.x = prefs.getInt("x", 20);
        pos.y = prefs.getInt("y", 220);
        xFloat = pos.x;
        yFloat = pos.y;
        applySettings();
        try {
            wm.addView(pet, pos);
            clamp(true);
        } catch (RuntimeException e) {
            fail(e);
            return;
        }
        GestureDetector gestures = new GestureDetector(this, new GestureDetector.SimpleOnGestureListener() {
            @Override public boolean onDown(MotionEvent e) { return true; }
            @Override public boolean onSingleTapConfirmed(MotionEvent e) { SoundEngine.play(PetService.this, "poke"); event("poke"); return true; }
            @Override public boolean onDoubleTap(MotionEvent e) { pet.clearDrama(); pet.triggerLivingAnim("purr_glow", 1500L); SoundEngine.play(PetService.this, "caress"); event("caress"); return true; }
            @Override public void onLongPress(MotionEvent e) {
                if (!dragging && running) {
                    menuOpenedByHold = true;
                    vx = vy = 0;
                    pet.performHapticFeedback(HapticFeedbackConstants.LONG_PRESS);
                    quickMenu.show(pos.x, pos.y, pos.width, pos.height, emotion.equals("dormindo"), notebook, world.ball != null);
                }
            }
        });
        pet.setOnTouchListener(new View.OnTouchListener() {
            float x, y, previousX, previousY, flingX, flingY;
            long movedAt;
            int initialX, initialY;
            public boolean onTouch(View v, MotionEvent e) {
                if (playing && games.dispatchPetTouch(e)) return true;
                gestures.onTouchEvent(e);
                switch (e.getActionMasked()) {
                    case MotionEvent.ACTION_DOWN:
                        pressed = true;
                        x = e.getRawX();
                        y = e.getRawY();
                        initialX = pos.x;
                        initialY = pos.y;
                        vx = vy = 0;
                        dragging = false;
                        previousX = x;
                        previousY = y;
                        movedAt = e.getEventTime();
                        flingX = flingY = 0;
                        menuOpenedByHold = false;
                        if (quickMenu != null) quickMenu.dismiss();
                        event("press");
                        break;
                    case MotionEvent.ACTION_MOVE:
                        if (menuOpenedByHold) return true;
                        float dx = e.getRawX() - x, dy = e.getRawY() - y;
                        if (!dragging && Math.hypot(dx, dy) > ViewConfiguration.get(PetService.this).getScaledTouchSlop()) {
                            dragging = true;
                            roam.clearTarget();
                            event("drag");
                        }
                        if (dragging) {
                            long delta = e.getEventTime() - movedAt;
                            if (delta > 0) {
                                flingX = (e.getRawX() - previousX) * 1000 / delta;
                                flingY = (e.getRawY() - previousY) * 1000 / delta;
                            }
                            movedAt = e.getEventTime();
                            previousX = e.getRawX();
                            previousY = e.getRawY();
                            pos.x = initialX + (int) dx;
                            pos.y = initialY + (int) dy;
                            clamp(false);
                            xFloat = pos.x;
                            yFloat = pos.y;
                        }
                        break;
                    case MotionEvent.ACTION_UP:
                        if (!fixed && !menuOpenedByHold && dragging && e.getEventTime() - movedAt < 150
                                && Math.hypot(flingX, flingY) > 500 * density) {
                            vx = Math.max(-1500 * density, Math.min(1500 * density, flingX));
                            vy = Math.max(-1500 * density, Math.min(1500 * density, flingY));
                            event("throw");
                        }
                    case MotionEvent.ACTION_CANCEL:
                        event("release");
                        pressed = false;
                        dragging = false;
                        storePosition();
                        break;
                }
                return true;
            }
        });
        IntentFilter filter = new IntentFilter(Intent.ACTION_SCREEN_OFF);
        filter.addAction(Intent.ACTION_SCREEN_ON);
        if (Build.VERSION.SDK_INT >= 33) registerReceiver(screen, filter, Context.RECEIVER_NOT_EXPORTED);
        else registerReceiver(screen, filter);
        receiverRegistered = true;
        PowerManager pm = getSystemService(PowerManager.class);
        screenOn = pm == null || pm.isInteractive();
        updateMotion();
        usageMonitor.update(screenOn);
        newsMonitor.update(screenOn);
        thread = new HandlerThread("PestinhaBrain");
        thread.start();
        worker = new Handler(thread.getLooper());
        worker.post(() -> {
            try {
                if (!Python.isStarted()) Python.start(new AndroidPlatform(this));
                initBrainLocked(petId);
                lastTickAt = SystemClock.uptimeMillis();
                lastSave = lastTickAt;
                lastFullSnapshot = 0L;
                if (!closed) {
                    running = true;
                    if (screenOn) worker.post(tick);
                }
            } catch (Exception e) {
                ui.post(() -> fail(e));
            }
        });
        lastFrame = SystemClock.uptimeMillis();
        if (screenOn) ui.post(frame);
        ui.postDelayed(taskInvitation, 20000);
    }

    private void initBrainLocked(String targetId) throws Exception {
        if (voiceEngine != null) voiceEngine.setPetId(targetId);
        String definition = Characters.definition(this, targetId).toString();
        JSONObject appearance = Characters.appearance(this, targetId);
        ui.post(() -> {
            if (!closed && pet != null) {
                pet.jorge = targetId.equals("jorge");
                pet.appearance(appearance);
                PetWidgetProvider.refreshAll(PetService.this);
            }
        });
        PyObject prev = brain;
        if (prev != null) {
            try { prev.callAttr("save", true); } catch (Exception ignored) {}
            try { prev.callAttr("close"); } catch (Exception ignored) {}
        }
        String ramProfile = DeviceRamGuard.selectProfile(this);
        brain = Python.getInstance().getModule("android_brain").get("AndroidBrain")
                .call(new java.io.File(getFilesDir(), "memory/" + targetId).toString(), definition, ramProfile);
        SharedPreferences sp = getSharedPreferences("pet", 0);
        brain.callAttr("event", "context:" + sp.getString("context", "livre"));
        String customPetName = Characters.customName(this, targetId);
        if (!customPetName.isEmpty()) brain.callAttr("event", "rename_pet:" + customPetName);
        String owner = Characters.ownerName(this);
        if (!owner.isEmpty()) brain.callAttr("event", "owner_name:" + owner);
        String autLvl = sp.getString("autonomy_level", "full");
        brain.callAttr("event", "autonomy_level:" + autLvl);
        boolean cardsOn = sp.getBoolean("cards_enabled", true);
        brain.callAttr("event", "cards_enabled:" + (cardsOn ? "1" : "0"));
        if (sp.getBoolean("mischief", false)) brain.callAttr("event", "mischief");
        JSONObject focus = LocalAssistant.focus(this);
        if (focus != null && focus.optLong("when") > System.currentTimeMillis() && focus.optString("kind").equals("focus")) {
            brain.callAttr("event", "focus_start");
        }
        liveSnapshot = brain.callAttr("full_snapshot_json").toString();
    }

    private void reloadBrainState(boolean withPortalIn) {
        if (worker == null || closed) return;
        worker.post(() -> {
            try {
                String activeId = MemoryActivity.petId(this);
                if (!activeId.equals(petId) || brain == null) {
                    petId = activeId;
                    initBrainLocked(activeId);
                } else {
                    liveSnapshot = brain.callAttr("reload_from_disk").toString();
                    JSONObject ap = Characters.appearance(this, activeId);
                    ui.post(() -> {
                        if (!closed && pet != null) {
                            pet.jorge = activeId.equals("jorge");
                            pet.appearance(ap);
                        }
                    });
                }
                ui.post(() -> {
                    if (!closed && pet != null && withPortalIn) {
                        pet.startPortal(false, 1100);
                        SoundEngine.play(this, "portal");
                    }
                    PetWidgetProvider.refreshAll(this);
                });
            } catch (Exception e) {
                android.util.Log.e("Pestinha", "Reload failed", e);
            }
        });
    }

    private void event(String kind) {
        if (worker != null && !closed) worker.post(() -> {
            if (brain != null) {
                try {
                    brain.callAttr("event", kind);
                } catch (Exception e) {
                    android.util.Log.e("Pestinha", "Event failed: " + kind, e);
                }
            }
        });
    }

    private final Runnable tick = new Runnable() {
        public void run() {
            if (closed || !screenOn) return;
            try {
                long nowTick = SystemClock.uptimeMillis();
                double dt = lastTickAt > 0 ? Math.min(0.5, Math.max(0.05, (nowTick - lastTickAt) / 1000.0)) : 0.2;
                lastTickAt = nowTick;
                if (brain != null) {
                    JSONObject data = new JSONObject(brain.callAttr("tick_light", dt).toString());
                    if (nowTick - lastFullSnapshot >= 5000L || liveSnapshot.isEmpty()) {
                        liveSnapshot = brain.callAttr("full_snapshot_json").toString();
                        lastFullSnapshot = nowTick;
                    }
                    tickErrors = 0;
                    String next = data.getString("emotion");
                    double en = data.getDouble("energy");
                    double sp = data.getDouble("speed");
                    double dr = data.getDouble("drive");
                    ui.post(() -> {
                        if (closed) return;
                        boolean celebrate = next.equals("feliz") && !emotion.equals("feliz");
                        emotion = next;
                        energy = en;
                        speed = sp;
                        drive = dr;
                        caressingState = data.optBoolean("caressing");
                        if (!playing) {
                            pet.emotion = next;
                            pet.face(data.optJSONObject("face"), caressingState);
                        }
                        boolean wasCorner = inCorner;
                        inCorner = data.optBoolean("corner");
                        notebook = data.optBoolean("notebook");
                        if (!playing) {
                            pet.notebook = notebook;
                            pet.corner = inCorner;
                            pet.notebookTheme = data.optString("notebook_theme", pet.notebookTheme);
                            pet.hasUmbrella = data.optBoolean("has_umbrella", pet.hasUmbrella);
                            pet.hasScarf = data.optBoolean("has_scarf", pet.hasScarf);
                            String savedMood = getSharedPreferences("pet", 0).getString("weather_mood", "");
                            if (!savedMood.isEmpty()) pet.weatherFx = savedMood;
                        }
                        if (!playing && !fixed && inCorner && !wasCorner) {
                            Rect sc = ScreenBoundsHelper.usableBounds(PetService.this, wm);
                            pos.x = sc.left;
                            clamp(false);
                            xFloat = pos.x;
                            yFloat = pos.y;
                        }
                        if (!playing && celebrate && getSharedPreferences("pet", 0).getBoolean("fireworks", true)) {
                            world.fireworks(pos.x, pos.y);
                        }
                        JSONObject action = data.optJSONObject("action");
                        if (action != null && action.optLong("id") != lastAction) {
                            lastAction = action.optLong("id");
                            String kind = action.optString("kind");
                            if (!playing && kind.equals("care")) {
                                pet.emitParticles("hearts", 5);
                                SoundEngine.play(PetService.this, "care");
                                world.message(action.optString("text"), false, pos.x, pos.y, () -> {});
                            }
                            if (!playing && (kind.equals("achievement") || kind.equals("level_up"))) {
                                pet.emitParticles("stars", 10);
                                SoundEngine.play(PetService.this, "achievement");
                                world.message(action.optString("text"), false, pos.x, pos.y, () -> {});
                            }
                            if (!playing && kind.equals("sign")) {
                                pet.emitParticles("sparks", 5);
                                SoundEngine.play(PetService.this, "protest");
                                world.sign(action.optString("text"), action.optString("style", "placard"), pos.x, pos.y, () -> event("dismiss"));
                            }
                            if (!playing && (kind.equals("note") || kind.equals("image"))) {
                                world.message(action.optString("text"), kind.equals("image"), pos.x, pos.y, () -> event("dismiss"));
                            }
                            if (!playing && kind.equals("dream")) {
                                pet.emitParticles("stars", 10);
                                SoundEngine.play(PetService.this, "achievement");
                                world.message(action.optString("text"), false, pos.x, pos.y, () -> {});
                            }
                            if (!playing && kind.equals("living_anim")) {
                                String anim = action.optString("anim", "wave_hello");
                                long durMs = Math.round(action.optDouble("duration", 1.8) * 1000.0);
                                pet.triggerLivingAnim(anim, durMs);
                            }
                            if (!playing && kind.equals("interactive_card") && interactiveCard != null && !interactiveCard.isShowing()) {
                                JSONObject cardObj = action.optJSONObject("card");
                                if (cardObj != null) showInteractiveCardOverlay(cardObj);
                            }
                            if (!playing && kind.equals("meme_card") && memeOverlay != null) {
                                JSONObject specObj = action.optJSONObject("meme");
                                if (specObj != null) {
                                    memeOverlay.show(specObj, pos.x + pos.width / 2, pos.y, new PetMemeOverlay.Listener() {
                                        @Override public void onFeedback(JSONObject spec, boolean liked) {
                                            if (worker != null) worker.post(() -> {
                                                try {
                                                    PythonBridge.module(PetService.this).callAttr(
                                                            "free_expression_api",
                                                            MemoryActivity.directory(PetService.this).getAbsolutePath(),
                                                            "meme_feedback",
                                                            new JSONObject().put("template", spec.optString("template", "classic_meme")).put("liked", liked).toString()
                                                    );
                                                } catch (Throwable ignored) {}
                                            });
                                        }
                                        @Override public void onClosed(JSONObject spec) {}
                                    });
                                }
                            }
                            if (!playing && kind.equals("speak_voice") && voiceEngine != null) {
                                String spokenTxt = action.optString("text", "");
                                String dlv = action.optString("delivery", "normal");
                                voiceEngine.speak(spokenTxt, emotion, dlv);
                                if (!spokenTxt.isEmpty()) world.message(spokenTxt, false, pos.x, pos.y, () -> {});
                            }
                            if (!playing && kind.equals("auto_backpack")) {
                                String item = action.optString("item");
                                boolean take = "take".equals(action.optString("op"));
                                handleBackpackVisual(item, take);
                                SoundEngine.play(PetService.this, take ? "pickup" : "stow");
                                pet.emitParticles(take ? "stars" : "smoke", 6);
                                world.message(action.optString("text"), false, pos.x, pos.y, () -> {});
                            }
                            if (!playing && !fixed && kind.equals("roam")) {
                                Rect sc = ScreenBoundsHelper.usableBounds(PetService.this, wm);
                                float minX = sc.left;
                                float maxX = Math.max(minX + 1f, sc.right - pos.width);
                                roam.nudgeRoam(xFloat, minX, maxX, getResources().getDisplayMetrics().density, speed, userSpeed, mobilityMode, SystemClock.uptimeMillis());
                            }
                        }
                    });
                    PyObject curBuddy = buddyBrain;
                    if (duoActive && curBuddy != null && buddyPet != null) {
                        try {
                            JSONObject bd = new JSONObject(curBuddy.callAttr("tick_light", dt).toString());
                            ui.post(() -> {
                                if (buddyPet != null && !closed) {
                                    buddyPet.emotion = bd.optString("emotion", "observando");
                                    buddyPet.face(bd.optJSONObject("face"), bd.optBoolean("caressing"));
                                }
                            });
                        } catch (Exception ignored) {}
                    }
                }
                if (nowTick - lastSave > 60000L) {
                    save(false);
                    PetWidgetProvider.refreshAll(PetService.this);
                    lastSave = nowTick;
                }
                if (!closed && screenOn) worker.postDelayed(this, (playing || "dormindo".equals(emotion)) ? 1000L : 200L);
            } catch (Exception e) {
                tickErrors++;
                android.util.Log.e("Pestinha", "Tick error #" + tickErrors, e);
                if (tickErrors >= 3) {
                    ui.post(() -> fail(e));
                } else if (!closed && screenOn) {
                    worker.postDelayed(this, 1000);
                }
            }
        }
    };

    private void save(boolean force) {
        PyObject cur = brain;
        if (cur != null) {
            try { cur.callAttr("save", force); } catch (Exception e) { android.util.Log.e("Pestinha", "Saving memory", e); }
        }
    }

    private final Runnable frame = new Runnable() {
        public void run() {
            if (closed || pet == null || !screenOn) return;
            if (playing) {
                pet.invalidate();
                ui.postDelayed(this, 100);
                return;
            }
            long now = SystemClock.uptimeMillis();
            float dt = Math.min(0.05f, Math.max(0.008f, (now - lastFrame) / 1000f));
            lastFrame = now;
            boolean useTilt = tiltEnabled && motion != null && motion.active;
            if (fixed) {
                vx = vy = 0;
                xFloat = pos.x;
                yFloat = pos.y;
            }
            float density = getResources().getDisplayMetrics().density;
            float[] force = useTilt ? motion.force(displayRotation()) : new float[]{0, 0};
            if (!fixed && !dragging && !pressed && running && !inCorner && !notebook
                    && !quickMenu.isShowing() && (useTilt || !emotion.equals("dormindo"))) {
                Rect sc = ScreenBoundsHelper.usableBounds(PetService.this, wm);
                float minX = sc.left;
                float maxX = Math.max(minX + 1f, sc.right - pos.width);
                float minY = sc.top;
                float maxY = Math.max(minY + 1f, sc.bottom - pos.height);
                if (useTilt && !roam.jetpackFlying && !roam.jetpackLanding) {
                    pet.jetpackThrust = 0f;
                    vx = TiltPhysics.velocity(vx, force[0] * 90 * density * tiltSensitivity, dt, 650 * density);
                    vy = TiltPhysics.velocity(vy, force[1] * 90 * density * tiltSensitivity, dt, 650 * density);
                } else {
                    RoamController.StepOutput out = roam.step(
                            dt, xFloat, yFloat, vx, vy, minX, maxX, minY, maxY,
                            density, speed, drive, userSpeed, mobilityMode, emotion,
                            caressingState, pet.hasJetpack(), pet.jetpackThrust, now
                    );
                    vx = out.vx;
                    vy = out.vy;
                    pet.jetpackThrust = out.jetpackThrust;
                    if (out.emitExhaust) pet.emitJetpackExhaust(out.jetpackThrust);
                    if (out.autoLaunchedJetpack) {
                        pet.clearDrama();
                        SoundEngine.play(PetService.this, "jetpack");
                        event("plus:jetpack_flight");
                    }
                    float[] chase = world.chaseTarget();
                    if (chase != null) {
                        float dxC = chase[0] - (xFloat + pos.width / 2f);
                        float dyC = chase[1] - (yFloat + pos.height / 2f);
                        float dC = (float) Math.hypot(dxC, dyC);
                        if (dC > 24f * density) {
                            vx += (dxC / dC) * 460f * density * dt;
                            vx = Math.max(-280f * density, Math.min(280f * density, vx));
                            if (dyC < -36f * density && yFloat >= maxY - 12f * density) {
                                vy = -280f * density;
                            }
                        }
                    }
                }
                xFloat += vx * dt;
                yFloat += vy * dt;
                pos.x = Math.round(xFloat);
                pos.y = Math.round(yFloat);
                clamp(false);
            } else if (roam.jetpackFlying || roam.jetpackLanding) {
                roam.cancelFlight();
                pet.jetpackThrust = 0f;
            }
            pet.walkSpeed = (!fixed && !roam.jetpackFlying && !dragging) ? vx : 0f;
            float angle = roam.jetpackFlying ? Math.max(-16f, Math.min(16f, vx / Math.max(1f, 18f * density)))
                    : (!fixed && useTilt && !dragging && !pressed && !quickMenu.isShowing() ? motion.angle(displayRotation()) : 0f);
            pet.bodyAngle += (angle - pet.bodyAngle) * Math.min(1, dt * 8);
            world.gravity(useTilt, force[0] * 90 * tiltSensitivity, force[1] * 90 * tiltSensitivity);
            world.frame(dt, pos.x, pos.y, pos.width, pos.height);
            stepBuddy(dt, density, now);
            pet.invalidate();
            long delay = (roam.jetpackFlying || roam.jetpackLanding) ? 24
                    : (emotion.equals("dormindo") && !useTilt ? 200
                    : (Math.abs(vx) < 2 && Math.abs(vy) < 2 && !dragging ? 66 : 33));
            ui.postDelayed(this, delay);
        }
    };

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
                roam.cancelFlight();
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
        Rect sc = ScreenBoundsHelper.usableBounds(this, wm);
        float minX = sc.left;
        float maxX = Math.max(minX + 1f, sc.right - pos.width);
        float minY = sc.top;
        float maxY = Math.max(minY + 1f, sc.bottom - pos.height);
        roam.triggerFlight(minX, maxX, minY, maxY, mobilityMode, autoEquip, SystemClock.uptimeMillis());
        vy = -190f * getResources().getDisplayMetrics().density;
        pet.clearDrama();
        pet.jetpackThrust = 1f;
        pet.emitJetpackExhaust(1f);
        SoundEngine.play(this, "jetpack");
        event("plus:jetpack_flight");
    }

    private void clamp(boolean forceUpdate) {
        if (pet == null || !pet.isAttachedToWindow() || playing) return;
        Rect sc = ScreenBoundsHelper.usableBounds(this, wm);
        int minX = sc.left;
        int maxX = Math.max(minX, sc.right - pos.width);
        int minY = sc.top;
        int maxY = Math.max(minY, sc.bottom - pos.height);
        world.bounds(sc.right, sc.bottom);
        if (xFloat < minX) {
            xFloat = minX;
            if (vx < 0f) {
                impact(vx);
                vx = Math.abs(vx) * 0.7f;
            }
        } else if (xFloat > maxX) {
            xFloat = maxX;
            if (vx > 0f) {
                impact(vx);
                vx = -Math.abs(vx) * 0.7f;
            }
        }
        if (yFloat > maxY) {
            yFloat = maxY;
            if (vy > 0f) {
                if (vy > 120f && pet != null) pet.pulseSquash(1.16f, 0.86f);
                impact(vy);
                vy = tiltEnabled ? -Math.abs(vy) * 0.4f : (vy > 100f ? -vy * 0.3f : 0f);
            }
        } else if (yFloat < minY) {
            yFloat = minY;
            if (vy < 0f) {
                impact(vy);
                vy = Math.abs(vy) * 0.5f;
            }
        }
        pos.x = Math.max(minX, Math.min(maxX, Math.round(xFloat)));
        pos.y = Math.max(minY, Math.min(maxY, Math.round(yFloat)));
        if (forceUpdate || pos.x != lastLayoutX || pos.y != lastLayoutY
                || pos.width != lastLayoutW || pos.height != lastLayoutH) {
            lastLayoutX = pos.x;
            lastLayoutY = pos.y;
            lastLayoutW = pos.width;
            lastLayoutH = pos.height;
            try { wm.updateViewLayout(pet, pos); } catch (IllegalArgumentException ignored) {}
        }
    }

    private void applySettings() {
        SharedPreferences prefs = getSharedPreferences("pet", 0);
        boolean nextFixed = prefs.getBoolean("fixed", false);
        if (nextFixed != fixed) {
            vx = vy = 0;
            xFloat = pos.x;
            yFloat = pos.y;
            if (pet != null) pet.bodyAngle = 0;
        }
        fixed = nextFixed;
        float scale = prefs.getInt("size", 100) / 100f;
        float density = getResources().getDisplayMetrics().density;
        pos.width = Math.round(150 * density * scale);
        pos.height = Math.round(122 * density * scale);
        userSpeed = prefs.getInt("speed", 100) / 100f;
        mobilityMode = prefs.getString("mobility_mode", "ativo");
        tiltEnabled = prefs.getBoolean("tilt", false);
        tiltSensitivity = prefs.getInt("sensitivity", 100) / 100f;
        updateMotion();
    }

    private void startArcade() {
        if (closed || !running || playing || pet == null) return;
        beforeGameX = pos.x;
        beforeGameY = pos.y;
        storePosition();
        pressed = dragging = false;
        vx = vy = 0;
        quickMenu.dismiss();
        world.clearMessage();
        world.show(false);
        playing = true;
        updateMotion();
        BrickGameOverlay ov = new BrickGameOverlay(this, wm, pet, (x, y, w, h) -> {
            if (closed || !playing) return;
            pos.x = x;
            pos.y = y;
            pos.width = w;
            pos.height = h;
            xFloat = x;
            yFloat = y;
            if (pet.isAttachedToWindow()) try { wm.updateViewLayout(pet, pos); } catch (IllegalArgumentException ignored) {}
        }, this::finishArcade, value -> event(value.equals("restart") ? "game_start" : "game_" + value));
        games.attachArcade(ov);
        if (!ov.show()) {
            finishArcade();
            android.widget.Toast.makeText(this, "Não foi possível abrir o jogo. Confira a permissão de sobreposição.", android.widget.Toast.LENGTH_LONG).show();
            return;
        }
        try {
            if (pet.isAttachedToWindow()) wm.removeView(pet);
            wm.addView(pet, pos);
        } catch (RuntimeException error) {
            ov.close();
            return;
        }
        event("release");
        event("game_start");
    }

    private void finishArcade() {
        playing = false;
        games.clearArcade();
        pos.x = beforeGameX;
        pos.y = beforeGameY;
        xFloat = pos.x;
        yFloat = pos.y;
        vx = vy = 0;
        pet.setScaleX(1);
        pet.setScaleY(1);
        pet.bodyAngle = 0;
        pet.caressing = false;
        if (closed) return;
        applySettings();
        try {
            if (!pet.isAttachedToWindow()) wm.addView(pet, pos);
            clamp(true);
        } catch (RuntimeException error) {
            fail(error);
            return;
        }
        pet.emotion = emotion;
        pet.notebook = notebook;
        pet.corner = inCorner;
        world.show(screenOn);
        updateMotion();
        storePosition();
        event("game_end");
    }

    private void setFixed(boolean enabled) {
        getSharedPreferences("pet", 0).edit().putBoolean("fixed", enabled).apply();
        vx = vy = 0;
        xFloat = pos.x;
        yFloat = pos.y;
        storePosition();
        applySettings();
        android.widget.Toast.makeText(this, enabled ? "Posição fixa. Arraste para escolher outro lugar." : "Posição solta. Movimento normal restaurado.", android.widget.Toast.LENGTH_SHORT).show();
    }

    private int displayRotation() {
        return wm.getDefaultDisplay().getRotation();
    }

    private void updateMotion() {
        if (motion != null) {
            if (tiltEnabled && screenOn && !closed && !playing) motion.start();
            else motion.stop();
        }
    }

    private void impact(float velocity) {
        if (Math.abs(velocity) > 350 * getResources().getDisplayMetrics().density
                && SystemClock.uptimeMillis() - lastImpact > 800) {
            lastImpact = SystemClock.uptimeMillis();
            event("impact");
        }
    }

    private void storePosition() {
        if (pos != null) getSharedPreferences("pet", 0).edit().putInt("x", pos.x).putInt("y", pos.y).apply();
    }

    private void fail(Exception e) {
        android.util.Log.e("Pestinha", "Pet failed", e);
        getSharedPreferences("pet", 0).edit().putString("error", String.valueOf(e.getMessage())).apply();
        stopSelf();
    }

    @Override public void onConfigurationChanged(Configuration c) {
        super.onConfigurationChanged(c);
        pressed = dragging = false;
        if (quickMenu != null) quickMenu.dismiss();
        if (motion != null) motion.resetCalibration();
        if (playing) games.onConfigurationChanged();
        else clamp(true);
    }

    private void handleBackpackVisual(String item, boolean take) {
        if (world == null || pos == null) return;
        if ("ball".equals(item)) {
            if (take && world.ball == null) world.toggleBall(pos.x, pos.y);
            else if (!take && world.ball != null) world.toggleBall(pos.x, pos.y);
        } else if ("laser".equals(item)) {
            world.setLaserVisible(take, pos.x + 80, pos.y - 40);
        } else if ("music_box".equals(item)) {
            world.setMusicBoxVisible(take, pos.x + 70, pos.y + 30);
        } else if ("treat".equals(item) && take) {
            world.spawnTreat(pos.x + 80, pos.y - 30);
        } else if ("jetpack".equals(item)) {
            toggleJetpackEquipped(take);
            if (take) triggerJetpackFlight(false);
        } else if ("notebook".equals(item) && pet != null) {
            notebook = take;
            pet.notebook = take;
            pet.invalidate();
        }
    }

    @Override public int onStartCommand(Intent i, int flags, int id) {
        String action = i != null ? i.getAction() : null;
        if ("stop".equals(action)) stopSelf();
        else if ("ball".equals(action) && world != null) { world.toggleBall(pos.x, pos.y); event("ball_state:" + (world.ball != null ? "1" : "0")); }
        else if ("backpack_take".equals(action)) { handleBackpackVisual(i.getStringExtra("item"), true); }
        else if ("backpack_stow".equals(action)) { handleBackpackVisual(i.getStringExtra("item"), false); }
        else if ("weather_fx".equals(action) && pet != null) {
            pet.weatherFx = i.getStringExtra("mood");
            pet.invalidate();
            String sum = i.getStringExtra("summary");
            if (sum != null && !sum.isEmpty() && world != null) world.message(sum, false, pos.x, pos.y, () -> {});
        } else if ("shop_sync".equals(action) && pet != null) {
            pet.notebookTheme = i.getStringExtra("theme") != null ? i.getStringExtra("theme") : pet.notebookTheme;
            pet.hasUmbrella = i.getBooleanExtra("umbrella", pet.hasUmbrella);
            pet.hasScarf = i.getBooleanExtra("scarf", pet.hasScarf);
            pet.starFxEnabled = i.getBooleanExtra("stars", pet.starFxEnabled);
            pet.invalidate();
        }
        else if (action != null && action.startsWith("anim:") && pet != null) {
            String animName = action.substring(5);
            pet.triggerLivingAnim(animName, 1800L);
            if ("celebrate".equals(animName)) SoundEngine.play(this, "achievement");
            else SoundEngine.play(this, "caress");
            event("dance");
        }
        else if ("calibrate".equals(action) && motion != null) { motion.calibrate(displayRotation()); vx = vy = 0; }
        else if ("reset_tilt".equals(action) && motion != null) { motion.resetCalibration(); vx = vy = 0; }
        else if ("settings".equals(action)) { if (!playing) { applySettings(); clamp(true); } }
        else if ("arcade".equals(action)) startArcade();
        else if ("slingshot".equals(action)) startSlingshot();
        else if ("bughunt".equals(action)) startBugHunt();
        else if ("dance".equals(action)) { if (pet != null) pet.startDance(5000); SoundEngine.play(this, "dance"); event("dance"); }
        else if ("jetpack_fly".equals(action)) { triggerJetpackFlight(true); }
        else if ("jetpack_toggle".equals(action)) {
            boolean on = toggleJetpackEquipped(null);
            if (on) triggerJetpackFlight(false);
            android.widget.Toast.makeText(this, on ? "Jetpack Voador equipado e decolando!" : "Jetpack guardado.", android.widget.Toast.LENGTH_SHORT).show();
        }
        else if ("ninja".equals(action)) { if (pet != null) pet.startNinja(4500); SoundEngine.play(this, "ninja"); event("ninja"); }
        else if ("drama".equals(action)) { if (pet != null) pet.startDrama(5500); SoundEngine.play(this, "drama"); event("drama"); }
        else if ("fireworks".equals(action)) { if (world != null && pos != null) world.fireworks(pos.x, pos.y); SoundEngine.play(this, "achievement"); }
        else if ("spin".equals(action)) { if (pet != null) pet.triggerLivingAnim("celebrate", 1600L); SoundEngine.play(this, "caress"); }
        else if ("joke".equals(action)) { postJokeToNotification(); }
        else if ("caress_notif".equals(action)) {
            if (pet != null) { pet.clearDrama(); pet.triggerLivingAnim("purr_glow", 1800L); }
            SoundEngine.play(this, "caress");
            event("caress");
            refreshLockscreenNotification("Carinho recebido na tela bloqueada! Dopamina lá em cima!");
        }
        else if ("joke_notif".equals(action)) { postJokeToNotification(); }
        else if ("show_card".equals(action)) { requestInteractiveCard(i.getStringExtra("kind")); }
        else if ("duo".equals(action)) toggleDuo(i.getStringExtra("buddy"));
        else if ("portal_out".equals(action)) { if (pet != null) pet.startPortal(true, 1100); SoundEngine.play(this, "portal"); }
        else if ("portal_in".equals(action)) { reloadBrainState(true); }
        else if ("reload_pet".equals(action)) { reloadBrainState(false); }
        else if (action != null && action.startsWith("protest_demo:") && world != null) {
            if (!playing) {
                String text = petId.equals("mimir") ? "Hmpf. Exijo um descanso!"
                        : petId.equals("jorge") ? "Meu retorno é um carinho!"
                        : petId.equals("luna") ? "Mais carinho, por favor!"
                        : petId.equals("lula") ? "Companheiro, cadê meu carinho?"
                        : "Cadê minha bolinha?";
                world.sign(text, action.substring("protest_demo:".length()), pos.x, pos.y, () -> {});
            }
        }
        else if ("appearance".equals(action)) { try { pet.appearance(Characters.appearance(this, petId)); } catch (Exception ignored) {} }
        else if ("export".equals(action) && worker != null) {
            String uri = i.getStringExtra("uri");
            worker.post(() -> {
                save(true);
                try {
                    MemoryActivity.backup(this, android.net.Uri.parse(uri));
                    ui.post(() -> android.widget.Toast.makeText(this, "Backup salvo.", android.widget.Toast.LENGTH_LONG).show());
                } catch (Exception e) {
                    ui.post(() -> android.widget.Toast.makeText(this, "Erro no backup: " + e.getMessage(), android.widget.Toast.LENGTH_LONG).show());
                }
            });
        }
        else if (isAllowedServiceEvent(action)) event(action);
        return START_NOT_STICKY;
    }

    private static boolean isAllowedServiceEvent(String action) {
        if (action == null) return false;
        if (action.startsWith("care:") || action.startsWith("context:") || action.startsWith("plus:")
                || action.startsWith("auto_backpack:") || action.startsWith("autonomy_level:")
                || action.startsWith("cards_enabled:") || action.startsWith("rename_pet:")
                || action.startsWith("owner_name:")) return true;
        return "caress".equals(action) || "sleep".equals(action) || "work".equals(action)
                || "note".equals(action) || "meme".equals(action) || "corner".equals(action)
                || "mischief".equals(action) || "fast".equals(action) || "consolidate".equals(action)
                || "focus_start".equals(action) || "focus_end".equals(action) || "poke".equals(action);
    }

    private void requestInteractiveCard(String kind) {
        if (closed || !running || playing || worker == null) return;
        worker.post(() -> {
            try {
                PyObject mod = PythonBridge.module(this);
                JSONObject p = new JSONObject();
                p.put("pet_id", petId);
                if (kind != null && !kind.isEmpty()) p.put("kind", kind);
                String raw = mod.callAttr("interactive_card_api", MemoryActivity.directory(this).getAbsolutePath(), "generate", p.toString()).toString();
                JSONObject res = new JSONObject(raw);
                JSONObject card = res.optJSONObject("card");
                if (card != null) ui.post(() -> showInteractiveCardOverlay(card));
            } catch (Throwable ignored) {}
        });
    }

    private void showInteractiveCardOverlay(JSONObject card) {
        if (closed || !running || playing || interactiveCard == null || card == null) return;
        SoundEngine.play(this, "pickup");
        if (pet != null) pet.triggerLivingAnim("wave_hello", 1400L);
        interactiveCard.show(card, pos.x + pos.width / 2, pos.y, new InteractiveCardOverlay.Listener() {
            @Override public void onOption(JSONObject pickedCard, String optionId) {
                if (worker == null) return;
                worker.post(() -> {
                    try {
                        PyObject mod = PythonBridge.module(PetService.this);
                        JSONObject p = new JSONObject();
                        p.put("pet_id", petId);
                        p.put("card", pickedCard);
                        p.put("option_id", optionId);
                        String raw = mod.callAttr("interactive_card_api", MemoryActivity.directory(PetService.this).getAbsolutePath(), "resolve", p.toString()).toString();
                        JSONObject res = new JSONObject(raw);
                        ui.post(() -> applyCardResult(res));
                    } catch (Throwable ignored) {}
                });
            }
            @Override public void onDismiss(JSONObject dismissedCard) {
                if (worker == null) return;
                worker.post(() -> {
                    try {
                        PyObject mod = PythonBridge.module(PetService.this);
                        JSONObject p = new JSONObject().put("pet_id", petId).put("card", dismissedCard);
                        mod.callAttr("interactive_card_api", MemoryActivity.directory(PetService.this).getAbsolutePath(), "dismiss", p.toString());
                    } catch (Throwable ignored) {}
                });
            }
        });
    }

    private void applyCardResult(JSONObject res) {
        if (closed || res == null) return;
        String act = res.optString("action", "");
        if (act.startsWith("anim:") && pet != null) {
            pet.triggerLivingAnim(act.substring(5), 1700L);
            SoundEngine.play(this, "celebrate".equals(act.substring(5)) ? "achievement" : "caress");
        } else if ("jetpack_fly".equals(act)) {
            triggerJetpackFlight(true);
        } else if ("take:ball".equals(act) && world != null && world.ball == null) {
            world.toggleBall(pos.x, pos.y);
            event("ball_state:1");
        } else if ("water_done".equals(act)) {
            Hydration.drank(this);
            event("plus:water");
        } else if ("open_chat".equals(act)) {
            startActivity(new Intent(this, ChatActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        } else if (act.startsWith("equip_accessory:")) {
            String acc = act.substring("equip_accessory:".length());
            try {
                SharedPreferences apPrefs = getSharedPreferences("appearance_" + petId, 0);
                JSONObject layers = new JSONObject(apPrefs.getString("layers_json", "{}"));
                layers.put(acc, Characters.defaultAccessoryColor(acc));
                apPrefs.edit().putString("layers_json", layers.toString()).remove("item").apply();
                if (pet != null) pet.appearance(Characters.appearance(this, petId));
            } catch (Throwable ignored) {}
        }
        String reply = res.optString("reply", "");
        if (!reply.isEmpty() && world != null) {
            world.message(reply, false, pos.x, pos.y, () -> {});
        }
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
            SlingshotGameOverlay ov = new SlingshotGameOverlay(this, wm, petId, ap, new SlingshotGameOverlay.Listener() {
                @Override public void onGameEvent(String kind) { event(kind); }
                @Override public void onClosed(int bestScore) {
                    playing = false;
                    games.clearSlingshot();
                    if (!closed) {
                        pet.setVisibility(screenOn ? View.VISIBLE : View.INVISIBLE);
                        if (buddyPet != null) buddyPet.setVisibility(screenOn ? View.VISIBLE : View.INVISIBLE);
                        world.show(screenOn);
                        event("game_end");
                    }
                }
            });
            games.attachSlingshot(ov);
            if (!ov.show()) {
                playing = false;
                games.clearSlingshot();
                pet.setVisibility(screenOn ? View.VISIBLE : View.INVISIBLE);
                world.show(screenOn);
                return;
            }
            event("game_start");
        } catch (Exception e) {
            playing = false;
            games.clearSlingshot();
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
            BugHuntOverlay ov = new BugHuntOverlay(this, wm, new BugHuntOverlay.Listener() {
                @Override public void onBugCaught(int points) { event("bug_caught"); }
                @Override public void onClosed(int score, int caught) {
                    playing = false;
                    games.clearBugHunt();
                    if (!closed) {
                        pet.setVisibility(screenOn ? View.VISIBLE : View.INVISIBLE);
                        if (buddyPet != null) buddyPet.setVisibility(screenOn ? View.VISIBLE : View.INVISIBLE);
                        world.show(screenOn);
                        event("game_end");
                        if (caught > 0) world.message("Caça-Bugs: " + caught + " bugs (" + score + " pts)!", false, pos.x, pos.y, () -> {});
                    }
                }
            });
            games.attachBugHunt(ov);
            ov.show();
            event("game_start");
        } catch (Exception e) {
            playing = false;
            games.clearBugHunt();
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
            for (String candidate : ids) {
                if (!candidate.equals(petId)) { chosen = candidate; break; }
            }
        }
        if (chosen == null || chosen.equals(petId)) return;
        final String partnerId = Characters.normalize(this, chosen);
        final int gen = ++buddyGen;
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
        lastBuddyX = buddyPos.x;
        lastBuddyY = buddyPos.y;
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
                    PyObject created = Python.getInstance().getModule("android_brain").get("AndroidBrain")
                            .call(new java.io.File(getFilesDir(), "memory/" + partnerId).toString(), def);
                    if (closed || !duoActive || gen != buddyGen) {
                        try { created.callAttr("close"); } catch (Throwable ignored) {}
                        return;
                    }
                    buddyBrain = created;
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
        Rect sc = ScreenBoundsHelper.usableBounds(this, wm);
        int minX = sc.left;
        int maxX = Math.max(minX, sc.right - buddyPos.width);
        int maxY = Math.max(sc.top, sc.bottom - buddyPos.height);
        float dx = (pos.x + 110 * density) - buddyX;
        if (Math.abs(dx) > 65 * density) buddyVx += Math.max(-140 * density, Math.min(140 * density, dx * 0.7f)) * dt;
        buddyVx *= Math.pow(0.85, dt * 10);
        buddyVy += 420 * density * dt;
        buddyX += buddyVx * dt;
        buddyY += buddyVy * dt;
        if (buddyX < minX) { buddyX = minX; buddyVx = Math.abs(buddyVx) * 0.7f; }
        if (buddyX > maxX) { buddyX = maxX; buddyVx = -Math.abs(buddyVx) * 0.7f; }
        if (buddyY > maxY) { buddyY = maxY; buddyVy = 0; }
        buddyPos.x = Math.round(buddyX);
        buddyPos.y = Math.round(buddyY);
        if (buddyPos.x != lastBuddyX || buddyPos.y != lastBuddyY) {
            lastBuddyX = buddyPos.x;
            lastBuddyY = buddyPos.y;
            try { wm.updateViewLayout(buddyPet, buddyPos); } catch (IllegalArgumentException ignored) {}
        }
        buddyPet.invalidate();
        if (now >= nextDuoChat && Math.hypot(pos.x - buddyX, pos.y - buddyY) < 220 * density && world != null && !playing) {
            nextDuoChat = now + 22000;
            buddyPet.emitParticles("hearts", 4);
            world.message(Characters.name(this, buddyId) + " acenou para " + Characters.name(this, petId) + "!", false, buddyPos.x, buddyPos.y, () -> {});
        }
    }

    private void stopDuo() {
        buddyGen++;
        duoActive = false;
        if (buddyPet != null) {
            try { if (buddyPet.isAttachedToWindow()) wm.removeView(buddyPet); } catch (Throwable ignored) {}
            buddyPet = null;
        }
        final PyObject oldBuddy = buddyBrain;
        buddyBrain = null;
        buddyId = null;
        if (oldBuddy != null && worker != null) {
            worker.post(() -> {
                try { oldBuddy.callAttr("save", true); } catch (Throwable ignored) {}
                try { oldBuddy.callAttr("close"); } catch (Throwable ignored) {}
            });
        }
    }

    @Override public void onTrimMemory(int level) {
        super.onTrimMemory(level);
        if (DeviceRamGuard.shouldDowngradeOnTrim(level) && worker != null && !closed) {
            worker.post(() -> {
                PyObject cur = brain;
                if (cur != null) {
                    try { cur.callAttr("downgrade_ram_profile"); } catch (Throwable ignored) {}
                }
            });
        }
    }

    @Override public void onDestroy() {
        if (instance == this) instance = null;
        closed = true;
        running = false;
        games.closeAll();
        stopDuo();
        playing = false;
        ui.removeCallbacksAndMessages(null);
        storePosition();
        PetWidgetProvider.refreshAll(this);
        if (receiverRegistered) {
            try { unregisterReceiver(screen); } catch (IllegalArgumentException ignored) {}
            receiverRegistered = false;
        }
        if (usageMonitor != null) usageMonitor.stop();
        if (newsMonitor != null) newsMonitor.stop();
        if (motion != null) motion.stop();
        if (quickMenu != null) quickMenu.dismiss();
        if (interactiveCard != null) interactiveCard.dismiss(false);
        if (memeOverlay != null) memeOverlay.dismiss(false);
        if (voiceEngine != null) {
            voiceEngine.shutdown();
            voiceEngine = null;
        }
        if (world != null) world.close();
        if (pet != null && pet.isAttachedToWindow()) {
            try { wm.removeView(pet); } catch (IllegalArgumentException ignored) {}
        }
        if (worker != null) {
            worker.removeCallbacks(tick);
            worker.post(() -> {
                save(true);
                PyObject cur = brain;
                brain = null;
                if (cur != null) {
                    try { cur.callAttr("close"); } catch (Throwable ignored) {}
                }
                busy = false;
                if (thread != null) thread.quitSafely();
            });
        } else {
            busy = false;
        }
        stopForeground(STOP_FOREGROUND_REMOVE);
        super.onDestroy();
    }

    @Override public IBinder onBind(Intent i) { return null; }
}
