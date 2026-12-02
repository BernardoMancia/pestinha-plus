package org.pestinha.android;

import java.util.ArrayList;
import java.util.List;

public final class SlingshotGameModel {
    public enum State { READY, AIMING, FLYING, WON, OVER }
    public interface Events { void event(String kind, float x, float y); }

    public static final class Block {
        public float x, y, w, h, vy;
        public int hp;
        public final String kind;
        public boolean alive = true;
        Block(float x, float y, float w, float h, int hp, String kind, float vy) {
            this.x = x; this.y = y; this.w = w; this.h = h; this.hp = hp; this.kind = kind; this.vy = vy;
        }
    }

    public static final float WIDTH = 360f, ANCHOR_X = 74f, MAX_PULL = 72f, LAUNCH_SCALE = 8.4f, GRAVITY = 660f, PET_R = 17f;
    public float height, anchorY, petX, petY, vx, vy, flightTime;
    public int level = 1, score = 0, shotsLeft = 5;
    public State state = State.READY;
    public final List<Block> blocks = new ArrayList<>();
    private final Events events;

    public SlingshotGameModel(float h, Events callback) {
        this.events = callback;
        this.height = Math.max(540f, h);
        this.anchorY = height - 140f;
        loadLevel(1);
    }

    private void emit(String kind, float x, float y) {
        if (events != null) events.event(kind, x, y);
    }

    public void loadLevel(int lvl) {
        level = Math.max(1, lvl);
        shotsLeft = 5 + (level >= 4 ? 1 : 0);
        blocks.clear();
        int rows = Math.min(4, 2 + (level - 1) / 2);
        int cols = Math.min(3, 1 + (level + 1) / 2);
        float baseX = 215f;
        for (int c = 0; c < cols; c++) {
            for (int r = 0; r < rows; r++) {
                float bx = baseX + c * 42f;
                float by = height - 76f - r * 38f;
                boolean moving = level >= 3 && c == cols - 1 && r == rows - 1;
                String kind = moving ? "moving" : (r == 0 && level >= 2 ? "wood" : "target");
                int hp = "wood".equals(kind) ? 2 : 1;
                blocks.add(new Block(bx, by, 34f, 30f, hp, kind, moving ? 55f : 0f));
            }
        }
        state = State.READY;
        resetPet();
    }

    private void resetPet() {
        petX = ANCHOR_X;
        petY = anchorY;
        vx = vy = flightTime = 0f;
        if (state != State.WON && state != State.OVER) state = State.READY;
    }

    public int remainingTargets() {
        int n = 0;
        for (Block b : blocks) if (b.alive) n++;
        return n;
    }

    public void pull(float x, float y) {
        if (state != State.READY && state != State.AIMING) return;
        float dx = x - ANCHOR_X, dy = y - anchorY;
        float d = (float) Math.hypot(dx, dy);
        if (d > MAX_PULL && d > 0) {
            dx = dx / d * MAX_PULL;
            dy = dy / d * MAX_PULL;
        }
        petX = ANCHOR_X + dx;
        petY = anchorY + dy;
        state = State.AIMING;
    }

    public float[][] previewTrajectory(int steps) {
        if (state != State.AIMING) return new float[0][0];
        float lvX = (ANCHOR_X - petX) * LAUNCH_SCALE;
        float lvY = (anchorY - petY) * LAUNCH_SCALE;
        ArrayList<float[]> pts = new ArrayList<>();
        for (int i = 1; i <= steps; i++) {
            float t = i * 0.055f;
            float px = petX + lvX * t;
            float py = petY + lvY * t + 0.5f * GRAVITY * t * t;
            if (px > WIDTH || py > height - 30f) break;
            pts.add(new float[]{px, py});
        }
        return pts.toArray(new float[0][]);
    }

    public boolean release() {
        if (state != State.AIMING) return false;
        float dx = ANCHOR_X - petX, dy = anchorY - petY;
        if (Math.hypot(dx, dy) < 12f) {
            resetPet();
            return false;
        }
        vx = dx * LAUNCH_SCALE;
        vy = dy * LAUNCH_SCALE;
        shotsLeft = Math.max(0, shotsLeft - 1);
        flightTime = 0f;
        state = State.FLYING;
        emit("launch", petX, petY);
        return true;
    }

    public void nextLevel() { if (state == State.WON) loadLevel(level + 1); }
    public void restart() { score = 0; loadLevel(1); }

    public void tick(float seconds) {
        if (!Float.isFinite(seconds) || seconds <= 0) return;
        float left = Math.min(0.05f, seconds);
        while (left > 0) {
            float dt = Math.min(1f / 180f, left);
            step(dt);
            left -= dt;
        }
    }

    private void step(float dt) {
        for (Block b : blocks) {
            if (b.alive && b.vy != 0f) {
                b.y += b.vy * dt;
                if (b.y < 140f) { b.y = 140f; b.vy = Math.abs(b.vy); }
                else if (b.y + b.h > height - 46f) { b.y = height - 46f - b.h; b.vy = -Math.abs(b.vy); }
            }
        }
        if (state != State.FLYING) return;
        flightTime += dt;
        vy += GRAVITY * dt;
        petX += vx * dt;
        petY += vy * dt;

        float floorY = height - 44f;
        if (petY + PET_R >= floorY) {
            petY = floorY - PET_R;
            vy = -Math.abs(vy) * 0.45f;
            vx *= 0.72f;
        }

        for (Block b : blocks) {
            if (!b.alive) continue;
            float nx = Math.max(b.x, Math.min(b.x + b.w, petX));
            float ny = Math.max(b.y, Math.min(b.y + b.h, petY));
            if ((petX - nx) * (petX - nx) + (petY - ny) * (petY - ny) <= PET_R * PET_R) {
                b.hp--;
                vx *= 0.7f;
                vy = -Math.abs(vy) * 0.45f;
                if (b.hp <= 0) {
                    b.alive = false;
                    score += "moving".equals(b.kind) ? 50 : ("wood".equals(b.kind) ? 30 : 20);
                    emit("hit", b.x + b.w / 2f, b.y + b.h / 2f);
                } else {
                    score += 10;
                    emit("chip", b.x + b.w / 2f, b.y + b.h / 2f);
                }
                if (remainingTargets() == 0) {
                    score += shotsLeft * 25;
                    state = State.WON;
                    emit("win", WIDTH / 2f, height / 2f);
                    return;
                }
                break;
            }
        }

        boolean stopped = petX > WIDTH + 30 || petX < -30 || flightTime > 4.5f
                || (petY >= floorY - PET_R - 2f && Math.abs(vx) < 25f && Math.abs(vy) < 25f);
        if (stopped) {
            if (remainingTargets() == 0) {
                state = State.WON;
                emit("win", WIDTH / 2f, height / 2f);
            } else if (shotsLeft <= 0) {
                state = State.OVER;
                emit("over", petX, petY);
            } else {
                resetPet();
            }
        }
    }
}
