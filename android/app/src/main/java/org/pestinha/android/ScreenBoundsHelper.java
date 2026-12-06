package org.pestinha.android;

import android.content.Context;
import android.graphics.Insets;
import android.graphics.Rect;
import android.os.Build;
import android.util.DisplayMetrics;
import android.view.WindowInsets;
import android.view.WindowManager;
import android.view.WindowMetrics;

final class ScreenBoundsHelper {
    private ScreenBoundsHelper() {}

    static Rect usableBounds(Context context, WindowManager wm) {
        if (Build.VERSION.SDK_INT >= 30) {
            WindowMetrics metrics = wm.getCurrentWindowMetrics();
            Rect bounds = new Rect(metrics.getBounds());
            Insets insets = metrics.getWindowInsets().getInsetsIgnoringVisibility(
                    WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout()
            );
            int left = Math.max(0, insets.left);
            int top = Math.max(0, insets.top);
            int right = Math.max(left + 100, bounds.width() - insets.right);
            int bottom = Math.max(top + 100, bounds.height() - insets.bottom);
            return new Rect(left, top, right, bottom);
        }
        DisplayMetrics dm = new DisplayMetrics();
        wm.getDefaultDisplay().getMetrics(dm);
        int topInset = dimenPx(context, "status_bar_height", 24);
        int bottomInset = dimenPx(context, "navigation_bar_height", 36);
        int right = Math.max(100, dm.widthPixels);
        int bottom = Math.max(topInset + 100, dm.heightPixels - bottomInset);
        return new Rect(0, topInset, right, bottom);
    }

    static Rect fullBounds(WindowManager wm) {
        if (Build.VERSION.SDK_INT >= 30) {
            return new Rect(wm.getCurrentWindowMetrics().getBounds());
        }
        DisplayMetrics dm = new DisplayMetrics();
        wm.getDefaultDisplay().getMetrics(dm);
        return new Rect(0, 0, dm.widthPixels, dm.heightPixels);
    }

    private static int dimenPx(Context context, String name, int fallbackDp) {
        try {
            int id = context.getResources().getIdentifier(name, "dimen", "android");
            if (id > 0) return context.getResources().getDimensionPixelSize(id);
        } catch (Exception ignored) {}
        return Math.round(fallbackDp * context.getResources().getDisplayMetrics().density);
    }
}
