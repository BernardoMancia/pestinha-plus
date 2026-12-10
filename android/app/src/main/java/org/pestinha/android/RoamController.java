package org.pestinha.android;

import java.util.Random;

final class RoamController {
    static final class StepOutput {
        float vx;
        float vy;
        float jetpackThrust;
        boolean emitExhaust;
        boolean autoLaunchedJetpack;
    }

    private final Random rng;
    private float roamTargetX = -1f;
    private long roamDeadlineMs = 0L;
    private long nextRoamAtMs = 0L;

    boolean jetpackFlying = false;
    boolean jetpackLanding = false;
    float jetpackFuel = 1.0f;
    private float jetpackTargetX = 200f;
    private float jetpackTargetY = 200f;
    private long jetpackUntilMs = 0L;
    private long jetpackCooldownUntilMs = 0L;

    RoamController() {
        this(new Random());
    }

    RoamController(Random rng) {
        this.rng = rng;
    }

    float targetX() {
        return roamTargetX;
    }

    void cancelFlight() {
        jetpackFlying = false;
        jetpackLanding = false;
    }

    void clearTarget() {
        roamTargetX = -1f;
        roamDeadlineMs = 0L;
    }

    void nudgeRoam(float curX, float minX, float maxX, float density, double brainSpeed, float userSpeed, String mobilityMode, long nowMs) {
        if (jetpackFlying || jetpackLanding || maxX <= minX) return;
        float target = pickTarget(curX, minX, maxX);
        commitTarget(curX, target, density, brainSpeed, userSpeed, mobilityMode, nowMs);
    }

    void triggerFlight(float minX, float maxX, float minY, float maxY, String mobilityMode, boolean boosted, long nowMs) {
        if (boosted) jetpackFuel = Math.max(jetpackFuel, 0.78f);
        double dur = "hiperativo".equals(mobilityMode) ? (5.0 + rng.nextDouble() * 4.0)
                : "calmo".equals(mobilityMode) ? (3.0 + rng.nextDouble() * 2.5)
                : (4.0 + rng.nextDouble() * 3.5);
        jetpackFlying = true;
        jetpackLanding = false;
        jetpackUntilMs = nowMs + (long) (dur * 1000.0);
        jetpackTargetX = minX + rng.nextFloat() * Math.max(1f, maxX - minX);
        jetpackTargetY = minY + Math.max(1f, maxY - minY) * (0.12f + rng.nextFloat() * 0.45f);
        clearTarget();
    }

    StepOutput step(
            float dt,
            float x,
            float y,
            float vx,
            float vy,
            float minX,
            float maxX,
            float minY,
            float maxY,
            float density,
            double brainSpeed,
            double brainDrive,
            float userSpeed,
            String mobilityMode,
            String emotion,
            boolean caressing,
            boolean hasJetpack,
            float currentThrust,
            long nowMs
    ) {
        StepOutput out = new StepOutput();
        out.vx = vx;
        out.vy = vy;
        out.jetpackThrust = currentThrust;

        if (!hasJetpack && (jetpackFlying || jetpackLanding)) {
            cancelFlight();
            out.jetpackThrust = 0f;
        }

        if (jetpackFlying) {
            float burn = "hiperativo".equals(mobilityMode) ? 0.11f : 0.14f;
            jetpackFuel = Math.max(0f, jetpackFuel - burn * dt);
            if (jetpackFuel <= 0.08f || nowMs >= jetpackUntilMs) {
                jetpackFlying = false;
                jetpackLanding = true;
            } else {
                float dx = jetpackTargetX - x;
                float dy = (jetpackTargetY + (float) Math.sin(nowMs / 260.0) * 18f * density) - y;
                if (Math.hypot(dx, dy) < 38f * density) {
                    jetpackTargetX = minX + rng.nextFloat() * Math.max(1f, maxX - minX);
                    jetpackTargetY = minY + Math.max(1f, maxY - minY) * (0.12f + rng.nextFloat() * 0.48f);
                    dx = jetpackTargetX - x;
                    dy = jetpackTargetY - y;
                }
                float maxSpd = ("hiperativo".equals(mobilityMode) ? 310f : "calmo".equals(mobilityMode) ? 200f : 255f) * density * userSpeed;
                float dvx = Math.max(-maxSpd, Math.min(maxSpd, dx * 2.1f));
                float dvy = Math.max(-maxSpd * 0.85f, Math.min(maxSpd * 0.85f, dy * 2.3f));
                out.vx = vx + (dvx - vx) * Math.min(1f, dt * 4.5f);
                out.vy = vy + (dvy - vy) * Math.min(1f, dt * 4.5f);
                out.jetpackThrust = 0.88f;
                out.emitExhaust = true;
                return out;
            }
        }

        if (jetpackLanding) {
            out.vx = vx * Math.max(0f, 1f - dt * 2.6f);
            out.vy = Math.min(180f * density, vy + 360f * density * dt);
            out.jetpackThrust = 0.35f;
            out.emitExhaust = true;
            if (y >= maxY - 8f) {
                jetpackLanding = false;
                out.jetpackThrust = 0f;
                jetpackCooldownUntilMs = nowMs + (long) ((4.0 + rng.nextDouble() * 3.5) * 1000.0);
            }
            return out;
        }

        out.jetpackThrust = Math.max(0f, currentThrust - dt * 4f);
        boolean stillMood = caressing || "dormindo".equals(emotion) || "assustado".equals(emotion) || "dramatico".equals(emotion);
        if (stillMood) {
            clearTarget();
            out.vx = vx * Math.max(0f, 1f - dt * 8f);
            if (Math.abs(out.vx) < 2f) out.vx = 0f;
            out.vy = vy + dt * 420f * density;
            return out;
        }

        if (hasJetpack) {
            jetpackFuel = Math.min(1f, jetpackFuel + dt * 0.30f);
            float jpRate = "hiperativo".equals(mobilityMode) ? 0.14f : "calmo".equals(mobilityMode) ? 0.028f : 0.085f;
            boolean playfulMood = "feliz".equals(emotion) || "curioso".equals(emotion) || "contente".equals(emotion)
                    || "empolgado".equals(emotion) || "inspirado".equals(emotion) || "travesso".equals(emotion)
                    || "orgulhoso".equals(emotion) || "apaixonado".equals(emotion);
            float moodMul = playfulMood ? 1.45f : 0.95f;
            if (y >= maxY - 12f && jetpackFuel >= 0.40f && nowMs >= jetpackCooldownUntilMs
                    && !"triste".equals(emotion) && !"assustado".equals(emotion)
                    && rng.nextDouble() < dt * jpRate * moodMul * (1.0 + brainDrive * 0.8)) {
                triggerFlight(minX, maxX, minY, maxY, mobilityMode, false, nowMs);
                out.vy = -190f * density;
                out.jetpackThrust = 1f;
                out.emitExhaust = true;
                out.autoLaunchedJetpack = true;
                return out;
            }
        }

        boolean hyper = "hiperativo".equals(mobilityMode);
        boolean calm = "calmo".equals(mobilityMode);
        if (roamTargetX >= minX) {
            float dx = roamTargetX - x;
            if (Math.abs(dx) < 12f * density || (roamDeadlineMs > 0 && nowMs >= roamDeadlineMs)) {
                clearTarget();
                out.vx = 0f;
                double minPause = hyper ? 0.6 : calm ? 3.5 : 1.2;
                double maxPause = hyper ? 1.8 : calm ? 8.0 : 3.2;
                nextRoamAtMs = nowMs + (long) ((minPause + rng.nextDouble() * (maxPause - minPause)) * 1000.0);
            } else {
                float speedPx = walkSpeed(density, brainSpeed, userSpeed, mobilityMode);
                out.vx = (dx > 0f ? 1f : -1f) * speedPx;
            }
        } else if (nowMs >= nextRoamAtMs && maxX > minX + 10f) {
            float cand = pickTarget(x, minX, maxX);
            commitTarget(x, cand, density, brainSpeed, userSpeed, mobilityMode, nowMs);
            double hopP = hyper ? 0.32 : calm ? 0.06 : 0.16;
            if (y >= maxY - 10f && rng.nextDouble() < hopP) {
                out.vy = -(float) ((hyper ? 260 : 210) * density);
            }
        } else {
            out.vx = vx * Math.max(0f, 1f - dt * 6f);
            if (Math.abs(out.vx) < 2f) out.vx = 0f;
        }
        out.vy = out.vy + dt * 420f * density;
        return out;
    }

    private float walkSpeed(float density, double brainSpeed, float userSpeed, String mobilityMode) {
        boolean hyper = "hiperativo".equals(mobilityMode);
        boolean calm = "calmo".equals(mobilityMode);
        double base = Math.max(hyper ? 135.0 : calm ? 48.0 : 95.0, brainSpeed * (hyper ? 1.45 : calm ? 0.78 : 1.15));
        return (float) (base * density * Math.max(0.25f, userSpeed));
    }

    private float pickTarget(float curX, float minX, float maxX) {
        float span = Math.max(1f, maxX - minX);
        float cand = minX + rng.nextFloat() * span;
        if (Math.abs(cand - curX) < span * 0.28f) {
            cand = curX < minX + span * 0.5f
                    ? minX + span * (0.68f + rng.nextFloat() * 0.28f)
                    : minX + span * (0.04f + rng.nextFloat() * 0.28f);
        }
        return Math.max(minX, Math.min(maxX, cand));
    }

    private void commitTarget(float curX, float target, float density, double brainSpeed, float userSpeed, String mobilityMode, long nowMs) {
        roamTargetX = target;
        float speedPx = Math.max(20f, walkSpeed(density, brainSpeed, userSpeed, mobilityMode));
        float dist = Math.abs(target - curX);
        long estMs = (long) ((dist / speedPx) * 1600.0);
        roamDeadlineMs = nowMs + Math.max(4000L, Math.min(18000L, estMs));
    }
}
