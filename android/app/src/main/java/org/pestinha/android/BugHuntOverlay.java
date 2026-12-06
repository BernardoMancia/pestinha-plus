package org.pestinha.android;

import android.content.Context;
import android.graphics.*;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.view.*;
import java.util.ArrayList;
import java.util.Random;

final class BugHuntOverlay extends View {
    interface Listener {
        void onBugCaught(int points);
        void onClosed(int score, int caught);
    }

    private static final class Bug {
        float x, y, vx, vy, r, wobble;
        int kind, points;
    }

    private final WindowManager wm;
    private final Listener listener;
    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final ArrayList<Bug> bugs = new ArrayList<>();
    private final Random rng = new Random();
    private final Handler ui = new Handler(Looper.getMainLooper());
    private int score = 0, caught = 0, combo = 0;
    private float petX = 240, petY = 480;
    private long startMs, lastMs, nextSpawnMs;
    private boolean closed = false;
    private final long durationMs = 30000L;

    private final Runnable loop = new Runnable() {
        @Override public void run() {
            if (closed) return;
            long now = SystemClock.uptimeMillis();
            float dt = Math.min(0.05f, Math.max(0.008f, (now - lastMs) / 1000f));
            lastMs = now;
            step(dt, now);
            invalidate();
            if (now - startMs >= durationMs) {
                SoundEngine.play(getContext(), "win");
                ui.postDelayed(() -> close(), 1200);
                return;
            }
            ui.postDelayed(this, 24);
        }
    };

    BugHuntOverlay(Context context, WindowManager wm, Listener listener) {
        super(context);
        this.wm = wm;
        this.listener = listener;
        startMs = lastMs = SystemClock.uptimeMillis();
        nextSpawnMs = startMs + 300;
    }

    void show() {
        Rect b;
        if (Build.VERSION.SDK_INT >= 30) b = wm.getCurrentWindowMetrics().getBounds();
        else {
            android.util.DisplayMetrics dm = new android.util.DisplayMetrics();
            wm.getDefaultDisplay().getMetrics(dm);
            b = new Rect(0, 0, dm.widthPixels, dm.heightPixels);
        }
        petX = b.width() * 0.5f;
        petY = b.height() * 0.55f;
        WindowManager.LayoutParams lp = new WindowManager.LayoutParams(
                b.width(), b.height(),
                WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
                WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE,
                PixelFormat.TRANSLUCENT
        );
        lp.gravity = Gravity.TOP | Gravity.LEFT;
        wm.addView(this, lp);
        spawnBug(b.width(), b.height());
        spawnBug(b.width(), b.height());
        ui.post(loop);
    }

    void screen(boolean on) {
        if (closed) return;
        ui.removeCallbacks(loop);
        setVisibility(on ? View.VISIBLE : View.INVISIBLE);
        if (on) {
            lastMs = SystemClock.uptimeMillis();
            ui.post(loop);
        }
    }

    void close() {
        if (closed) return;
        closed = true;
        ui.removeCallbacks(loop);
        try { if (isAttachedToWindow()) wm.removeView(this); } catch (Exception ignored) {}
        if (listener != null) listener.onClosed(score, caught);
    }

    private void spawnBug(int w, int h) {
        if (w < 100 || h < 100) return;
        float d = getResources().getDisplayMetrics().density;
        Bug b = new Bug();
        float roll = rng.nextFloat();
        if (roll < 0.18f) { b.kind = 2; b.points = 30; b.r = 22 * d; }
        else if (roll < 0.45f) { b.kind = 1; b.points = 20; b.r = 20 * d; }
        else { b.kind = 0; b.points = 10; b.r = 24 * d; }
        float pad = 40 * d;
        b.x = pad + rng.nextFloat() * Math.max(10f, w - pad * 2);
        b.y = 110 * d + rng.nextFloat() * Math.max(10f, h - 180 * d);
        double ang = rng.nextDouble() * Math.PI * 2;
        float spd = (b.kind == 1 ? 230 : b.kind == 2 ? 190 : 140) * d;
        b.vx = (float) (Math.cos(ang) * spd);
        b.vy = (float) (Math.sin(ang) * spd);
        b.wobble = rng.nextFloat() * 6f;
        bugs.add(b);
    }

    private void step(float dt, long now) {
        int w = Math.max(300, getWidth());
        int h = Math.max(400, getHeight());
        float d = getResources().getDisplayMetrics().density;
        if (now >= nextSpawnMs && bugs.size() < 7) {
            spawnBug(w, h);
            nextSpawnMs = now + 900 + rng.nextInt(700);
        }
        float pad = 28 * d;
        for (Bug b : bugs) {
            b.wobble += dt * 7f;
            b.x += (b.vx + (float) Math.sin(b.wobble) * 30 * d) * dt;
            b.y += (b.vy + (float) Math.cos(b.wobble) * 30 * d) * dt;
            if (b.x < pad) { b.x = pad; b.vx = Math.abs(b.vx); }
            if (b.x > w - pad) { b.x = w - pad; b.vx = -Math.abs(b.vx); }
            if (b.y < 100 * d) { b.y = 100 * d; b.vy = Math.abs(b.vy); }
            if (b.y > h - 60 * d) { b.y = h - 60 * d; b.vy = -Math.abs(b.vy); }
        }
        if (!bugs.isEmpty()) {
            Bug target = bugs.get(0);
            float dx = target.x - petX, dy = target.y - petY;
            float dist = (float) Math.hypot(dx, dy);
            if (dist > 4f) {
                float step = Math.min(dist, 210 * d * dt);
                petX += (dx / dist) * step;
                petY += (dy / dist) * step;
            }
        }
    }

    @Override public boolean onTouchEvent(MotionEvent e) {
        if (e.getAction() != MotionEvent.ACTION_DOWN) return true;
        float d = getResources().getDisplayMetrics().density;
        float tx = e.getX(), ty = e.getY();
        if (ty < 88 * d && tx > getWidth() - 96 * d) {
            close();
            return true;
        }
        boolean hitAny = false;
        for (int i = bugs.size() - 1; i >= 0; i--) {
            Bug b = bugs.get(i);
            if (Math.hypot(b.x - tx, b.y - ty) <= b.r + 22 * d) {
                bugs.remove(i);
                caught++;
                combo++;
                int pts = b.points + Math.min(25, (combo - 1) * 5);
                score += pts;
                hitAny = true;
                SoundEngine.play(getContext(), "bug_hit");
                if (listener != null) listener.onBugCaught(pts);
                if (bugs.size() < 3) spawnBug(getWidth(), getHeight());
                break;
            }
        }
        if (!hitAny) combo = 0;
        invalidate();
        return true;
    }

    @Override protected void onDraw(Canvas c) {
        super.onDraw(c);
        float d = getResources().getDisplayMetrics().density;
        long leftSec = Math.max(0, (durationMs - (SystemClock.uptimeMillis() - startMs)) / 1000L);

        paint.setColor(Color.argb(215, 14, 22, 18));
        c.drawRoundRect(16 * d, 32 * d, getWidth() - 16 * d, 84 * d, 14 * d, 14 * d, paint);
        paint.setColor(Color.parseColor("#eef8f1"));
        paint.setTextSize(14 * d);
        paint.setTypeface(Typeface.DEFAULT_BOLD);
        c.drawText("CAÇA-BUGS • " + score + " pts • Bugs: " + caught + " • " + leftSec + "s", 28 * d, 64 * d, paint);
        paint.setColor(Color.parseColor("#ff8a80"));
        c.drawText("SAIR", getWidth() - 68 * d, 64 * d, paint);

        paint.setColor(Color.argb(220, 99, 229, 111));
        c.drawCircle(petX, petY, 20 * d, paint);
        paint.setColor(Color.parseColor("#101512"));
        c.drawCircle(petX - 6 * d, petY - 3 * d, 3.2f * d, paint);
        c.drawCircle(petX + 6 * d, petY - 3 * d, 3.2f * d, paint);

        long now = SystemClock.uptimeMillis();
        for (Bug b : bugs) {
            float wing = (float) Math.sin(now / 35.0 + b.wobble) * 5 * d;
            paint.setColor(Color.argb(175, 255, 255, 255));
            c.drawOval(b.x - b.r, b.y - 8 * d + wing, b.x - 2 * d, b.y + 4 * d + wing, paint);
            c.drawOval(b.x + 2 * d, b.y - 8 * d - wing, b.x + b.r, b.y + 4 * d - wing, paint);
            paint.setColor(b.kind == 2 ? Color.parseColor("#ffd54f") : b.kind == 1 ? Color.parseColor("#ff5252") : Color.parseColor("#69f0ae"));
            c.drawCircle(b.x, b.y, b.r * 0.58f, paint);
            paint.setColor(Color.parseColor("#101512"));
            c.drawCircle(b.x - 4 * d, b.y - 2 * d, 2.2f * d, paint);
            c.drawCircle(b.x + 4 * d, b.y - 2 * d, 2.2f * d, paint);
        }
    }
}
