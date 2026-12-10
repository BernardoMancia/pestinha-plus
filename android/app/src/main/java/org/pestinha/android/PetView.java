package org.pestinha.android;

import android.content.Context;
import android.graphics.*;
import android.os.SystemClock;
import android.view.View;
import org.json.JSONObject;
import java.util.ArrayList;
import java.util.Calendar;

public class PetView extends View {
    private static final class Particle {
        float x, y, vx, vy, age, life;
        int color;
        String kind;
    }

    private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
    public String emotion = "observando";
    public float bodyAngle = 0;
    public boolean jorge = false, notebook = false, corner = false, caressing = false, autoAnimate = false;
    public boolean dayNightEnabled = true;
    public String notebookTheme = "classic";
    public String notebookApp = "";
    public String weatherFx = "";
    public boolean weatherFxEnabled = true;
    public boolean hasUmbrella = false;
    public boolean hasScarf = false;
    public boolean starFxEnabled = false;
    public float walkSpeed = 0f;
    private float squashX = 1f, squashY = 1f;
    private String livingAnim = "";
    private long livingAnimStart = 0L, livingAnimUntil = 0L;
    private float livingAnimDir = 1f;
    private final Typeface mediumTypeface = Typeface.create("sans-serif-medium", Typeface.NORMAL);
    private final int[] exhaustSides = {-1, 1};
    private final int[] confettiPalette = {
            Color.rgb(255, 82, 82), Color.rgb(255, 215, 64), Color.rgb(105, 240, 174),
            Color.rgb(64, 196, 255), Color.rgb(224, 64, 251), Color.rgb(255, 171, 64)
    };
    private LinearGradient frameGradCache = null;
    private LinearGradient screenGradCache = null;
    private int gradCacheFrame = 0, gradCacheShell = 0, gradCacheScreen = 0;

    private int frame = Color.parseColor("#63e56f"), shell = Color.parseColor("#101512"),
            screen = Color.parseColor("#171e19"), eye = Color.parseColor("#3ee877"), shine = Color.parseColor("#c8ffd8");
    private boolean lulaStyle = false;
    private Bitmap detailed;
    private String artId = "bryan";
    private boolean skipTie = false, skipHelmet = false, skipBow = false, skipBeard = false, skipSash = false;
    private boolean skipPizzaNecklace = false, skipNeonMane = false, skipGoodBoyCollar = false, skipChefHat = false, skipDragonHorns = false;
    private boolean forceLayeredAccessories = false;
    private int tie = 0, glasses = 0, helmet = 0, bow = 0, beard = 0, sash = 0;
    private int crown = 0, headset = 0, wizardHat = 0, shades = 0, neonAura = 0;
    private int cape = 0, wings = 0, mustache = 0, topHat = 0, pirateHat = 0, jetpack = 0;
    private int synapticHalo = 0, neuralVisor = 0;
    private int quantumCrown = 0, photonicWings = 0, holoVisor = 0, runicNecklace = 0, singularityAura = 0, cosmicAntenna = 0;
    private int pizzaNecklace = 0, neonMane = 0, goodBoyCollar = 0, chefHat = 0, dragonHorns = 0;
    public float jetpackThrust = 0f;

    public boolean hasJetpack() {
        return jetpack != 0;
    }

    private final float[] shape = {30, 40, .14f, 0, 0, 0};
    private float[] target = {30, 40, .14f, 0, 0, 0};
    private long previous = 0;
    private final ArrayList<Particle> particles = new ArrayList<>();
    private final RectF detailedDst = new RectF(-65, -65, 65, 65);
    private final Path eyePath = new Path();
    private final Path lidPath = new Path();
    private final Path cutPath = new Path();
    private final int[] eyeSides = {-1, 1};
    private long lastDanceNoteAt = 0L;
    private long portalUntil = 0;
    private long portalDurationMs = 1100;
    private boolean portalOut = true;
    private long danceUntil = 0, ninjaUntil = 0, dramaUntil = 0;
    private int artGeneration = 0;

    public PetView(Context c) {
        super(c);
        setContentDescription("Pestinha+");
        detailed = PetArt.getCached("bryan", frame);
        if (detailed == null) {
            final int gen = ++artGeneration;
            PetArt.loadAsync(c, "bryan", frame, bmp -> {
                if (artGeneration == gen) {
                    detailed = bmp;
                    invalidate();
                }
            });
        }
    }

    public void emitParticles(String kind, int count) {
        int col = "hearts".equals(kind) ? Color.rgb(255, 107, 157)
                : "sparks".equals(kind) ? Color.rgb(255, 112, 67)
                : "stars".equals(kind) ? Color.rgb(255, 213, 79)
                : "notes".equals(kind) ? Color.rgb(234, 128, 252)
                : "smoke".equals(kind) ? Color.rgb(176, 190, 197)
                : "flame".equals(kind) ? Color.rgb(255, 167, 38)
                : "portal".equals(kind) ? Color.rgb(0, 229, 255) : eye;
        for (int i = 0; i < Math.max(1, count); i++) {
            Particle pt = new Particle();
            double ang = Math.random() * Math.PI * 2;
            boolean conf = "confetti".equals(kind);
            float spd = (conf ? 42f : 25f) + (float) (Math.random() * (conf ? 68f : 55f));
            pt.x = (float) ((Math.random() - 0.5) * 44);
            pt.y = (float) ((Math.random() - 0.5) * 32 - 6);
            pt.vx = (float) (Math.cos(ang) * spd * 0.6);
            pt.vy = -(float) (Math.abs(Math.sin(ang) * spd) + (conf ? 36f : 22f));
            pt.age = 0;
            pt.life = 0.65f + (float) (Math.random() * 0.55f);
            pt.kind = kind;
            pt.color = conf ? confettiPalette[i % confettiPalette.length] : col;
            particles.add(pt);
        }
        while (particles.size() > 36) particles.remove(0);
        invalidate();
    }

    public void emitJetpackExhaust(float thrust) {
        float t = Math.max(0f, Math.min(1f, thrust));
        if (t <= 0.08f) return;
        for (int side : exhaustSides) {
            Particle pt = new Particle();
            pt.x = side * 70f + (float) ((Math.random() - 0.5) * 6.0);
            pt.y = 40f;
            pt.vx = (float) ((Math.random() - 0.5) * 26.0);
            pt.vy = 55f + (float) (Math.random() * 65f) * (0.6f + 0.4f * t);
            pt.age = 0;
            pt.life = 0.24f + (float) (Math.random() * 0.24f);
            boolean isFlame = Math.random() < 0.7;
            pt.kind = isFlame ? "flame" : "smoke";
            pt.color = isFlame ? Color.rgb(255, 171, 64) : Color.rgb(207, 216, 220);
            particles.add(pt);
        }
        while (particles.size() > 40) particles.remove(0);
    }

    public void startPortal(boolean outgoing, long durationMs) {
        portalOut = outgoing;
        portalDurationMs = Math.max(300, durationMs);
        portalUntil = SystemClock.uptimeMillis() + portalDurationMs;
        emitParticles("portal", 14);
    }

    public void startDance(long durationMs) {
        dramaUntil = 0;
        danceUntil = SystemClock.uptimeMillis() + Math.max(1000, durationMs);
        emitParticles("notes", 10);
        invalidate();
    }

    public void startNinja(long durationMs) {
        dramaUntil = 0;
        ninjaUntil = SystemClock.uptimeMillis() + Math.max(1000, durationMs);
        emitParticles("smoke", 12);
        invalidate();
    }

    public void startDrama(long durationMs) {
        dramaUntil = SystemClock.uptimeMillis() + Math.max(1500, durationMs);
        emitParticles("sparks", 8);
        invalidate();
    }

    public void clearDrama() {
        dramaUntil = 0;
    }

    public void pulseSquash(float sx, float sy) {
        squashX = sx;
        squashY = sy;
    }

    public void triggerLivingAnim(String name, long durationMs) {
        if (name == null || name.isEmpty()) return;
        dramaUntil = 0;
        long now = SystemClock.uptimeMillis();
        livingAnim = name;
        livingAnimStart = now;
        livingAnimUntil = now + Math.max(500L, durationMs);
        livingAnimDir = Math.random() < 0.5 ? -1f : 1f;
        if ("celebrate".equals(name)) {
            emitParticles("confetti", 14);
            emitParticles("stars", 6);
        } else if ("joy_bounce".equals(name)) {
            emitParticles("hearts", 8);
            emitParticles("stars", 4);
        } else if ("wave_hello".equals(name)) {
            emitParticles("stars", 6);
        } else if ("wiggle_excite".equals(name)) {
            emitParticles("sparks", 6);
        } else if ("purr_glow".equals(name)) {
            emitParticles("hearts", 7);
        }
        invalidate();
    }

    static String resolveArtId(String requested, boolean hasTie, boolean hasHelmet, boolean hasBow, boolean hasBeard, boolean hasSash, boolean forceLayered) {
        return resolveArtId(requested, hasTie, hasHelmet, hasBow, hasBeard, hasSash, false, false, false, false, false, forceLayered);
    }

    static String resolveArtId(
            String requested,
            boolean hasTie,
            boolean hasHelmet,
            boolean hasBow,
            boolean hasBeard,
            boolean hasSash,
            boolean hasPizza,
            boolean hasNeonMane,
            boolean hasGoodBoyCollar,
            boolean hasChefHat,
            boolean hasDragonHorns,
            boolean forceLayered
    ) {
        if (forceLayered || requested == null) return "bryan";
        if ("jorge".equals(requested) && hasTie) return "jorge";
        if ("mimir".equals(requested) && hasHelmet) return "mimir";
        if ("luna".equals(requested) && hasBow) return "luna";
        if ("lula".equals(requested) && hasBeard && hasSash) return "lula";
        if ("palacio".equals(requested)) return "palacio";
        if ("lupy".equals(requested)) return "lupy";
        if ("dokkie".equals(requested)) return "dokkie";
        if ("delphy".equals(requested)) return "delphy";
        if ("luke".equals(requested)) return "luke";
        return "bryan";
    }

    public void appearance(JSONObject data) {
        frame = Color.parseColor("#63e56f");
        shell = Color.parseColor("#101512");
        screen = Color.parseColor("#171e19");
        eye = Color.parseColor("#3ee877");
        shine = Color.parseColor("#c8ffd8");
        tie = glasses = helmet = bow = beard = sash = 0;
        crown = headset = wizardHat = shades = neonAura = 0;
        cape = wings = mustache = topHat = pirateHat = jetpack = 0;
        synapticHalo = neuralVisor = 0;
        quantumCrown = photonicWings = holoVisor = runicNecklace = singularityAura = cosmicAntenna = 0;
        pizzaNecklace = neonMane = goodBoyCollar = chefHat = dragonHorns = 0;
        lulaStyle = false;
        forceLayeredAccessories = false;
        if (data != null) {
            lulaStyle = "lula".equals(data.optString("estilo"));
            forceLayeredAccessories = data.optBoolean("camadas_extras", false);
            frame = color(data, "moldura", frame);
            shell = color(data, "casca", shell);
            screen = color(data, "tela", screen);
            eye = color(data, "olho", eye);
            shine = color(data, "brilho", shine);
            JSONObject accessories = data.optJSONObject("acessorios");
            if (accessories != null) {
                if (accessories.has("faixa")) sash = color(accessories, "faixa", Color.GREEN);
                if (accessories.has("laco")) bow = color(accessories, "laco", Color.MAGENTA);
                if (accessories.has("barba")) beard = color(accessories, "barba", Color.WHITE);
                if (accessories.has("gravata")) tie = color(accessories, "gravata", Color.parseColor("#b3261e"));
                if (accessories.has("oculos")) glasses = color(accessories, "oculos", Color.LTGRAY);
                if (accessories.has("elmo_viking")) helmet = color(accessories, "elmo_viking", Color.rgb(119, 146, 156));
                if (accessories.has("coroa")) crown = color(accessories, "coroa", Color.parseColor("#ffd54f"));
                if (accessories.has("fone_gamer")) headset = color(accessories, "fone_gamer", Color.parseColor("#4fc3f7"));
                if (accessories.has("chapeu_mago")) wizardHat = color(accessories, "chapeu_mago", Color.parseColor("#7e57c2"));
                if (accessories.has("oculos_escuros")) shades = color(accessories, "oculos_escuros", Color.parseColor("#263238"));
                if (accessories.has("aura_neon")) neonAura = color(accessories, "aura_neon", Color.parseColor("#00e5ff"));
                if (accessories.has("capa")) cape = color(accessories, "capa", Color.parseColor("#e53935"));
                if (accessories.has("asas")) wings = color(accessories, "asas", Color.parseColor("#80deea"));
                if (accessories.has("bigode")) mustache = color(accessories, "bigode", Color.parseColor("#5d4037"));
                if (accessories.has("cartola")) topHat = color(accessories, "cartola", Color.parseColor("#26222e"));
                if (accessories.has("pirata")) pirateHat = color(accessories, "pirata", Color.parseColor("#1e272e"));
                if (accessories.has("jetpack")) jetpack = color(accessories, "jetpack", Color.parseColor("#546e7a"));
                if (accessories.has("halo_sinaptico")) synapticHalo = color(accessories, "halo_sinaptico", Color.parseColor("#00f5d4"));
                if (accessories.has("oculos_neural")) neuralVisor = color(accessories, "oculos_neural", Color.parseColor("#7c4dff"));
                if (accessories.has("coroa_quantica")) quantumCrown = color(accessories, "coroa_quantica", Color.parseColor("#00e5ff"));
                if (accessories.has("asas_fotonicas")) photonicWings = color(accessories, "asas_fotonicas", Color.parseColor("#ff6ec7"));
                if (accessories.has("visor_holografico")) holoVisor = color(accessories, "visor_holografico", Color.parseColor("#18ffff"));
                if (accessories.has("colar_runico")) runicNecklace = color(accessories, "colar_runico", Color.parseColor("#ffd740"));
                if (accessories.has("aura_singularidade")) singularityAura = color(accessories, "aura_singularidade", Color.parseColor("#b388ff"));
                if (accessories.has("antena_cosmica")) cosmicAntenna = color(accessories, "antena_cosmica", Color.parseColor("#69f0ae"));
                if (accessories.has("colar_pizza")) pizzaNecklace = color(accessories, "colar_pizza", Color.parseColor("#ffb300"));
                if (accessories.has("juba_neon")) neonMane = color(accessories, "juba_neon", Color.parseColor("#00f0ff"));
                if (accessories.has("coleira_goodboy")) goodBoyCollar = color(accessories, "coleira_goodboy", Color.parseColor("#29b6f6"));
                if (accessories.has("chapeu_chef")) chefHat = color(accessories, "chapeu_chef", Color.parseColor("#f5f4ec"));
                if (accessories.has("chifres_dragao")) dragonHorns = color(accessories, "chifres_dragao", Color.parseColor("#d4eefc"));
            }
        }
        String inferred = lulaStyle ? "lula"
                : helmet != 0 ? "mimir"
                : bow != 0 ? "luna"
                : tie != 0 ? "jorge"
                : pizzaNecklace != 0 ? "palacio"
                : neonMane != 0 ? "lupy"
                : goodBoyCollar != 0 ? "dokkie"
                : chefHat != 0 ? "delphy"
                : dragonHorns != 0 ? "luke"
                : "bryan";
        String requested = data == null ? "bryan" : data.optString("arte", inferred);
        artId = resolveArtId(
                requested,
                tie != 0,
                helmet != 0,
                bow != 0,
                beard != 0,
                sash != 0,
                pizzaNecklace != 0,
                neonMane != 0,
                goodBoyCollar != 0,
                chefHat != 0,
                dragonHorns != 0,
                forceLayeredAccessories
        );
        skipTie = "jorge".equals(artId);
        skipHelmet = "mimir".equals(artId);
        skipBow = "luna".equals(artId);
        skipBeard = "lula".equals(artId);
        skipSash = "lula".equals(artId);
        skipPizzaNecklace = "palacio".equals(artId);
        skipNeonMane = "lupy".equals(artId);
        skipGoodBoyCollar = "dokkie".equals(artId) || "luke".equals(artId);
        skipChefHat = "delphy".equals(artId);
        skipDragonHorns = "luke".equals(artId);
        Bitmap cached = PetArt.getCached(artId, frame);
        if (cached != null) {
            detailed = cached;
            invalidate();
        } else {
            detailed = null;
            final int gen = ++artGeneration;
            final String reqArt = artId;
            final int reqFrame = frame;
            PetArt.loadAsync(getContext(), reqArt, reqFrame, bmp -> {
                if (artGeneration == gen) {
                    detailed = bmp;
                    invalidate();
                }
            });
            invalidate();
        }
    }

    private int color(JSONObject d, String key, int fallback) {
        try {
            String value = d.optString(key);
            return value.matches("#[0-9a-fA-F]{6}") ? Color.parseColor(value) : fallback;
        } catch (Exception e) {
            return fallback;
        }
    }

    public void face(JSONObject data, boolean caring) {
        caressing = caring;
        if (data != null)
            face((float) data.optDouble("w", 30), (float) data.optDouble("h", 40), (float) data.optDouble("inner", .14),
                    (float) data.optDouble("outer", 0), (float) data.optDouble("smile", 0), (float) data.optDouble("dy", 0), caring);
        else face(30f, 40f, .14f, 0f, 0f, 0f, caring);
    }

    public void face(float w, float h, float inner, float outer, float smile, float dy, boolean caring) {
        caressing = caring;
        target[0] = w;
        target[1] = h;
        target[2] = inner;
        target[3] = outer;
        target[4] = smile;
        target[5] = dy;
    }

    @Override protected void onDraw(Canvas canvas) {
        super.onDraw(canvas);
        long now = SystemClock.uptimeMillis();
        float dt = previous == 0 ? .033f : Math.min(.1f, (now - previous) / 1000f);
        previous = now;
        float k = 1 - (float) Math.exp(-dt / .12);
        for (int i = 0; i < shape.length; i++) shape[i] += (target[i] - shape[i]) * k;

        float scale = Math.min(getWidth() / 160f, getHeight() / 130f);
        canvas.save();
        canvas.translate(getWidth() / 2f, getHeight() / 2f);
        canvas.scale(scale, scale);

        float portalScale = 1f;
        float portalSpin = 0f;
        if (now < portalUntil) {
            float frac = Math.max(0f, Math.min(1f, (portalUntil - now) / (float) portalDurationMs));
            float prog = 1f - frac;
            portalScale = portalOut ? Math.max(0.1f, 1f - prog) : Math.max(0.1f, prog);
            portalSpin = prog * 540f;
            p.setStyle(Paint.Style.STROKE);
            p.setStrokeWidth(3f);
            for (int r = 0; r < 3; r++) {
                p.setColor(r % 2 == 0 ? Color.argb((int) (200 * frac), 0, 229, 255) : Color.argb((int) (180 * frac), 179, 136, 255));
                float rad = 32f + r * 16f + (float) Math.sin(now / 120.0 + r) * 5f;
                canvas.drawOval(-rad, -rad * 0.78f, rad, rad * 0.78f, p);
            }
            p.setStyle(Paint.Style.FILL);
        }

        boolean dancing = now < danceUntil;
        boolean ninja = now < ninjaUntil;
        boolean dramatic = now < dramaUntil;
        boolean ninjaFaded = false;
        boolean hasLiving = livingAnim != null && !livingAnim.isEmpty() && now < livingAnimUntil;
        float animProg = hasLiving ? Math.max(0f, Math.min(1f, (now - livingAnimStart) / (float) Math.max(200L, livingAnimUntil - livingAnimStart))) : 0f;
        float relax = Math.min(1f, dt * 11f);
        squashX += (1f - squashX) * relax;
        squashY += (1f - squashY) * relax;
        float breath = (float) Math.sin(now / 1000.0 * (emotion.equals("dormindo") ? 1.5 : 2.4));
        float sx = squashX * (1f - (emotion.equals("dormindo") ? 0.030f : 0.020f) * breath);
        float sy = squashY * (1f + (emotion.equals("dormindo") ? 0.035f : 0.022f) * breath);
        if (helmet != 0 && detailed == null) { canvas.translate(0, 4); canvas.scale(.78f, .78f); }
        if (detailed != null) canvas.scale(.84f, .84f);
        float extraAngle = 0f;
        float extraY = 0f;
        int winkSide = 0;
        float blush = caressing ? 0.85f
                : ("envergonhado".equals(emotion) ? 0.95f
                : ("apaixonado".equals(emotion) ? 0.78f
                : ("feliz".equals(emotion) ? 0.45f : 0f)));
        boolean starEyes = "empolgado".equals(emotion) || "inspirado".equals(emotion);
        float purrGlow = (caressing || "apaixonado".equals(emotion)) ? (0.35f + 0.25f * (float) Math.sin(now / 180.0)) : 0f;
        float yawn = 0f;
        String badgeGlyph = "assustado".equals(emotion) ? "!" : ("confuso".equals(emotion) ? "?" : ("inspirado".equals(emotion) ? "✦" : ""));

        if (!emotion.equals("dormindo") && !notebook && !corner && Math.abs(walkSpeed) > 25f) {
            float sp = Math.min(1f, Math.abs(walkSpeed) / 220f);
            extraY -= (float) Math.abs(Math.sin(now / 85.0)) * 4.5f * sp;
            extraAngle += Math.max(-4.5f, Math.min(4.5f, walkSpeed * 0.015f));
        }
        if (dancing) {
            extraY -= (float) Math.abs(Math.sin(now / 110.0)) * 10f;
            extraAngle += (float) Math.sin(now / 110.0) * 14f;
            if (now - lastDanceNoteAt >= 280L) {
                lastDanceNoteAt = now;
                post(() -> emitParticles("notes", 1));
            }
        } else if (dramatic) {
            extraAngle = 180f - bodyAngle;
        } else if (ninja) {
            long left = ninjaUntil - now;
            ninjaFaded = left > 1400 && left < 2800;
            canvas.translate((float) Math.sin(now / 100.0) * 8f, 0);
        } else if (hasLiving) {
            float bell = (float) Math.sin(animProg * Math.PI);
            if ("stretch_yawn".equals(livingAnim)) {
                sx *= 1f - 0.10f * bell;
                sy *= 1f + 0.14f * bell;
                extraY -= 4f * bell;
                yawn = bell;
            } else if ("wave_hello".equals(livingAnim)) {
                extraAngle += (float) Math.sin(animProg * Math.PI * 6.0) * 10f * bell;
                extraY -= (float) Math.abs(Math.sin(animProg * Math.PI * 4.0)) * 5f * bell;
                if (animProg > 0.25f && animProg < 0.72f) winkSide = 1;
                blush = Math.max(blush, 0.55f * bell);
            } else if ("wiggle_excite".equals(livingAnim)) {
                float w = (float) Math.sin(animProg * Math.PI * 10.0);
                sx *= 1f + 0.08f * w * bell;
                sy *= 1f - 0.08f * w * bell;
                extraAngle += w * 7f * bell;
                starEyes = true;
            } else if ("celebrate".equals(livingAnim)) {
                extraAngle += animProg * 360f * livingAnimDir;
                extraY -= bell * 22f;
                starEyes = true;
                blush = 0.75f;
            } else if ("curious_tilt".equals(livingAnim)) {
                extraAngle += 12f * livingAnimDir * bell;
                badgeGlyph = "?";
            } else if ("joy_bounce".equals(livingAnim)) {
                float hop = (float) Math.abs(Math.sin(animProg * Math.PI * 3.0));
                extraY -= hop * 15f;
                sx *= 1f - 0.07f * hop;
                sy *= 1f + 0.09f * hop;
                starEyes = true;
                blush = 0.75f;
            } else if ("nod_off".equals(livingAnim)) {
                float nod = (float) Math.sin(animProg * Math.PI * 4.0);
                extraAngle += nod * 6f;
                extraY += Math.max(0f, nod) * 5f;
            } else if ("purr_glow".equals(livingAnim)) {
                purrGlow = 0.5f + 0.5f * (float) Math.sin(now / 150.0) * bell;
                blush = Math.max(blush, 0.95f * bell);
            }
        }
        int ninjaLayer = ninjaFaded ? canvas.saveLayerAlpha(-120, -120, 120, 120, 56) : -1;
        canvas.translate(0, extraY);
        canvas.rotate(bodyAngle + portalSpin + extraAngle);
        canvas.scale(portalScale * sx, portalScale * sy);
        if (emotion.equals("dormindo")) canvas.translate(0, breath * 1.5f);

        if (purrGlow > 0.02f) {
            p.setStyle(Paint.Style.FILL);
            p.setShader(null);
            p.setColor(Color.argb(Math.min(130, (int) (45 + 75 * purrGlow)), 255, 128, 171));
            float rGlow = 66f + 8f * purrGlow;
            canvas.drawOval(-rGlow, -rGlow * 0.80f, rGlow, rGlow * 0.80f, p);
        }
        if (starFxEnabled) {
            p.setStyle(Paint.Style.FILL);
            p.setColor(Color.argb(190, 255, 241, 118));
            for (int sIdx = 0; sIdx < 4; sIdx++) {
                double aSt = (now / 1100.0) + sIdx * (Math.PI / 2.0);
                float sxp = (float) Math.cos(aSt) * 72f;
                float syp = (float) Math.sin(aSt) * 54f;
                canvas.drawCircle(sxp, syp, 2.6f, p);
            }
        }
        if (neonAura != 0) drawNeonAura(canvas);
        if (singularityAura != 0) drawSingularityAura(canvas);
        if (cape != 0) drawCape(canvas);
        if (wings != 0) drawWings(canvas);
        if (photonicWings != 0) drawPhotonicWings(canvas);
        if (jetpack != 0) drawJetpack(canvas, now);

        if (detailed != null) {
            p.setShader(null);
            p.setAlpha(255);
            canvas.drawBitmap(detailed, null, detailedDst, p);
        } else {
            if (frameGradCache == null || gradCacheFrame != frame || gradCacheShell != shell || gradCacheScreen != screen) {
                gradCacheFrame = frame;
                gradCacheShell = shell;
                gradCacheScreen = screen;
                frameGradCache = new LinearGradient(-60, -47, 60, 47, new int[]{mix(frame, Color.WHITE, .65f), frame, shade(frame, .53f)}, new float[]{0, .35f, 1}, Shader.TileMode.CLAMP);
                screenGradCache = new LinearGradient(0, -39, 0, 39, new int[]{Color.BLACK, shell, screen}, new float[]{0, .45f, 1}, Shader.TileMode.CLAMP);
            }
            p.setStyle(Paint.Style.FILL);
            p.setShader(frameGradCache);
            canvas.drawRoundRect(-62, -47, 62, 47, 22, 22, p);
            p.setShader(null);
            p.setStyle(Paint.Style.STROKE);
            p.setStrokeWidth(1);
            p.setColor(mix(frame, Color.WHITE, .75f));
            canvas.drawRoundRect(-60, -45, 60, 45, 20, 20, p);
            p.setStyle(Paint.Style.FILL);
            p.setShader(screenGradCache);
            canvas.drawRoundRect(-53, -38, 53, 38, 17, 17, p);
            p.setShader(null);
            p.setStyle(Paint.Style.STROKE);
            p.setStrokeWidth(1.2f);
            p.setColor(shade(frame, .35f));
            canvas.drawRoundRect(-53, -38, 53, 38, 17, 17, p);
            p.setStyle(Paint.Style.FILL);
        }

        boolean hasDetailed = detailed != null;
        if (tie != 0 && !(hasDetailed && skipTie)) drawTie(canvas);
        if (pizzaNecklace != 0 && !(hasDetailed && skipPizzaNecklace)) drawPizzaNecklace(canvas);
        if (goodBoyCollar != 0 && !(hasDetailed && skipGoodBoyCollar)) drawGoodBoyCollar(canvas);

        float eyeWMul = 1f;
        float eyeHMul = 1f;
        float eyeDyOff = 0f;
        float eyeSep = 24f;
        if (detailed != null) {
            eyeWMul = .78f;
            eyeHMul = .80f;
            eyeSep = 18f;
            if ("lula".equals(artId)) { eyeHMul = .65f; eyeDyOff = -5f; }
            else if ("jorge".equals(artId)) { eyeDyOff = -8f; }
            else if ("mimir".equals(artId)) { eyeDyOff = 9f; }
            else if ("luna".equals(artId)) { eyeDyOff = 7f; }
            else if ("palacio".equals(artId)) { eyeWMul = .72f; eyeHMul = .69f; eyeDyOff = -0.5f; }
            else if ("lupy".equals(artId)) { eyeWMul = .62f; eyeHMul = .58f; eyeDyOff = -0.5f; eyeSep = 15.5f; }
            else if ("dokkie".equals(artId)) { eyeWMul = .74f; eyeHMul = .69f; eyeDyOff = 1.5f; }
            else if ("delphy".equals(artId)) { eyeWMul = .72f; eyeHMul = .62f; eyeDyOff = 6.5f; }
            else if ("luke".equals(artId)) { eyeWMul = .69f; eyeHMul = .63f; eyeDyOff = -3.5f; }
        } else if (lulaStyle) {
            eyeWMul = .9f;
            eyeHMul = .9f;
        }

        float blink = now % 4800 < 110 ? .08f : 1;
        for (int side : eyeSides) {
            float w = shape[0] * eyeWMul;
            float h = Math.max(3, shape[1] * blink * eyeHMul);
            float cx = side * eyeSep;
            float cy = shape[5] + eyeDyOff;
            if (emotion.equals("curioso") && side == 1) h *= 1.15f;
            if (dramatic) {
                p.setStyle(Paint.Style.STROKE);
                p.setColor(eye);
                p.setStrokeWidth(5);
                p.setStrokeCap(Paint.Cap.ROUND);
                canvas.drawLine(cx - 11, cy - 11, cx + 11, cy + 11, p);
                canvas.drawLine(cx - 11, cy + 11, cx + 11, cy - 11, p);
                p.setStyle(Paint.Style.FILL);
                continue;
            }
            if (caressing || (hasLiving && ("stretch_yawn".equals(livingAnim) || "purr_glow".equals(livingAnim))) || winkSide == side) {
                p.setStyle(Paint.Style.STROKE);
                p.setColor(eye);
                p.setStrokeWidth(5);
                p.setStrokeCap(Paint.Cap.ROUND);
                canvas.drawArc(cx - 15, cy - 8, cx + 15, cy + 14, 180, 180, false, p);
                p.setStyle(Paint.Style.FILL);
                continue;
            }
            float top = cy - h / 2;
            eyePath.reset();
            eyePath.addRoundRect(cx - w / 2, top, cx + w / 2, top + h, Math.min(w, h) * .38f, Math.min(w, h) * .38f, Path.Direction.CW);
            if (blink > .5f) {
                float outer = cx + side * w / 2, inner = cx - side * w / 2;
                lidPath.reset();
                lidPath.moveTo(outer + side * 4, top - 40);
                lidPath.lineTo(inner - side * 4, top - 40);
                lidPath.lineTo(inner - side * 4, top + shape[2] * h);
                lidPath.lineTo(outer + side * 4, top + shape[3] * h);
                lidPath.close();
                eyePath.op(lidPath, Path.Op.DIFFERENCE);
                if (shape[4] > .02f) {
                    cutPath.reset();
                    float ch = h * shape[4] * 1.6f;
                    cutPath.addOval(cx - w * .75f, top + h - ch * .45f, cx + w * .75f, top + h - ch * .45f + ch, Path.Direction.CW);
                    eyePath.op(cutPath, Path.Op.DIFFERENCE);
                }
            }
            p.setColor(eye);
            p.setStyle(Paint.Style.FILL);
            canvas.drawPath(eyePath, p);
            if (blink > .5f && h >= 8) {
                canvas.save();
                canvas.clipPath(eyePath);
                if (starEyes) {
                    p.setStyle(Paint.Style.STROKE);
                    p.setStrokeWidth(2.2f);
                    p.setColor(Color.rgb(255, 245, 157));
                    float sye = top + h * .46f;
                    canvas.drawLine(cx - 6, sye, cx + 6, sye, p);
                    canvas.drawLine(cx, sye - 6, cx, sye + 6, p);
                    p.setStyle(Paint.Style.FILL);
                } else {
                    p.setColor(shine);
                    canvas.drawCircle(cx - w * .18f, top + h * (.24f + Math.max(shape[2], shape[3]) * .6f), 3.6f, p);
                }
                canvas.restore();
            }
        }

        if (blush > 0.02f) {
            p.setStyle(Paint.Style.FILL);
            p.setColor(Color.argb(Math.min(180, (int) (145 * blush)), 255, 118, 156));
            float bx = (detailed != null ? 18 : 24) + 12f;
            float by = shape[5] + 14f;
            canvas.drawOval(-bx - 8f, by - 4.5f, -bx + 8f, by + 4.5f, p);
            canvas.drawOval(bx - 8f, by - 4.5f, bx + 8f, by + 4.5f, p);
        }
        if (yawn > 0.08f) {
            p.setStyle(Paint.Style.FILL);
            p.setColor(Color.argb(215, 18, 24, 20));
            float ry = 4.5f + 6.5f * yawn;
            float rx = 6f + 4.5f * yawn;
            canvas.drawOval(-rx, shape[5] + 20f - ry, rx, shape[5] + 20f + ry, p);
            p.setStyle(Paint.Style.STROKE);
            p.setStrokeWidth(2.2f);
            p.setColor(eye);
            canvas.drawOval(-rx, shape[5] + 20f - ry, rx, shape[5] + 20f + ry, p);
            p.setStyle(Paint.Style.FILL);
        }

        if (bow != 0 && !(hasDetailed && skipBow)) drawBow(canvas);
        if (beard != 0 && !(hasDetailed && skipBeard)) drawBeard(canvas);
        if (helmet != 0 && !(hasDetailed && skipHelmet)) { drawFur(canvas); drawHelmet(canvas); }
        if (sash != 0 && !(hasDetailed && skipSash)) drawSash(canvas);
        if (glasses != 0) drawGlasses(canvas);
        if (shades != 0) drawShades(canvas);
        if (neuralVisor != 0) drawNeuralVisor(canvas);
        if (headset != 0) drawHeadset(canvas);
        if (crown != 0) drawCrown(canvas);
        if (synapticHalo != 0) drawSynapticHalo(canvas);
        if (wizardHat != 0) drawWizardHat(canvas);
        if (mustache != 0) drawMustache(canvas);
        if (topHat != 0) drawTopHat(canvas);
        if (pirateHat != 0) drawPirateHat(canvas);
        if (holoVisor != 0) drawHoloVisor(canvas);
        if (runicNecklace != 0) drawRunicNecklace(canvas);
        if (quantumCrown != 0) drawQuantumCrown(canvas);
        if (cosmicAntenna != 0) drawCosmicAntenna(canvas);
        if (neonMane != 0 && !(hasDetailed && skipNeonMane)) drawNeonMane(canvas);
        if (chefHat != 0 && !(hasDetailed && skipChefHat)) drawChefHat(canvas);
        if (dragonHorns != 0 && !(hasDetailed && skipDragonHorns)) drawDragonHorns(canvas);

        p.setStyle(Paint.Style.FILL);
        if (notebook) {
            int nbShell = "cyberpunk".equals(notebookTheme) ? Color.rgb(35, 25, 66)
                    : "retro".equals(notebookTheme) ? Color.rgb(28, 43, 30)
                    : "gold".equals(notebookTheme) ? Color.rgb(140, 109, 31)
                    : "pastel".equals(notebookTheme) ? Color.rgb(126, 107, 196)
                    : Color.rgb(95, 110, 103);
            int nbAccent = "cyberpunk".equals(notebookTheme) ? Color.rgb(0, 229, 255)
                    : "retro".equals(notebookTheme) ? Color.rgb(140, 255, 102)
                    : "gold".equals(notebookTheme) ? Color.rgb(255, 213, 79)
                    : "pastel".equals(notebookTheme) ? Color.rgb(255, 158, 187)
                    : Color.rgb(99, 229, 111);
            int nbBase = "cyberpunk".equals(notebookTheme) ? Color.rgb(255, 42, 133)
                    : "gold".equals(notebookTheme) ? Color.rgb(243, 217, 139)
                    : Color.rgb(160, 179, 164);
            p.setColor(nbShell);
            canvas.drawRoundRect(-42, 16, 42, 49, 4, 4, p);
            p.setColor(Color.rgb(16, 24, 19));
            canvas.drawRoundRect(-38, 20, 38, 45, 3, 3, p);
            p.setColor(nbAccent);
            if (notebookApp != null && !notebookApp.isEmpty()) {
                p.setTextSize(8f);
                p.setTextAlign(Paint.Align.CENTER);
                canvas.drawText(notebookApp, 0, 35, p);
                p.setTextAlign(Paint.Align.LEFT);
            } else {
                canvas.drawCircle(0, 32, 4, p);
            }
            p.setColor(nbBase);
            canvas.drawRoundRect(-48, 47, 48, 52, 3, 3, p);
        }
        if (weatherFxEnabled && weatherFx != null && !weatherFx.isEmpty()) {
            drawWeatherFx(canvas, now);
        }
        if (corner) {
            p.setColor(frame);
            p.setTextSize(10);
            p.setTypeface(mediumTypeface);
            canvas.drawText("CANTINHO", -25, -52, p);
        }
        if (badgeGlyph != null && !badgeGlyph.isEmpty()) {
            p.setColor("?".equals(badgeGlyph) ? Color.rgb(255, 213, 79) : Color.rgb(255, 82, 82));
            p.setTextSize(16f);
            p.setTypeface(mediumTypeface);
            canvas.drawText(badgeGlyph, 32f, -44f + (float) Math.sin(now / 180.0) * 3f, p);
        }
        if (dayNightEnabled && detailed == null) {
            int hour = Calendar.getInstance().get(Calendar.HOUR_OF_DAY);
            if (hour >= 20 || hour < 6) {
                p.setColor(Color.argb(28, 30, 56, 120));
                canvas.drawRoundRect(-60, -45, 60, 45, 20, 20, p);
            }
        }
        if (emotion.equals("dormindo")) {
            for (int i = 0; i < 3; i++) {
                float t = ((now / 2500f) + i / 3f) % 1;
                p.setColor(eye);
                p.setAlpha((int) (255 * Math.min(1, t * 5) * Math.pow(1 - t, .6)));
                p.setTextSize(8 + 9 * t);
                canvas.drawText("Z", 38 + 25 * t, -38 - 17 * t, p);
            }
            p.setAlpha(255);
        }

        if (!particles.isEmpty()) {
            for (int i = particles.size() - 1; i >= 0; i--) {
                Particle pt = particles.get(i);
                pt.x += pt.vx * dt;
                pt.y += pt.vy * dt;
                if ("confetti".equals(pt.kind)) pt.vy += 155f * dt;
                pt.age += dt;
                if (pt.age >= pt.life) {
                    particles.remove(i);
                    continue;
                }
                int alpha = (int) (255 * Math.max(0f, 1f - pt.age / pt.life));
                p.setColor(Color.argb(alpha, Color.red(pt.color), Color.green(pt.color), Color.blue(pt.color)));
                if ("hearts".equals(pt.kind)) {
                    p.setTextSize(12);
                    canvas.drawText("♥", pt.x, pt.y, p);
                } else if ("stars".equals(pt.kind)) {
                    p.setTextSize(12);
                    canvas.drawText("★", pt.x, pt.y, p);
                } else if ("notes".equals(pt.kind)) {
                    p.setTextSize(13);
                    canvas.drawText("♪", pt.x, pt.y, p);
                } else if ("confetti".equals(pt.kind)) {
                    canvas.drawRect(pt.x - 3.5f, pt.y - 2.2f, pt.x + 3.5f, pt.y + 2.2f, p);
                } else if ("smoke".equals(pt.kind)) {
                    canvas.drawCircle(pt.x, pt.y, 6f, p);
                } else if ("flame".equals(pt.kind)) {
                    canvas.drawCircle(pt.x, pt.y, 4.4f, p);
                } else {
                    canvas.drawCircle(pt.x, pt.y, 3.2f, p);
                }
            }
            p.setAlpha(255);
        }

        if (ninjaLayer >= 0) canvas.restoreToCount(ninjaLayer);
        canvas.restore();
        boolean weatherAnimated = weatherFxEnabled && ("rain".equals(weatherFx) || "storm".equals(weatherFx)
                || "hot".equals(weatherFx) || "cold".equals(weatherFx));
        boolean activeAnim = now < portalUntil || now < danceUntil || now < ninjaUntil || now < dramaUntil
                || hasLiving || jetpackThrust > 0.05f || weatherAnimated || starFxEnabled;
        if ((autoAnimate || !particles.isEmpty() || activeAnim) && isShown()) {
            long delay = (!particles.isEmpty() || activeAnim) ? 33 : (emotion.equals("dormindo") ? 180 : 66);
            postInvalidateDelayed(delay);
        }
    }

    private void drawWeatherFx(Canvas c, long now) {
        float t = now / 1000f;
        if ("rain".equals(weatherFx) || "storm".equals(weatherFx)) {
            p.setStyle(Paint.Style.STROKE);
            p.setStrokeWidth(1.8f);
            p.setColor("storm".equals(weatherFx) ? Color.argb(200, 144, 202, 249) : Color.argb(195, 79, 195, 247));
            for (int i = 0; i < 7; i++) {
                float rx = -60f + ((i * 22f + t * 28f) % 120f);
                float ry = -55f + ((i * 23f + t * 130f) % 105f);
                c.drawLine(rx, ry, rx - 4f, ry + 10f, p);
            }
            if (hasUmbrella) {
                p.setColor(Color.rgb(236, 239, 241));
                c.drawLine(0f, -64f, 0f, -44f, p);
                p.setStyle(Paint.Style.FILL);
                p.setColor("storm".equals(weatherFx) ? Color.rgb(126, 87, 194) : Color.rgb(41, 182, 246));
                c.drawArc(-38f, -80f, 38f, -44f, 180f, 180f, true, p);
            }
            p.setStyle(Paint.Style.FILL);
        } else if ("hot".equals(weatherFx)) {
            p.setStyle(Paint.Style.FILL);
            p.setColor(Color.argb(220, 255, 213, 79));
            c.drawCircle(52f, -44f, 8f, p);
            p.setStyle(Paint.Style.STROKE);
            p.setStrokeWidth(1.8f);
            p.setColor(Color.argb(220, 255, 179, 0));
            for (int k = 0; k < 6; k++) {
                double ang = t * 0.8 + k * (Math.PI / 3.0);
                c.drawLine(52f + (float) Math.cos(ang) * 10f, -44f + (float) Math.sin(ang) * 10f,
                        52f + (float) Math.cos(ang) * 14f, -44f + (float) Math.sin(ang) * 14f, p);
            }
            p.setStyle(Paint.Style.FILL);
        } else if ("cold".equals(weatherFx)) {
            p.setStyle(Paint.Style.FILL);
            p.setColor(Color.argb(215, 225, 245, 254));
            for (int i = 0; i < 6; i++) {
                float sx = -54f + ((i * 23f + (float) Math.sin(t * 1.4 + i) * 10f) % 108f);
                float sy = -52f + ((i * 21f + t * 34f) % 98f);
                c.drawCircle(sx, sy, 2.5f, p);
            }
            if (hasScarf) {
                p.setColor(Color.rgb(239, 83, 80));
                c.drawRoundRect(-30f, 32f, 30f, 42f, 4f, 4f, p);
                c.drawRoundRect(12f, 38f, 22f, 52f, 3f, 3f, p);
            }
        } else if ("night".equals(weatherFx)) {
            p.setStyle(Paint.Style.FILL);
            p.setColor(Color.argb(210, 255, 241, 118));
            p.setTextSize(11f);
            c.drawText("✦", 46f, -40f, p);
        }
    }

    private void drawNeonAura(Canvas c) {
        p.setStyle(Paint.Style.STROKE);
        int[] alphas = {50, 95, 160};
        float[] expands = {11f, 7f, 3.5f};
        float[] widths = {6f, 4f, 2.2f};
        for (int i = 0; i < 3; i++) {
            p.setColor(Color.argb(alphas[i], Color.red(neonAura), Color.green(neonAura), Color.blue(neonAura)));
            p.setStrokeWidth(widths[i]);
            c.drawRoundRect(-62 - expands[i], -47 - expands[i], 62 + expands[i], 47 + expands[i], 24, 24, p);
        }
        p.setStyle(Paint.Style.FILL);
    }

    private void drawSingularityAura(Canvas c) {
        p.setStyle(Paint.Style.STROKE);
        for (int i = 0; i < 3; i++) {
            float exp = 14f - i * 4.5f;
            p.setColor(Color.argb(55 + i * 48, Color.red(singularityAura), Color.green(singularityAura), Color.blue(singularityAura)));
            p.setStrokeWidth(5f - i * 1.2f);
            c.drawOval(-68 - exp, -52 - exp, 68 + exp, 52 + exp, p);
        }
        p.setStyle(Paint.Style.FILL);
    }

    private void drawPhotonicWings(Canvas c) {
        p.setStyle(Paint.Style.FILL);
        p.setColor(Color.argb(185, Color.red(photonicWings), Color.green(photonicWings), Color.blue(photonicWings)));
        for (int side : eyeSides) {
            Path w = new Path();
            w.moveTo(side * 56f, -12f);
            w.lineTo(side * 90f, -32f);
            w.lineTo(side * 80f, 0f);
            w.lineTo(side * 92f, 14f);
            w.lineTo(side * 56f, 20f);
            w.close();
            c.drawPath(w, p);
        }
    }

    private void drawHoloVisor(Canvas c) {
        p.setStyle(Paint.Style.FILL);
        p.setColor(Color.argb(95, Color.red(holoVisor), Color.green(holoVisor), Color.blue(holoVisor)));
        c.drawRoundRect(-48f, -17f, 48f, 9f, 10f, 10f, p);
        p.setStyle(Paint.Style.STROKE);
        p.setStrokeWidth(2.2f);
        p.setColor(holoVisor);
        c.drawRoundRect(-48f, -17f, 48f, 9f, 10f, 10f, p);
        p.setStyle(Paint.Style.FILL);
    }

    private void drawRunicNecklace(Canvas c) {
        p.setStyle(Paint.Style.STROKE);
        p.setStrokeWidth(2.4f);
        p.setColor(runicNecklace);
        c.drawArc(-34f, 14f, 34f, 42f, 20f, 140f, false, p);
        p.setStyle(Paint.Style.FILL);
        p.setColor(Color.parseColor("#00e5ff"));
        c.drawCircle(0f, 40f, 5f, p);
    }

    private void drawQuantumCrown(Canvas c) {
        p.setStyle(Paint.Style.FILL);
        p.setColor(quantumCrown);
        Path cr = new Path();
        cr.moveTo(-26f, -46f);
        cr.lineTo(-30f, -68f);
        cr.lineTo(-14f, -56f);
        cr.lineTo(0f, -74f);
        cr.lineTo(14f, -56f);
        cr.lineTo(30f, -68f);
        cr.lineTo(26f, -46f);
        cr.close();
        c.drawPath(cr, p);
        p.setColor(Color.WHITE);
        c.drawCircle(0f, -59f, 3.8f, p);
    }

    private void drawCosmicAntenna(Canvas c) {
        p.setStyle(Paint.Style.STROKE);
        p.setStrokeWidth(3f);
        p.setColor(cosmicAntenna);
        c.drawLine(0f, -45f, 0f, -72f, p);
        p.setStyle(Paint.Style.FILL);
        c.drawCircle(0f, -75f, 6f, p);
    }

    private void drawGlasses(Canvas c) {
        p.setColor(glasses);
        p.setStyle(Paint.Style.STROKE);
        p.setStrokeWidth(2);
        for (int side : exhaustSides) {
            c.drawRoundRect(side * 24 - 21, -25, side * 24 + 21, 27, 10, 10, p);
            p.setStrokeWidth(5);
            c.drawLine(side * 24 - 17, -25, side * 24 + 17, -25, p);
            p.setStrokeWidth(2);
        }
        c.drawLine(-3, -18, 3, -18, p);
        p.setStyle(Paint.Style.FILL);
    }

    private void drawShades(Canvas c) {
        for (int side : exhaustSides) {
            float l = side * 24 - 22, t = -16, r = side * 24 + 22, b = 12;
            p.setStyle(Paint.Style.FILL);
            p.setColor(Color.argb(215, Color.red(shades), Color.green(shades), Color.blue(shades)));
            c.drawRoundRect(l, t, r, b, 8, 8, p);
            p.setStyle(Paint.Style.STROKE);
            p.setColor(Color.rgb(207, 216, 220));
            p.setStrokeWidth(2);
            c.drawRoundRect(l, t, r, b, 8, 8, p);
        }
        p.setStrokeWidth(3);
        c.drawLine(-4, -5, 4, -5, p);
        p.setStyle(Paint.Style.FILL);
    }

    private void drawHeadset(Canvas c) {
        p.setStyle(Paint.Style.STROKE);
        p.setColor(Color.rgb(38, 50, 56));
        p.setStrokeWidth(6);
        c.drawArc(-66, -56, 66, 36, 190, 160, false, p);
        p.setColor(headset);
        p.setStrokeWidth(2.4f);
        c.drawArc(-66, -56, 66, 36, 198, 144, false, p);
        for (int side : exhaustSides) {
            p.setStyle(Paint.Style.FILL);
            p.setColor(Color.rgb(38, 50, 56));
            c.drawRoundRect(side * 62 - 9, -16, side * 62 + 9, 18, 7, 7, p);
            p.setStyle(Paint.Style.STROKE);
            p.setColor(headset);
            p.setStrokeWidth(2);
            c.drawRoundRect(side * 62 - 9, -16, side * 62 + 9, 18, 7, 7, p);
        }
        p.setStyle(Paint.Style.FILL);
    }

    private void drawCrown(Canvas c) {
        Path poly = new Path();
        poly.moveTo(-24, -44);
        poly.lineTo(-28, -64);
        poly.lineTo(-11, -52);
        poly.lineTo(0, -68);
        poly.lineTo(11, -52);
        poly.lineTo(28, -64);
        poly.lineTo(24, -44);
        poly.close();
        p.setStyle(Paint.Style.FILL);
        p.setShader(new LinearGradient(0, -68, 0, -44, mix(crown, Color.WHITE, .42f), shade(crown, .78f), Shader.TileMode.CLAMP));
        c.drawPath(poly, p);
        p.setShader(null);
        p.setStyle(Paint.Style.STROKE);
        p.setColor(shade(crown, 0.55f));
        p.setStrokeWidth(1.8f);
        c.drawPath(poly, p);
        p.setStyle(Paint.Style.FILL);
        p.setColor(Color.rgb(229, 57, 53));
        c.drawCircle(0, -51, 3.4f, p);
        p.setColor(Color.argb(200, 255, 255, 255));
        c.drawCircle(-1f, -52.2f, 1.1f, p);
    }

    private void drawWizardHat(Canvas c) {
        p.setStyle(Paint.Style.FILL);
        p.setShader(new LinearGradient(-46, -52, 46, -38, mix(wizardHat, Color.WHITE, .28f), shade(wizardHat, .68f), Shader.TileMode.CLAMP));
        c.drawOval(-46, -52, 46, -38, p);
        Path cone = new Path();
        cone.moveTo(-28, -44);
        cone.lineTo(4, -84);
        cone.lineTo(26, -44);
        cone.close();
        p.setShader(new LinearGradient(-10, -84, 16, -44, mix(wizardHat, Color.WHITE, .36f), shade(wizardHat, .62f), Shader.TileMode.CLAMP));
        c.drawPath(cone, p);
        p.setShader(null);
        p.setStyle(Paint.Style.STROKE);
        p.setColor(shade(wizardHat, .45f));
        p.setStrokeWidth(1.5f);
        c.drawPath(cone, p);
        p.setStyle(Paint.Style.FILL);
        p.setColor(Color.rgb(255, 213, 79));
        c.drawRoundRect(-26, -49, 26, -43, 2, 2, p);
        c.drawCircle(0, -64, 3.2f, p);
    }

    private void drawBow(Canvas c) {
        p.setStyle(Paint.Style.FILL);
        p.setShader(new LinearGradient(-53, -57, -17, -37, mix(bow, Color.WHITE, .35f), shade(bow, .72f), Shader.TileMode.CLAMP));
        Path ribbon = new Path();
        ribbon.moveTo(-35, -47);
        ribbon.lineTo(-53, -57);
        ribbon.lineTo(-53, -37);
        ribbon.close();
        ribbon.moveTo(-35, -47);
        ribbon.lineTo(-17, -57);
        ribbon.lineTo(-17, -37);
        ribbon.close();
        c.drawPath(ribbon, p);
        p.setShader(null);
        p.setStyle(Paint.Style.STROKE);
        p.setColor(shade(bow, .52f));
        p.setStrokeWidth(1.5f);
        c.drawPath(ribbon, p);
        p.setStyle(Paint.Style.FILL);
        p.setColor(mix(bow, Color.WHITE, .22f));
        c.drawCircle(-35, -47, 5.2f, p);
    }

    private void drawBeard(Canvas c) {
        p.setStyle(Paint.Style.FILL);
        p.setShader(new LinearGradient(0, 18, 0, 50, mix(beard, Color.WHITE, .25f), shade(beard, .78f), Shader.TileMode.CLAMP));
        Path hair = new Path();
        hair.moveTo(-40, 18);
        hair.quadTo(-37, 47, 0, 49);
        hair.quadTo(37, 47, 40, 18);
        hair.quadTo(23, 35, 0, 29);
        hair.quadTo(-23, 35, -40, 18);
        c.drawPath(hair, p);
        p.setShader(null);
        p.setStyle(Paint.Style.STROKE);
        p.setColor(shade(beard, .62f));
        p.setStrokeWidth(1.4f);
        c.drawPath(hair, p);
        p.setStyle(Paint.Style.FILL);
    }

    private int mix(int a, int b, float t) {
        return Color.rgb(Math.round(Color.red(a) * (1 - t) + Color.red(b) * t), Math.round(Color.green(a) * (1 - t) + Color.green(b) * t), Math.round(Color.blue(a) * (1 - t) + Color.blue(b) * t));
    }

    private void drawFur(Canvas c) {
        p.setStyle(Paint.Style.FILL);
        for (int i = 0; i < 16; i++) {
            float x = -61 + i * 8, y = 35 + (float) Math.sin(i * .8) * 4;
            p.setColor(i % 2 == 0 ? 0xffbfa184 : 0xff765a44);
            c.drawOval(x - 8, y - 5, x + 10, y + 12, p);
        }
    }

    private void drawSash(Canvas c) {
        c.save();
        Path clip = new Path();
        clip.addRoundRect(-60, -45, 60, 45, 20, 20, Path.Direction.CW);
        c.clipPath(clip);
        p.setColor(sash);
        Path band = new Path();
        band.moveTo(-63, 45); band.lineTo(63, 10); band.lineTo(63, 31); band.lineTo(-63, 66); band.close();
        c.drawPath(band, p);
        p.setColor(0xffefcd58);
        Path stripe = new Path();
        stripe.moveTo(-63, 53); stripe.lineTo(63, 18); stripe.lineTo(63, 24); stripe.lineTo(-63, 59); stripe.close();
        c.drawPath(stripe, p);
        c.drawCircle(11, 39, 8, p);
        p.setColor(0xff194c92);
        c.drawCircle(11, 39, 5, p);
        c.restore();
    }

    private int shade(int color, float factor) {
        return Color.rgb(Math.round(Color.red(color) * factor), Math.round(Color.green(color) * factor), Math.round(Color.blue(color) * factor));
    }

    private void drawHelmet(Canvas c) {
        final int brass = Color.rgb(211, 180, 125), ivory = Color.rgb(234, 223, 195), outline = Color.rgb(48, 63, 68);
        Path horn = new Path();
        horn.moveTo(-42, -42);
        horn.cubicTo(-60, -38, -75, -48, -67, -65);
        horn.cubicTo(-66, -53, -57, -48, -44, -51);
        horn.close();
        for (int side : new int[]{1, -1}) {
            c.save(); c.scale(side, 1);
            p.setStyle(Paint.Style.FILL); p.setColor(ivory); c.drawPath(horn, p);
            p.setStyle(Paint.Style.STROKE); p.setColor(outline); p.setStrokeWidth(1.6f); c.drawPath(horn, p);
            c.restore();
        }
        Path cap = new Path();
        cap.moveTo(-47, -35); cap.cubicTo(-45, -53, -27, -65, 0, -64); cap.cubicTo(27, -65, 45, -53, 47, -35);
        cap.lineTo(47, -30); cap.lineTo(-47, -30); cap.close();
        p.setStyle(Paint.Style.FILL); p.setColor(helmet); c.drawPath(cap, p);
        p.setStyle(Paint.Style.STROKE); p.setStrokeWidth(1.8f); p.setColor(outline); c.drawPath(cap, p);
        p.setStyle(Paint.Style.FILL); p.setColor(brass); c.drawRoundRect(-49, -39, 49, -29, 4, 4, p);
        c.drawRoundRect(-5, -63, 5, -29, 2, 2, p);
    }

    private void drawTie(Canvas c) {
        p.setStyle(Paint.Style.FILL);
        p.setShader(new LinearGradient(0, 22, 0, 46, mix(tie, Color.WHITE, .32f), shade(tie, .66f), Shader.TileMode.CLAMP));
        Path path = new Path();
        path.moveTo(-5, 22); path.lineTo(5, 22); path.lineTo(4, 29); path.lineTo(7, 41); path.lineTo(0, 45); path.lineTo(-7, 41); path.lineTo(-4, 29); path.close();
        c.drawPath(path, p);
        p.setShader(null);
        p.setStyle(Paint.Style.STROKE);
        p.setColor(shade(tie, .48f));
        p.setStrokeWidth(1.3f);
        c.drawPath(path, p);
        p.setStyle(Paint.Style.FILL);
    }

    private void drawCape(Canvas c) {
        p.setStyle(Paint.Style.FILL);
        p.setShader(new LinearGradient(0, -10, 0, 50, mix(cape, Color.WHITE, .22f), shade(cape, .58f), Shader.TileMode.CLAMP));
        Path path = new Path();
        path.moveTo(-50, -10); path.lineTo(-72, 50); path.lineTo(0, 42); path.lineTo(72, 50); path.lineTo(50, -10); path.close();
        c.drawPath(path, p);
        p.setShader(null);
        p.setStyle(Paint.Style.STROKE);
        p.setColor(shade(cape, .45f));
        p.setStrokeWidth(1.5f);
        c.drawPath(path, p);
        p.setStyle(Paint.Style.FILL);
    }

    private void drawWings(Canvas c) {
        for (int side : exhaustSides) {
            p.setStyle(Paint.Style.FILL);
            p.setShader(new LinearGradient(side * 56, -24, side * 84, 18, mix(wings, Color.WHITE, .4f), shade(wings, .72f), Shader.TileMode.CLAMP));
            Path w = new Path();
            w.moveTo(side * 56, -6); w.lineTo(side * 82, -24); w.lineTo(side * 76, 2); w.lineTo(side * 84, 16); w.lineTo(side * 56, 18); w.close();
            c.drawPath(w, p);
            p.setShader(null);
            p.setStyle(Paint.Style.STROKE);
            p.setColor(shade(wings, .55f));
            p.setStrokeWidth(1.5f);
            c.drawPath(w, p);
        }
        p.setStyle(Paint.Style.FILL);
    }

    private void drawMustache(Canvas c) {
        for (int side : exhaustSides) {
            p.setStyle(Paint.Style.FILL);
            p.setShader(new LinearGradient(0, 10, side * 32, 26, mix(mustache, Color.WHITE, .24f), shade(mustache, .62f), Shader.TileMode.CLAMP));
            Path m = new Path();
            m.moveTo(0, 14);
            m.cubicTo(side * 12, 8, side * 26, 22, side * 32, 12);
            m.cubicTo(side * 24, 28, side * 8, 24, 0, 19);
            m.close();
            c.drawPath(m, p);
            p.setShader(null);
            p.setStyle(Paint.Style.STROKE);
            p.setColor(shade(mustache, .42f));
            p.setStrokeWidth(1.2f);
            c.drawPath(m, p);
        }
        p.setStyle(Paint.Style.FILL);
    }

    private void drawTopHat(Canvas c) {
        p.setStyle(Paint.Style.FILL);
        p.setShader(new LinearGradient(-25, -82, 25, -41, mix(topHat, Color.WHITE, .26f), shade(topHat, .55f), Shader.TileMode.CLAMP));
        c.drawRoundRect(-42, -50, 42, -41, 4, 4, p);
        c.drawRoundRect(-25, -82, 25, -48, 4, 4, p);
        p.setShader(null);
        p.setStyle(Paint.Style.STROKE);
        p.setColor(shade(topHat, .35f));
        p.setStrokeWidth(1.4f);
        c.drawRoundRect(-25, -82, 25, -48, 4, 4, p);
        p.setStyle(Paint.Style.FILL);
        p.setColor(Color.rgb(229, 57, 53));
        c.drawRect(-24, -55, 24, -49, p);
    }

    private void drawPirateHat(Canvas c) {
        p.setStyle(Paint.Style.FILL);
        p.setShader(new LinearGradient(0, -74, 0, -40, mix(pirateHat, Color.WHITE, .24f), shade(pirateHat, .52f), Shader.TileMode.CLAMP));
        Path hat = new Path();
        hat.moveTo(-48, -40);
        hat.cubicTo(-34, -74, 34, -74, 48, -40);
        hat.close();
        c.drawPath(hat, p);
        p.setShader(null);
        p.setStyle(Paint.Style.STROKE);
        p.setColor(Color.rgb(255, 213, 79));
        p.setStrokeWidth(1.6f);
        c.drawPath(hat, p);
        p.setStyle(Paint.Style.FILL);
        p.setColor(Color.WHITE);
        c.drawOval(-6, -61, 6, -51, p);
        p.setStyle(Paint.Style.STROKE);
        p.setStrokeWidth(2f);
        c.drawLine(-8, -48, 8, -54, p);
        c.drawLine(-8, -54, 8, -48, p);
        p.setStyle(Paint.Style.FILL);
    }

    private void drawJetpack(Canvas c, long now) {
        float t = Math.max(0f, Math.min(1f, jetpackThrust));
        for (int side : exhaustSides) {
            float cx = side * 70f;
            p.setStyle(Paint.Style.FILL);
            p.setColor(shade(jetpack, .72f));
            float sx = side < 0 ? -68f : 44f;
            c.drawRoundRect(sx, -12f, sx + 24f, 8f, 4f, 4f, p);

            Path fin = new Path();
            fin.moveTo(cx + side * 9f, -10f);
            fin.lineTo(cx + side * 19f, 6f);
            fin.lineTo(cx + side * 18f, 22f);
            fin.lineTo(cx + side * 8f, 20f);
            fin.close();
            p.setColor(Color.rgb(255, 112, 67));
            c.drawPath(fin, p);

            p.setShader(new LinearGradient(cx - 11.5f, -34f, cx + 11.5f, 28f, mix(jetpack, Color.WHITE, .40f), shade(jetpack, .56f), Shader.TileMode.CLAMP));
            c.drawRoundRect(cx - 11.5f, -34f, cx + 11.5f, 28f, 10f, 10f, p);
            p.setShader(null);
            p.setStyle(Paint.Style.STROKE);
            p.setColor(shade(jetpack, .40f));
            p.setStrokeWidth(1.7f);
            c.drawRoundRect(cx - 11.5f, -34f, cx + 11.5f, 28f, 10f, 10f, p);

            p.setStyle(Paint.Style.FILL);
            p.setColor(Color.rgb(236, 239, 241));
            c.drawOval(cx - 7f, -29f, cx + 7f, -21f, p);
            p.setColor(Color.rgb(255, 112, 67));
            c.drawRect(cx - 10.5f, -16f, cx + 10.5f, -10f, p);
            p.setColor(t > 0.05f ? Color.rgb(0, 229, 255) : Color.rgb(77, 208, 225));
            c.drawCircle(cx + side * 2f, 2f, 4.2f, p);
            p.setColor(Color.rgb(224, 247, 250));
            c.drawCircle(cx + side * 2f, 1f, 1.8f, p);

            Path nozzle = new Path();
            nozzle.moveTo(cx - 9f, 27f);
            nozzle.lineTo(cx + 9f, 27f);
            nozzle.lineTo(cx + 12f, 38f);
            nozzle.lineTo(cx - 12f, 38f);
            nozzle.close();
            p.setColor(Color.rgb(38, 50, 56));
            c.drawPath(nozzle, p);

            if (t > 0.05f) {
                float flick = 1f + 0.22f * (float) Math.sin(now / 36.0 + side * 1.4);
                float outerLen = (26f + 30f * t) * flick;
                float innerLen = outerLen * 0.58f;
                Path outer = new Path();
                outer.moveTo(cx - 9f, 38f);
                outer.lineTo(cx + 9f, 38f);
                outer.lineTo(cx, 38f + outerLen);
                outer.close();
                p.setShader(new LinearGradient(cx, 38f, cx, 38f + outerLen, Color.argb(245, 255, 238, 88), Color.argb(45, 255, 61, 0), Shader.TileMode.CLAMP));
                c.drawPath(outer, p);
                p.setShader(null);

                Path inner = new Path();
                inner.moveTo(cx - 4.8f, 38f);
                inner.lineTo(cx + 4.8f, 38f);
                inner.lineTo(cx, 38f + innerLen);
                inner.close();
                p.setColor(Color.argb(240, 224, 247, 250));
                c.drawPath(inner, p);
            }
        }
        p.setStyle(Paint.Style.FILL);
    }

    private void drawNeuralVisor(Canvas c) {
        p.setStyle(Paint.Style.FILL);
        p.setColor(Color.argb(120, Color.red(neuralVisor), Color.green(neuralVisor), Color.blue(neuralVisor)));
        c.drawRoundRect(-46f, -18f, 46f, 12f, 12f, 12f, p);
        p.setStyle(Paint.Style.STROKE);
        p.setColor(mix(neuralVisor, Color.WHITE, .28f));
        p.setStrokeWidth(2.4f);
        c.drawRoundRect(-46f, -18f, 46f, 12f, 12f, 12f, p);
        p.setColor(Color.argb(215, 0, 245, 212));
        p.setStrokeWidth(2f);
        c.drawLine(-38f, -3f, -10f, -3f, p);
        c.drawLine(10f, -3f, 38f, -3f, p);
        p.setStyle(Paint.Style.FILL);
        c.drawCircle(-44f, -3f, 3.4f, p);
        c.drawCircle(44f, -3f, 3.4f, p);
    }

    private void drawSynapticHalo(Canvas c) {
        p.setStyle(Paint.Style.STROKE);
        p.setColor(Color.argb(80, Color.red(synapticHalo), Color.green(synapticHalo), Color.blue(synapticHalo)));
        p.setStrokeWidth(7.5f);
        c.drawOval(-38f, -72f, 38f, -54f, p);
        p.setColor(mix(synapticHalo, Color.WHITE, .25f));
        p.setStrokeWidth(2.6f);
        c.drawOval(-38f, -72f, 38f, -54f, p);
        p.setStyle(Paint.Style.FILL);
        float[][] nodes = {{-34f, -63f}, {-16f, -71f}, {0f, -56f}, {16f, -71f}, {34f, -63f}};
        for (float[] nd : nodes) {
            p.setColor(synapticHalo);
            c.drawCircle(nd[0], nd[1], 4.0f, p);
            p.setColor(Color.WHITE);
            c.drawCircle(nd[0], nd[1], 1.7f, p);
        }
    }

    private void drawPizzaNecklace(Canvas c) {
        p.setStyle(Paint.Style.STROKE);
        p.setColor(Color.rgb(198, 40, 40));
        p.setStrokeWidth(2.4f);
        p.setStrokeCap(Paint.Cap.ROUND);
        c.drawArc(-34f, 16f, 34f, 44f, 20f, 140f, false, p);
        Path slice = new Path();
        slice.moveTo(-9f, 36f);
        slice.lineTo(9f, 36f);
        slice.lineTo(0f, 56f);
        slice.close();
        p.setStyle(Paint.Style.FILL);
        p.setColor(pizzaNecklace);
        c.drawPath(slice, p);
        p.setStyle(Paint.Style.STROKE);
        p.setColor(Color.rgb(141, 78, 21));
        p.setStrokeWidth(1.6f);
        c.drawPath(slice, p);
        p.setColor(Color.rgb(217, 130, 43));
        p.setStrokeWidth(3.0f);
        c.drawLine(-9f, 36f, 9f, 36f, p);
        p.setStyle(Paint.Style.FILL);
        p.setColor(Color.rgb(211, 47, 47));
        c.drawCircle(-2.5f, 42.5f, 2.1f, p);
        c.drawCircle(3.0f, 44.0f, 1.9f, p);
        c.drawCircle(0.0f, 49.0f, 1.8f, p);
    }

    private void drawNeonMane(Canvas c) {
        Path tuft = new Path();
        tuft.moveTo(-26f, -42f);
        tuft.lineTo(-16f, -64f);
        tuft.lineTo(-4f, -54f);
        tuft.lineTo(6f, -70f);
        tuft.lineTo(16f, -54f);
        tuft.lineTo(28f, -62f);
        tuft.lineTo(24f, -40f);
        tuft.close();
        p.setStyle(Paint.Style.STROKE);
        p.setColor(Color.argb(95, Color.red(neonMane), Color.green(neonMane), Color.blue(neonMane)));
        p.setStrokeWidth(4.5f);
        c.drawPath(tuft, p);
        p.setStyle(Paint.Style.FILL);
        p.setColor(neonMane);
        c.drawPath(tuft, p);
        p.setStyle(Paint.Style.STROKE);
        p.setColor(shade(neonMane, .62f));
        p.setStrokeWidth(1.8f);
        c.drawPath(tuft, p);
        p.setStyle(Paint.Style.FILL);
        p.setColor(Color.rgb(38, 50, 56));
        c.drawRoundRect(-64f, -14f, -54f, 14f, 4f, 4f, p);
        c.drawRoundRect(54f, -14f, 64f, 14f, 4f, 4f, p);
        p.setStyle(Paint.Style.STROKE);
        p.setColor(neonMane);
        p.setStrokeWidth(2.0f);
        c.drawRoundRect(-64f, -14f, -54f, 14f, 4f, 4f, p);
        c.drawRoundRect(54f, -14f, 64f, 14f, 4f, 4f, p);
        p.setStyle(Paint.Style.FILL);
    }

    private void drawGoodBoyCollar(Canvas c) {
        p.setStyle(Paint.Style.FILL);
        p.setColor(goodBoyCollar);
        c.drawRoundRect(-44f, 34f, 44f, 45f, 5f, 5f, p);
        p.setStyle(Paint.Style.STROKE);
        p.setColor(shade(goodBoyCollar, .65f));
        p.setStrokeWidth(1.8f);
        c.drawRoundRect(-44f, 34f, 44f, 45f, 5f, 5f, p);
        p.setStyle(Paint.Style.FILL);
        p.setColor(Color.rgb(255, 213, 79));
        c.drawCircle(0f, 48f, 7.5f, p);
        p.setStyle(Paint.Style.STROKE);
        p.setColor(Color.rgb(178, 135, 4));
        p.setStrokeWidth(1.6f);
        c.drawCircle(0f, 48f, 7.5f, p);
        p.setStyle(Paint.Style.FILL);
        p.setColor(Color.rgb(141, 91, 0));
        c.drawOval(-2.8f, 47.3f, 2.8f, 51.7f, p);
        c.drawCircle(-3.0f, 45.2f, 1.2f, p);
        c.drawCircle(0.0f, 44.0f, 1.2f, p);
        c.drawCircle(3.0f, 45.2f, 1.2f, p);
    }

    private void drawChefHat(Canvas c) {
        c.save();
        c.translate(-6f, -44f);
        c.rotate(-10f);
        p.setStyle(Paint.Style.FILL);
        p.setColor(chefHat);
        c.drawOval(-25f, -26f, -3f, -6f, p);
        c.drawOval(-13f, -33f, 13f, -9f, p);
        c.drawOval(3f, -26f, 25f, -6f, p);
        c.drawRoundRect(-18f, -14f, 18f, 1f, 4f, 4f, p);
        p.setStyle(Paint.Style.STROKE);
        p.setColor(Color.rgb(69, 90, 100));
        p.setStrokeWidth(1.8f);
        c.drawRoundRect(-18f, -14f, 18f, 1f, 4f, 4f, p);
        p.setStyle(Paint.Style.FILL);
        p.setColor(Color.rgb(20, 184, 166));
        c.drawRoundRect(-18f, -3f, 18f, 3f, 2f, 2f, p);
        c.restore();
    }

    private void drawDragonHorns(Canvas c) {
        for (int side : eyeSides) {
            Path horn = new Path();
            horn.moveTo(side * 22f, -43f);
            horn.lineTo(side * 36f, -68f);
            horn.lineTo(side * 29f, -56f);
            horn.lineTo(side * 12f, -45f);
            horn.close();
            p.setStyle(Paint.Style.FILL);
            p.setColor(dragonHorns);
            c.drawPath(horn, p);
            p.setStyle(Paint.Style.STROKE);
            p.setColor(shade(dragonHorns, .68f));
            p.setStrokeWidth(1.8f);
            c.drawPath(horn, p);
        }
        p.setStyle(Paint.Style.STROKE);
        p.setColor(Color.rgb(212, 238, 252));
        p.setStrokeWidth(2.6f);
        p.setStrokeCap(Paint.Cap.ROUND);
        c.drawLine(-8f, -38f, 0f, -45f, p);
        c.drawLine(0f, -45f, 8f, -38f, p);
        p.setStyle(Paint.Style.FILL);
    }
}
