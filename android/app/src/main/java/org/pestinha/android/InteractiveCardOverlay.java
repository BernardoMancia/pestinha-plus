package org.pestinha.android;

import android.content.Context;
import android.graphics.Color;
import android.graphics.PixelFormat;
import android.graphics.Rect;
import android.graphics.drawable.GradientDrawable;
import android.os.Handler;
import android.os.Looper;
import android.view.Gravity;
import android.view.View;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;
import org.json.JSONArray;
import org.json.JSONObject;

final class InteractiveCardOverlay {
    interface Listener {
        void onOption(JSONObject card, String optionId);
        void onDismiss(JSONObject card);
    }

    private final Context ctx;
    private final WindowManager wm;
    private final Handler ui = new Handler(Looper.getMainLooper());
    private View root;
    private JSONObject currentCard;
    private Listener currentListener;
    private final Runnable autoHide = () -> dismiss(true);

    InteractiveCardOverlay(Context context, WindowManager windowManager) {
        this.ctx = context;
        this.wm = windowManager;
    }

    boolean isShowing() {
        return root != null && root.isAttachedToWindow();
    }

    void show(JSONObject card, int petX, int petY, Listener listener) {
        if (card == null) return;
        dismiss(false);
        JSONArray opts = card.optJSONArray("options");
        if (opts == null || opts.length() == 0) return;

        currentCard = card;
        currentListener = listener;
        int d = Design.dp(ctx, 1);
        boolean light = Design.isLight(ctx);

        LinearLayout box = new LinearLayout(ctx);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(14 * d, 12 * d, 14 * d, 12 * d);
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(light ? Color.argb(246, 246, 252, 247) : Color.argb(244, 15, 24, 18));
        bg.setCornerRadius(16 * d);
        bg.setStroke(2 * d, Design.accent(ctx));
        box.setBackground(bg);

        LinearLayout hdr = new LinearLayout(ctx);
        hdr.setOrientation(LinearLayout.HORIZONTAL);
        hdr.setGravity(Gravity.CENTER_VERTICAL);
        TextView title = new TextView(ctx);
        title.setText(card.optString("title", "Enquete do Pet"));
        title.setTextColor(Design.accent(ctx));
        title.setTextSize(12f);
        title.setTypeface(null, android.graphics.Typeface.BOLD);
        hdr.addView(title, new LinearLayout.LayoutParams(0, -2, 1f));

        TextView close = new TextView(ctx);
        close.setText("×");
        close.setTextColor(Design.muted(ctx));
        close.setTextSize(18f);
        close.setPadding(10 * d, 0, 4 * d, 0);
        close.setOnClickListener(v -> dismiss(true));
        hdr.addView(close);
        box.addView(hdr);

        TextView q = new TextView(ctx);
        q.setText(card.optString("question", ""));
        q.setTextColor(Design.textColor(ctx));
        q.setTextSize(14f);
        q.setPadding(0, 6 * d, 0, 10 * d);
        box.addView(q);

        LinearLayout row = null;
        int n = Math.min(4, opts.length());
        for (int i = 0; i < n; i++) {
            JSONObject o = opts.optJSONObject(i);
            if (o == null) continue;
            if (i % 2 == 0) {
                row = new LinearLayout(ctx);
                row.setOrientation(LinearLayout.HORIZONTAL);
                LinearLayout.LayoutParams rp = new LinearLayout.LayoutParams(-1, -2);
                rp.bottomMargin = 6 * d;
                box.addView(row, rp);
            }
            String oid = o.optString("id", "opt_" + i);
            String label = o.optString("label", oid);
            Button b = new Button(ctx);
            b.setAllCaps(false);
            b.setText(label);
            b.setTextSize(12f);
            b.setTextColor(Design.textColor(ctx));
            GradientDrawable bbg = new GradientDrawable();
            bbg.setColor(light ? Color.parseColor("#E3F4E8") : Color.parseColor("#1D3124"));
            bbg.setCornerRadius(10 * d);
            bbg.setStroke(d, Design.border(ctx));
            b.setBackground(bbg);
            b.setPadding(8 * d, 6 * d, 8 * d, 6 * d);
            b.setMinHeight(36 * d);
            b.setOnClickListener(v -> {
                JSONObject pickedCard = currentCard;
                Listener cb = currentListener;
                dismiss(false);
                if (cb != null && pickedCard != null) cb.onOption(pickedCard, oid);
            });
            LinearLayout.LayoutParams bp = new LinearLayout.LayoutParams(0, -2, 1f);
            if (i % 2 == 0 && i + 1 < n) bp.rightMargin = 6 * d;
            if (row != null) row.addView(b, bp);
        }

        Rect sc = ScreenBoundsHelper.usableBounds(ctx, wm);
        int width = Math.min(sc.width() - 28 * d, 296 * d);
        WindowManager.LayoutParams lp = new WindowManager.LayoutParams(
                width,
                WindowManager.LayoutParams.WRAP_CONTENT,
                WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
                WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE | WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN,
                PixelFormat.TRANSLUCENT
        );
        lp.gravity = Gravity.TOP | Gravity.START;
        lp.x = Math.max(sc.left + 12 * d, Math.min(sc.right - width - 12 * d, petX - width / 2));
        lp.y = Math.max(sc.top + 16 * d, Math.min(sc.bottom - 220 * d, petY - 190 * d));
        try {
            wm.addView(box, lp);
            root = box;
            long durMs = Math.max(8000L, Math.round(card.optDouble("duration", 18.0) * 1000.0));
            ui.removeCallbacks(autoHide);
            ui.postDelayed(autoHide, durMs);
        } catch (Exception ignored) {
            root = null;
        }
    }

    void dismiss(boolean notify) {
        ui.removeCallbacks(autoHide);
        JSONObject old = currentCard;
        Listener cb = currentListener;
        currentCard = null;
        currentListener = null;
        if (root != null) {
            try {
                if (root.isAttachedToWindow()) wm.removeView(root);
            } catch (Exception ignored) {}
            root = null;
        }
        if (notify && cb != null && old != null) cb.onDismiss(old);
    }
}
