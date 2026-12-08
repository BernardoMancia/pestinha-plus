package org.pestinha.android;

import android.content.*;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.os.*;
import android.view.*;
import android.widget.*;
import java.io.File;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

final class PetWorld {
    interface Events { void event(String value); }
    final Context context;
    final WindowManager wm;
    final Events events;
    final Handler ui = new Handler(Looper.getMainLooper());
    final ExecutorService imgPool = Executors.newSingleThreadExecutor();
    final float density;
    View ball, bubble, sparks, laser, musicBox, treat;
    WindowManager.LayoutParams ballPos, bubblePos, laserPos, musicPos, treatPos;
    float bx, by, bvx = 130, bvy, forceX = 0, forceY = 750;
    float lx, ly, ltx, lty, tx, ty, tvx, tvy;
    long laserRetargetAt = 0;
    long laserStartedAt = 0;
    long lastLaserCatchAt = 0;
    int laserCatches = 0;
    boolean tilted = false, held = false, visible = true, closed = false;
    long lastNear = 0;
    int width, height;
    int lastBallX = Integer.MIN_VALUE, lastBallY = Integer.MIN_VALUE;
    int lastLaserX = Integer.MIN_VALUE, lastLaserY = Integer.MIN_VALUE;
    int lastTreatX = Integer.MIN_VALUE, lastTreatY = Integer.MIN_VALUE;

    PetWorld(Context c, WindowManager w, Events e) {
        context = c;
        wm = w;
        events = e;
        density = c.getResources().getDisplayMetrics().density;
    }

    int dp(float n) { return Math.round(n * density); }

    WindowManager.LayoutParams params(int w, int h, boolean touchable) {
        WindowManager.LayoutParams p = new WindowManager.LayoutParams(
                dp(w), dp(h),
                WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
                WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE | (touchable ? 0 : WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE),
                PixelFormat.TRANSLUCENT);
        p.gravity = Gravity.TOP | Gravity.LEFT;
        return p;
    }

    void bounds(int w, int h) { width = w; height = h; }

    void toggleBall(int x, int y) {
        if (ball != null) {
            remove(ball);
            ball = null;
            events.event("toy_taken");
            return;
        }
        ballPos = params(46, 46, true);
        bx = x;
        by = y;
        ballPos.x = x;
        ballPos.y = y;
        lastBallX = x;
        lastBallY = y;
        ball = new View(context) {
            final Paint p = new Paint(3);
            protected void onDraw(Canvas c) {
                p.setColor(Color.rgb(192, 224, 55));
                c.drawCircle(getWidth() / 2f, getHeight() / 2f, getWidth() * .43f, p);
                p.setColor(Color.WHITE);
                p.setStyle(Paint.Style.STROKE);
                p.setStrokeWidth(dp(2));
                c.drawArc(getWidth() * .07f, -getHeight() * .1f, getWidth() * .6f, getHeight() * 1.1f, -75, 150, false, p);
                p.setStyle(Paint.Style.FILL);
            }
        };
        ball.setOnTouchListener(new View.OnTouchListener() {
            float rawX, rawY, startX, startY;
            public boolean onTouch(View v, MotionEvent e) {
                if (e.getActionMasked() == MotionEvent.ACTION_DOWN) {
                    held = true;
                    rawX = e.getRawX();
                    rawY = e.getRawY();
                    startX = bx;
                    startY = by;
                    events.event("toy_taken");
                }
                if (e.getActionMasked() == MotionEvent.ACTION_MOVE) {
                    bx = startX + e.getRawX() - rawX;
                    by = startY + e.getRawY() - rawY;
                    limitBall();
                }
                if (e.getActionMasked() == MotionEvent.ACTION_UP || e.getActionMasked() == MotionEvent.ACTION_CANCEL) {
                    held = false;
                    bvx = (float) ((Math.random() - .5) * dp(450));
                    bvy = -dp(260);
                }
                return true;
            }
        });
        if (!safeAdd(ball, ballPos)) {
            ball = null;
            return;
        }
        ball.setVisibility(visible ? View.VISIBLE : View.INVISIBLE);
    }

    void limitBall() {
        bx = Math.max(0, Math.min(Math.max(0, width - dp(46)), bx));
        by = Math.max(0, Math.min(Math.max(0, height - dp(80)), by));
        ballPos.x = Math.round(bx);
        ballPos.y = Math.round(by);
        if (ball != null && (ballPos.x != lastBallX || ballPos.y != lastBallY)) {
            lastBallX = ballPos.x;
            lastBallY = ballPos.y;
            safeUpdate(ball, ballPos);
        }
    }

    void gravity(boolean enabled, float x, float y) {
        tilted = enabled;
        forceX = enabled ? x : 0;
        forceY = enabled ? y : 750;
    }

    void setLaserVisible(boolean show, int x, int y) {
        if (!show) {
            if (laser != null) { remove(laser); laser = null; }
            laserStartedAt = 0;
            laserCatches = 0;
            lastLaserCatchAt = 0;
            return;
        }
        if (laser != null) return;
        laserStartedAt = SystemClock.uptimeMillis();
        laserCatches = 0;
        lastLaserCatchAt = 0;
        laserPos = params(32, 32, true);
        lx = ltx = Math.max(dp(20), Math.min(Math.max(dp(40), width - dp(50)), x));
        ly = lty = Math.max(dp(60), Math.min(Math.max(dp(80), height - dp(100)), y));
        laserPos.x = Math.round(lx);
        laserPos.y = Math.round(ly);
        laser = new View(context) {
            final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
            protected void onDraw(Canvas c) {
                p.setColor(Color.argb(110, 255, 25, 65));
                c.drawCircle(getWidth() / 2f, getHeight() / 2f, getWidth() * .45f, p);
                p.setColor(Color.rgb(255, 45, 75));
                c.drawCircle(getWidth() / 2f, getHeight() / 2f, getWidth() * .25f, p);
                p.setColor(Color.WHITE);
                c.drawCircle(getWidth() / 2f, getHeight() / 2f, getWidth() * .11f, p);
            }
        };
        laser.setOnClickListener(v -> {
            setLaserVisible(false, 0, 0);
            events.event("laser_state:0");
        });
        if (!safeAdd(laser, laserPos)) { laser = null; return; }
        laser.setVisibility(visible ? View.VISIBLE : View.INVISIBLE);
    }

    void setMusicBoxVisible(boolean show, int x, int y) {
        if (!show) {
            if (musicBox != null) { remove(musicBox); musicBox = null; }
            return;
        }
        if (musicBox != null) return;
        musicPos = params(54, 44, true);
        musicPos.x = Math.max(dp(12), Math.min(Math.max(dp(20), width - dp(66)), x));
        musicPos.y = Math.max(dp(60), Math.min(Math.max(dp(80), height - dp(95)), y));
        musicBox = new View(context) {
            final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
            protected void onDraw(Canvas c) {
                p.setColor(Color.rgb(94, 53, 177));
                c.drawRoundRect(dp(3), dp(8), getWidth() - dp(3), getHeight() - dp(3), dp(7), dp(7), p);
                p.setColor(Color.rgb(255, 213, 79));
                c.drawCircle(getWidth() * .34f, getHeight() * .58f, dp(6), p);
                c.drawCircle(getWidth() * .68f, getHeight() * .58f, dp(6), p);
            }
        };
        musicBox.setOnClickListener(v -> {
            SoundEngine.play(context, "dance");
            events.event("dance");
        });
        if (!safeAdd(musicBox, musicPos)) { musicBox = null; return; }
        musicBox.setVisibility(visible ? View.VISIBLE : View.INVISIBLE);
    }

    void spawnTreat(int x, int y) {
        if (treat != null) { remove(treat); treat = null; }
        treatPos = params(40, 28, true);
        tx = Math.max(dp(16), Math.min(Math.max(dp(30), width - dp(56)), x));
        ty = Math.max(dp(60), Math.min(Math.max(dp(80), height - dp(90)), y));
        tvx = (float) ((Math.random() - 0.5) * dp(220));
        tvy = -dp(200);
        treatPos.x = Math.round(tx);
        treatPos.y = Math.round(ty);
        treat = new View(context) {
            final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
            protected void onDraw(Canvas c) {
                p.setColor(Color.rgb(244, 184, 96));
                c.drawRoundRect(dp(8), dp(7), getWidth() - dp(8), getHeight() - dp(7), dp(5), dp(5), p);
                c.drawCircle(dp(8), dp(8), dp(5), p);
                c.drawCircle(dp(8), getHeight() - dp(8), dp(5), p);
                c.drawCircle(getWidth() - dp(8), dp(8), dp(5), p);
                c.drawCircle(getWidth() - dp(8), getHeight() - dp(8), dp(5), p);
            }
        };
        if (!safeAdd(treat, treatPos)) { treat = null; return; }
        treat.setVisibility(visible ? View.VISIBLE : View.INVISIBLE);
    }

    float[] chaseTarget() {
        if (treat != null) return new float[]{tx, ty, 1f};
        if (laser != null) return new float[]{lx, ly, 0f};
        return null;
    }

    void frame(float dt, int petX, int petY, int petW, int petH) {
        if (bubble instanceof ProtestView) positionSign(petX, petY, petH);
        if (laser != null && width > dp(60) && height > dp(100)) {
            long now = SystemClock.uptimeMillis();
            if (laserStartedAt <= 0) laserStartedAt = now;
            if (now - laserStartedAt >= 26000L || laserCatches >= 5) {
                setLaserVisible(false, 0, 0);
                events.event("laser_state:0");
            } else {
                double dPet = Math.hypot(lx - (petX + petW / 2f), ly - (petY + petH / 2f));
                if (now >= laserRetargetAt || dPet < dp(58)) {
                    ltx = dp(24) + (float) (Math.random() * Math.max(10, width - dp(80)));
                    lty = dp(90) + (float) (Math.random() * Math.max(10, height - dp(190)));
                    laserRetargetAt = now + 1500L;
                    if (dPet < dp(58) && now - lastLaserCatchAt >= 1800L) {
                        lastLaserCatchAt = now;
                        laserCatches++;
                        events.event("plus:laser_chase");
                    }
                }
                float dx = ltx - lx, dy = lty - ly;
                float dist = (float) Math.hypot(dx, dy);
                if (dist > dp(3)) {
                    float spd = Math.min(dp(260), Math.max(dp(95), dist * 2f));
                    lx += (dx / dist) * spd * dt;
                    ly += (dy / dist) * spd * dt;
                    laserPos.x = Math.round(lx);
                    laserPos.y = Math.round(ly);
                    if (laserPos.x != lastLaserX || laserPos.y != lastLaserY) {
                        lastLaserX = laserPos.x;
                        lastLaserY = laserPos.y;
                        safeUpdate(laser, laserPos);
                    }
                }
            }
        }
        if (treat != null) {
            tvy += dp(720) * dt;
            tx += tvx * dt;
            ty += tvy * dt;
            if (tx < dp(8) || tx > width - dp(48)) tvx = -tvx * 0.7f;
            if (ty > height - dp(75)) { ty = height - dp(75); tvy = -Math.abs(tvy) * 0.4f; tvx *= 0.9f; }
            treatPos.x = Math.round(Math.max(dp(8), Math.min(Math.max(dp(12), width - dp(48)), tx)));
            treatPos.y = Math.round(Math.max(dp(40), Math.min(Math.max(dp(50), height - dp(75)), ty)));
            if (treatPos.x != lastTreatX || treatPos.y != lastTreatY) {
                lastTreatX = treatPos.x;
                lastTreatY = treatPos.y;
                safeUpdate(treat, treatPos);
            }
            if (Math.hypot(tx - (petX + petW / 2f), ty - (petY + petH / 2f)) < dp(68)) {
                remove(treat);
                treat = null;
                SoundEngine.play(context, "care");
                events.event("treat_caught");
            }
        }
        if (ball == null) return;
        if (!held) {
            if (tilted) {
                bvx = TiltPhysics.velocity(bvx, forceX * density, dt, dp(650));
                bvy = TiltPhysics.velocity(bvy, forceY * density, dt, dp(650));
            } else {
                bvy += dp(750) * dt;
            }
            bx += bvx * dt;
            by += bvy * dt;
            if (by < 0) bvy = Math.abs(bvy) * .55f;
            if (bx < 0 || bx > width - dp(46)) bvx = -bvx * .8f;
            if (by > height - dp(80)) {
                bvy = -Math.abs(bvy) * .55f;
                bvx *= .96f;
            }
            limitBall();
            if (Math.hypot(bx - (petX + petW / 2f), by - (petY + petH / 2f)) < dp(95) && SystemClock.uptimeMillis() - lastNear > 1000) {
                lastNear = SystemClock.uptimeMillis();
                events.event("toy_near");
                bvx = bx > petX ? dp(140) : -dp(140);
                bvy = -dp(190);
            }
        }
    }

    void message(String text, boolean image, int x, int y, Runnable dismissed) {
        messageAction(text, image, x, y, dismissed, null, null);
    }

    void messageAction(String text, boolean image, int x, int y, Runnable dismissed, String label, Runnable open) {
        if (closed) return;
        clearMessage();
        bubblePos = params(image ? 220 : 240, image ? 190 : 100, true);
        bubblePos.x = Math.max(0, Math.min(Math.max(0, width - bubblePos.width), x));
        bubblePos.y = Math.max(0, Math.min(Math.max(0, height - bubblePos.height), y - dp(105)));
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(Color.rgb(255, 241, 176));
        bg.setCornerRadius(dp(12));
        if (image) {
            ImageView view = new ImageView(context);
            view.setScaleType(ImageView.ScaleType.FIT_CENTER);
            File f = new File(MemoryActivity.directory(context), "custom-meme.png");
            bubble = view;
            imgPool.execute(() -> {
                Bitmap bmp = decodeDownsampled(f, dp(220), dp(190));
                if (bmp != null) {
                    ui.post(() -> {
                        if (!closed && bubble == view) view.setImageBitmap(bmp);
                        else bmp.recycle();
                    });
                }
            });
        } else {
            TextView view = new TextView(context);
            view.setText(text + "\n\nToque para dispensar");
            view.setTextColor(Color.rgb(35, 32, 20));
            view.setTextSize(15);
            view.setGravity(Gravity.CENTER);
            view.setPadding(dp(12), dp(6), dp(12), dp(6));
            bubble = view;
        }
        if (open != null) {
            LinearLayout box = Design.column(context);
            box.addView(bubble);
            Button read = new Button(context);
            read.setText(label);
            read.setTag("message_action");
            box.addView(read);
            read.setOnClickListener(v -> { clearMessage(); open.run(); });
            Button close = new Button(context);
            close.setText("Fechar");
            close.setTag("message_close");
            box.addView(close);
            close.setOnClickListener(v -> clearMessage());
            bubble = box;
        }
        bubble.setBackground(bg);
        bubblePos.width = Math.min(bubblePos.width, Math.max(dp(100), width - dp(20)));
        if (!image) {
            bubble.measure(
                    View.MeasureSpec.makeMeasureSpec(bubblePos.width, View.MeasureSpec.EXACTLY),
                    View.MeasureSpec.makeMeasureSpec(Math.max(dp(80), height - dp(24)), View.MeasureSpec.AT_MOST));
            bubblePos.height = bubble.getMeasuredHeight();
        }
        bubblePos.x = Math.max(0, Math.min(Math.max(0, width - bubblePos.width), x));
        int above = y - bubblePos.height - dp(8);
        bubblePos.y = Math.max(0, Math.min(Math.max(0, height - bubblePos.height), above >= 0 ? above : y + dp(90)));
        bubble.setOnClickListener(v -> { dismissed.run(); clearMessage(); });
        if (!safeAdd(bubble, bubblePos)) {
            bubble = null;
            return;
        }
        bubble.setVisibility(visible ? View.VISIBLE : View.INVISIBLE);
        ui.postDelayed(this::clearMessage, 19000);
    }

    private static Bitmap decodeDownsampled(File f, int reqW, int reqH) {
        if (f == null || !f.isFile()) return null;
        try {
            BitmapFactory.Options opts = new BitmapFactory.Options();
            opts.inJustDecodeBounds = true;
            BitmapFactory.decodeFile(f.getAbsolutePath(), opts);
            if (opts.outWidth <= 0 || opts.outHeight <= 0) return null;
            int sample = 1;
            int maxDim = Math.max(128, Math.max(reqW, reqH) * 2);
            while (Math.max(opts.outWidth, opts.outHeight) / sample > maxDim) sample *= 2;
            opts.inSampleSize = sample;
            opts.inJustDecodeBounds = false;
            return BitmapFactory.decodeFile(f.getAbsolutePath(), opts);
        } catch (Throwable ignored) {
            return null;
        }
    }

    void sign(String text, String style, int x, int y, Runnable dismissed) {
        if (closed) return;
        clearMessage();
        bubble = new ProtestView(context, text, style);
        bubblePos = params(270, 166, true);
        bubblePos.width = Math.min(bubblePos.width, Math.max(dp(100), width - dp(8)));
        bubblePos.height = Math.min(bubblePos.height, Math.max(dp(80), height - dp(8)));
        bubble.setOnClickListener(v -> { dismissed.run(); clearMessage(); });
        bubblePos.x = Math.max(0, Math.min(Math.max(0, width - bubblePos.width), x));
        bubblePos.y = Math.max(0, Math.min(Math.max(0, height - bubblePos.height), y - bubblePos.height));
        if (!safeAdd(bubble, bubblePos)) {
            bubble = null;
            return;
        }
        bubble.setVisibility(visible ? View.VISIBLE : View.INVISIBLE);
        ui.postDelayed(this::clearMessage, 19000);
    }

    private void positionSign(int x, int y, int petH) {
        int nextX = Math.max(0, Math.min(Math.max(0, width - bubblePos.width), x));
        int above = y - bubblePos.height;
        int nextY = Math.max(0, Math.min(Math.max(0, height - bubblePos.height), above >= 0 ? above : y + petH));
        if (nextX != bubblePos.x || nextY != bubblePos.y) {
            bubblePos.x = nextX;
            bubblePos.y = nextY;
            safeUpdate(bubble, bubblePos);
        }
    }

    void clearMessage() {
        ui.removeCallbacksAndMessages(null);
        if (bubble != null) { remove(bubble); bubble = null; }
        if (sparks != null) { remove(sparks); sparks = null; }
    }

    void fireworks(int x, int y) {
        if (closed || sparks != null) return;
        WindowManager.LayoutParams p = params(180, 180, false);
        p.x = Math.max(0, x);
        p.y = Math.max(0, y - dp(100));
        long start = SystemClock.uptimeMillis();
        sparks = new View(context) {
            final Paint paint = new Paint(3);
            final float[] hsv = new float[]{0f, 0.65f, 1f};
            protected void onDraw(Canvas c) {
                float t = (SystemClock.uptimeMillis() - start) / 1500f;
                paint.setStrokeWidth(dp(3));
                for (int i = 0; i < 20; i++) {
                    double a = i * Math.PI / 10;
                    hsv[0] = i * 18f;
                    paint.setColor(Color.HSVToColor(hsv));
                    float r = dp(65) * t;
                    c.drawLine(getWidth() / 2f + (float) Math.cos(a) * r, getHeight() / 2f + (float) Math.sin(a) * r,
                            getWidth() / 2f + (float) Math.cos(a) * (r + dp(9)), getHeight() / 2f + (float) Math.sin(a) * (r + dp(9)), paint);
                }
                if (t < 1) postInvalidateDelayed(33);
            }
        };
        if (!safeAdd(sparks, p)) {
            sparks = null;
            return;
        }
        ui.postDelayed(() -> { if (sparks != null) { remove(sparks); sparks = null; } }, 1600);
    }

    void show(boolean show) {
        visible = show;
        for (View v : new View[]{ball, bubble, sparks, laser, musicBox, treat}) {
            if (v != null) v.setVisibility(show ? View.VISIBLE : View.INVISIBLE);
        }
    }

    private boolean safeAdd(View v, WindowManager.LayoutParams lp) {
        try {
            wm.addView(v, lp);
            return true;
        } catch (RuntimeException e) {
            android.util.Log.w("Pestinha", "Overlay add failed: " + e.getMessage());
            return false;
        }
    }

    private void safeUpdate(View v, WindowManager.LayoutParams lp) {
        if (v == null || !v.isAttachedToWindow()) return;
        try { wm.updateViewLayout(v, lp); } catch (RuntimeException ignored) {}
    }

    void remove(View v) {
        if (v != null && v.isAttachedToWindow()) {
            try { wm.removeView(v); } catch (RuntimeException ignored) {}
        }
    }

    void close() {
        closed = true;
        ui.removeCallbacksAndMessages(null);
        imgPool.shutdownNow();
        for (View v : new View[]{ball, bubble, sparks, laser, musicBox, treat}) {
            if (v != null) remove(v);
        }
        ball = bubble = sparks = laser = musicBox = treat = null;
    }
}
