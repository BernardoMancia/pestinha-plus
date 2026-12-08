package org.pestinha.android;

import android.content.Context;
import android.graphics.*;
import android.os.*;
import android.view.*;
import org.json.JSONObject;
import java.util.ArrayList;

final class SlingshotGameOverlay {
    interface Listener {
        void onGameEvent(String kind);
        void onClosed(int bestScore);
    }

    private final Context context;
    private final WindowManager wm;
    private final Listener listener;
    private final String petId;
    private final JSONObject appearance;
    private final Handler ui = new Handler(Looper.getMainLooper());
    private SlingshotGameModel model;
    private CanvasView view;
    private boolean closed = false;
    private long lastTick = 0;
    private int bestScore;

    SlingshotGameOverlay(Context c, WindowManager wm, String petId, JSONObject appearance, Listener listener) {
        this.context = c;
        this.wm = wm;
        this.petId = petId;
        this.appearance = appearance;
        this.listener = listener;
        this.bestScore = c.getSharedPreferences("arcade", 0).getInt("slingshot_" + petId, 0);
    }

    boolean show() {
        Rect bounds;
        if (Build.VERSION.SDK_INT >= 30) bounds = wm.getCurrentWindowMetrics().getBounds();
        else {
            android.util.DisplayMetrics dm = new android.util.DisplayMetrics();
            wm.getDefaultDisplay().getMetrics(dm);
            bounds = new Rect(0, 0, dm.widthPixels, dm.heightPixels);
        }
        float logicalH = Math.max(540f, bounds.height() * SlingshotGameModel.WIDTH / Math.max(1f, bounds.width()));
        model = new SlingshotGameModel(logicalH, (kind, x, y) -> {
            bestScore = Math.max(bestScore, model.score);
            context.getSharedPreferences("arcade", 0).edit().putInt("slingshot_" + petId, bestScore).apply();
            if ("launch".equals(kind)) SoundEngine.play(context, "launch");
            else if ("hit".equals(kind)) {
                SoundEngine.play(context, "brick");
                if (view != null) view.spawnSparks(x, y);
                listener.onGameEvent("slingshot_hit");
            }
            else if ("win".equals(kind)) { SoundEngine.play(context, "win"); listener.onGameEvent("slingshot_win"); }
            else if ("over".equals(kind)) SoundEngine.play(context, "protest");
        });

        view = new CanvasView(context);
        WindowManager.LayoutParams lp = new WindowManager.LayoutParams(
                WindowManager.LayoutParams.MATCH_PARENT, WindowManager.LayoutParams.MATCH_PARENT,
                WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
                WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE | WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN,
                PixelFormat.TRANSLUCENT);
        try {
            wm.addView(view, lp);
            lastTick = SystemClock.uptimeMillis();
            ui.post(loop);
            return true;
        } catch (RuntimeException e) {
            close();
            return false;
        }
    }

    private final Runnable loop = new Runnable() {
        @Override public void run() {
            if (closed || view == null) return;
            long now = SystemClock.uptimeMillis();
            float dt = Math.min(0.05f, Math.max(0.005f, (now - lastTick) / 1000f));
            lastTick = now;
            model.tick(dt);
            view.stepSparks(dt);
            view.invalidate();
            ui.postDelayed(this, 16);
        }
    };

    void screen(boolean on) {
        if (closed) return;
        ui.removeCallbacks(loop);
        if (view != null) view.setVisibility(on ? View.VISIBLE : View.INVISIBLE);
        if (on) {
            lastTick = SystemClock.uptimeMillis();
            ui.post(loop);
        }
    }

    void close() {
        if (closed) return;
        closed = true;
        ui.removeCallbacks(loop);
        if (view != null) {
            try { if (view.isAttachedToWindow()) wm.removeView(view); } catch (Throwable ignored) {}
            view = null;
        }
        if (listener != null) listener.onClosed(bestScore);
    }

    private final class CanvasView extends View {
        private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final PetView petSprite;
        private final ArrayList<float[]> sparks = new ArrayList<>();
        private boolean pulling = false;

        CanvasView(Context c) {
            super(c);
            petSprite = new PetView(c);
            petSprite.dayNightEnabled = false;
            petSprite.appearance(appearance);
            petSprite.measure(MeasureSpec.makeMeasureSpec(120, MeasureSpec.EXACTLY), MeasureSpec.makeMeasureSpec(100, MeasureSpec.EXACTLY));
            petSprite.layout(0, 0, 120, 100);
        }

        void spawnSparks(float x, float y) {
            for (int i = 0; i < 12; i++) {
                double a = (Math.PI * 2.0 * i) / 12.0;
                float spd = 70f + (float) (Math.random() * 110f);
                sparks.add(new float[]{x, y, (float) (Math.cos(a) * spd), (float) (Math.sin(a) * spd), 0f, 0.45f});
            }
            while (sparks.size() > 48) sparks.remove(0);
        }

        void stepSparks(float dt) {
            for (int i = sparks.size() - 1; i >= 0; i--) {
                float[] s = sparks.get(i);
                s[0] += s[2] * dt;
                s[1] += s[3] * dt;
                s[3] += 260f * dt;
                s[4] += dt;
                if (s[4] >= s[5]) sparks.remove(i);
            }
        }

        private float scale() { return getWidth() / SlingshotGameModel.WIDTH; }

        @Override public boolean onTouchEvent(MotionEvent e) {
            float sc = Math.max(0.1f, scale());
            float lx = e.getX() / sc, ly = e.getY() / sc;
            if (e.getActionMasked() == MotionEvent.ACTION_DOWN && lx > SlingshotGameModel.WIDTH - 52 && ly < 84) {
                close();
                return true;
            }
            if (e.getActionMasked() == MotionEvent.ACTION_DOWN) {
                if (model.state == SlingshotGameModel.State.WON) { model.nextLevel(); invalidate(); return true; }
                if (model.state == SlingshotGameModel.State.OVER) { model.restart(); invalidate(); return true; }
                if (Math.hypot(lx - model.petX, ly - model.petY) < 60f) {
                    pulling = true;
                    model.pull(lx, ly);
                    invalidate();
                    return true;
                }
            } else if (e.getActionMasked() == MotionEvent.ACTION_MOVE && pulling) {
                model.pull(lx, ly);
                invalidate();
                return true;
            } else if ((e.getActionMasked() == MotionEvent.ACTION_UP || e.getActionMasked() == MotionEvent.ACTION_CANCEL) && pulling) {
                pulling = false;
                model.release();
                invalidate();
                return true;
            }
            return true;
        }

        @Override protected void onDraw(Canvas canvas) {
            super.onDraw(canvas);
            float sc = scale();
            canvas.save();
            canvas.scale(sc, sc);

            paint.setStyle(Paint.Style.FILL);
            paint.setColor(Color.argb(215, 16, 21, 18));
            canvas.drawRoundRect(10, 34, SlingshotGameModel.WIDTH - 54, 72, 12, 12, paint);
            paint.setColor(Color.rgb(238, 246, 239));
            paint.setTextSize(12.5f);
            paint.setTypeface(Typeface.create("sans-serif-medium", Typeface.BOLD));
            canvas.drawText("ESTILINGUE • F" + model.level + " • " + model.score + " pts • Rec " + bestScore + " • T:" + model.shotsLeft, 20, 58, paint);

            paint.setColor(Color.argb(225, 195, 58, 52));
            canvas.drawRoundRect(SlingshotGameModel.WIDTH - 46, 34, SlingshotGameModel.WIDTH - 10, 72, 12, 12, paint);
            paint.setColor(Color.WHITE);
            paint.setTextSize(18f);
            canvas.drawText("✕", SlingshotGameModel.WIDTH - 34, 60, paint);

            float floorY = model.height - 44f;
            paint.setColor(Color.argb(150, 99, 229, 111));
            paint.setStrokeWidth(2.5f);
            canvas.drawLine(12, floorY, SlingshotGameModel.WIDTH - 12, floorY, paint);

            paint.setColor(Color.rgb(161, 136, 127));
            paint.setStrokeWidth(6f);
            paint.setStrokeCap(Paint.Cap.ROUND);
            canvas.drawLine(SlingshotGameModel.ANCHOR_X, floorY, SlingshotGameModel.ANCHOR_X, model.anchorY + 22, paint);
            canvas.drawLine(SlingshotGameModel.ANCHOR_X, model.anchorY + 22, SlingshotGameModel.ANCHOR_X - 15, model.anchorY - 10, paint);
            canvas.drawLine(SlingshotGameModel.ANCHOR_X, model.anchorY + 22, SlingshotGameModel.ANCHOR_X + 15, model.anchorY - 10, paint);

            if (model.state == SlingshotGameModel.State.READY || model.state == SlingshotGameModel.State.AIMING) {
                paint.setColor(Color.rgb(255, 202, 40));
                paint.setStrokeWidth(3f);
                canvas.drawLine(SlingshotGameModel.ANCHOR_X - 15, model.anchorY - 8, model.petX, model.petY, paint);
                canvas.drawLine(SlingshotGameModel.ANCHOR_X + 15, model.anchorY - 8, model.petX, model.petY, paint);
                paint.setStyle(Paint.Style.FILL);
                for (float[] pt : model.previewTrajectory(12)) {
                    canvas.drawCircle(pt[0], pt[1], 3f, paint);
                }
            }

            paint.setStyle(Paint.Style.FILL);
            for (SlingshotGameModel.Block b : model.blocks) {
                if (!b.alive) continue;
                paint.setColor("moving".equals(b.kind) ? Color.rgb(171, 71, 188) : "wood".equals(b.kind) ? Color.rgb(141, 110, 99) : Color.rgb(239, 83, 80));
                canvas.drawRoundRect(b.x, b.y, b.x + b.w, b.y + b.h, 6, 6, paint);
                paint.setColor(Color.WHITE);
                paint.setTextSize(11f);
                canvas.drawText("moving".equals(b.kind) ? "★" : (b.hp > 1 ? "2" : "◎"), b.x + b.w / 2f - 4, b.y + b.h / 2f + 4, paint);
            }

            for (float[] sp : sparks) {
                int alpha = Math.max(0, Math.min(255, Math.round(255f * (1f - sp[4] / sp[5]))));
                paint.setColor(Color.argb(alpha, 255, 213, 79));
                canvas.drawCircle(sp[0], sp[1], 3.5f, paint);
            }

            canvas.save();
            canvas.translate(model.petX, model.petY);
            if (model.state == SlingshotGameModel.State.FLYING) {
                float deg = (float) Math.toDegrees(Math.atan2(model.vy, Math.max(40f, Math.abs(model.vx)))) * 0.35f;
                canvas.rotate(deg);
            }
            canvas.scale(0.42f, 0.42f);
            canvas.translate(-60f, -50f);
            petSprite.draw(canvas);
            canvas.restore();

            if (model.state == SlingshotGameModel.State.WON || model.state == SlingshotGameModel.State.OVER) {
                paint.setColor(Color.argb(225, 16, 21, 18));
                canvas.drawRoundRect(26, model.height / 2f - 32, SlingshotGameModel.WIDTH - 26, model.height / 2f + 32, 16, 16, paint);
                paint.setColor(Color.rgb(99, 229, 111));
                paint.setTextSize(15f);
                String msg = model.state == SlingshotGameModel.State.WON
                        ? "FASE " + model.level + " VENCIDA! Toque p/ avançar"
                        : "FIM DE JOGO • " + model.score + " pts • Toque p/ repetir";
                canvas.drawText(msg, 42, model.height / 2f + 6, paint);
            }
            canvas.restore();
        }
    }
}
