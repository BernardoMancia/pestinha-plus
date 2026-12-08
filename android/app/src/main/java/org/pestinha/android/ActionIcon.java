package org.pestinha.android;

import android.content.Context;
import android.graphics.*;
import android.graphics.drawable.BitmapDrawable;
import android.graphics.drawable.Drawable;
import android.view.View;
import java.util.HashMap;

final class ActionIcon extends View {
    private static final HashMap<String, Bitmap> CACHE = new HashMap<>();
    final String kind;
    final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
    final Path reusablePath = new Path();
    int color = Design.ACCENT;

    ActionIcon(Context c, String action) {
        super(c);
        kind = action;
        color = Design.accent(c);
        setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);
    }

    static Drawable drawable(Context c, String kind, int dpSize, int color) {
        int px = Math.max(16, Design.dp(c, dpSize));
        String key = kind + "|" + px + "|" + color;
        Bitmap bmp;
        synchronized (CACHE) {
            bmp = CACHE.get(key);
            if (bmp == null || bmp.isRecycled()) {
                bmp = Bitmap.createBitmap(px, px, Bitmap.Config.ARGB_8888);
                Canvas cv = new Canvas(bmp);
                Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
                Path path = new Path();
                drawGlyph(cv, kind, px, px, color, paint, path);
                if (CACHE.size() > 160) CACHE.clear();
                CACHE.put(key, bmp);
            }
        }
        BitmapDrawable d = new BitmapDrawable(c.getResources(), bmp);
        d.setBounds(0, 0, px, px);
        return d;
    }

    @Override protected void onDraw(Canvas c) {
        super.onDraw(c);
        reusablePath.reset();
        drawGlyph(c, kind, getWidth(), getHeight(), color, p, reusablePath);
    }

    static void drawGlyph(Canvas c, String kind, int width, int height, int color, Paint p, Path path) {
        c.save();
        float s = Math.min(width, height) / 24f;
        c.translate((width - 24f * s) / 2f, (height - 24f * s) / 2f);
        c.scale(s, s);
        p.setColor(color);
        p.setStrokeWidth(1.8f);
        p.setStyle(Paint.Style.STROKE);
        p.setStrokeCap(Paint.Cap.ROUND);
        p.setStrokeJoin(Paint.Join.ROUND);
        path.reset();
        switch (kind != null ? kind : "") {
            case "caress":
                path.moveTo(12, 20);
                path.cubicTo(1, 13, 2, 5, 7, 5);
                path.cubicTo(10, 5, 12, 8, 12, 8);
                path.cubicTo(12, 8, 14, 5, 17, 5);
                path.cubicTo(22, 5, 23, 13, 12, 20);
                c.drawPath(path, p);
                break;
            case "arcade":
                for (int row = 0; row < 2; row++)
                    for (int col = 0; col < 3; col++)
                        c.drawRoundRect(3 + col * 6, 3 + row * 5, 7 + col * 6, 6 + row * 5, 1, 1, p);
                c.drawCircle(14, 14, 1.5f, p);
                c.drawRoundRect(7, 20, 18, 22, 1, 1, p);
                break;
            case "ball":
                c.drawCircle(12, 12, 8, p);
                c.drawArc(0, 4, 13, 20, -75, 150, false, p);
                c.drawArc(11, 4, 24, 20, 105, 150, false, p);
                break;
            case "sleep":
                path.moveTo(17, 3);
                path.cubicTo(6, -1, -2, 13, 8, 20);
                path.cubicTo(14, 24, 22, 18, 21, 11);
                path.cubicTo(15, 16, 9, 8, 17, 3);
                c.drawPath(path, p);
                break;
            case "work":
                c.drawRoundRect(5, 4, 19, 16, 2, 2, p);
                c.drawLine(2, 19, 22, 19, p);
                c.drawLine(5, 16, 2, 19, p);
                c.drawLine(19, 16, 22, 19, p);
                break;
            case "memory":
                c.drawRoundRect(6, 6, 18, 18, 3, 3, p);
                for (int i = 8; i <= 16; i += 4) {
                    c.drawLine(i, 3, i, 6, p);
                    c.drawLine(i, 18, i, 21, p);
                    c.drawLine(3, i, 6, i, p);
                    c.drawLine(18, i, 21, i, p);
                }
                c.drawCircle(12, 12, 2, p);
                break;
            case "assistant":
                c.drawRoundRect(4, 4, 20, 17, 4, 4, p);
                c.drawLine(8, 17, 6, 21, p);
                c.drawLine(6, 21, 14, 17, p);
                c.drawLine(8, 9, 16, 9, p);
                c.drawLine(8, 13, 13, 13, p);
                break;
            case "panel":
                c.drawRoundRect(3, 3, 10, 10, 2, 2, p);
                c.drawRoundRect(14, 3, 21, 10, 2, 2, p);
                c.drawRoundRect(3, 14, 10, 21, 2, 2, p);
                c.drawRoundRect(14, 14, 21, 21, 2, 2, p);
                break;
            case "stop":
            case "stop_pet":
                c.drawRoundRect(5, 5, 19, 19, 4, 4, p);
                c.drawLine(9, 12, 15, 12, p);
                break;
            case "play":
                path.moveTo(8, 5.5f);
                path.lineTo(19, 12);
                path.lineTo(8, 18.5f);
                path.close();
                c.drawPath(path, p);
                break;
            case "close":
                c.drawLine(7, 7, 17, 17, p);
                c.drawLine(17, 7, 7, 17, p);
                break;
            case "pin":
                c.drawLine(8, 3, 16, 3, p);
                c.drawLine(9, 3, 9, 9, p);
                c.drawLine(15, 3, 15, 9, p);
                path.moveTo(9, 9);
                path.lineTo(5, 14);
                path.lineTo(19, 14);
                path.lineTo(15, 9);
                c.drawPath(path, p);
                c.drawLine(12, 14, 12, 22, p);
                break;
            case "note":
                c.drawRoundRect(5, 3, 19, 21, 2, 2, p);
                c.drawLine(8, 8, 16, 8, p);
                c.drawLine(8, 12, 16, 12, p);
                c.drawLine(8, 16, 13, 16, p);
                break;
            case "slingshot":
                c.drawLine(12, 21, 12, 13, p);
                c.drawLine(12, 13, 6, 5, p);
                c.drawLine(12, 13, 18, 5, p);
                c.drawCircle(12, 8, 2.2f, p);
                break;
            case "duo":
                c.drawCircle(8, 10, 4, p);
                c.drawCircle(16, 10, 4, p);
                c.drawArc(3, 14, 13, 22, 180, 180, false, p);
                c.drawArc(11, 14, 21, 22, 180, 180, false, p);
                break;
            case "chat":
                c.drawRoundRect(3, 4, 21, 16, 4, 4, p);
                c.drawLine(7, 16, 6, 21, p);
                c.drawLine(6, 21, 12, 16, p);
                c.drawCircle(9, 10, 1, p);
                c.drawCircle(12, 10, 1, p);
                c.drawCircle(15, 10, 1, p);
                break;
            case "studio":
                c.drawCircle(12, 12, 8, p);
                c.drawLine(12, 8, 12, 16, p);
                c.drawLine(8, 12, 16, 12, p);
                break;
            case "trophy":
                c.drawRoundRect(7, 4, 17, 12, 3, 3, p);
                c.drawLine(12, 12, 12, 18, p);
                c.drawLine(8, 18, 16, 18, p);
                break;
            case "portal":
                c.drawCircle(12, 12, 8, p);
                c.drawCircle(12, 12, 4.5f, p);
                c.drawCircle(12, 12, 1.5f, p);
                break;
            case "bughunt":
                c.drawCircle(12, 13, 5, p);
                c.drawLine(7, 9, 4, 6, p);
                c.drawLine(17, 9, 20, 6, p);
                c.drawLine(7, 15, 4, 18, p);
                c.drawLine(17, 15, 20, 18, p);
                break;
            case "fun":
                c.drawCircle(12, 12, 8, p);
                c.drawCircle(9, 10, 1, p);
                c.drawCircle(15, 10, 1, p);
                c.drawArc(8, 11, 16, 17, 0, 180, false, p);
                break;
            case "dance":
            case "audio":
                c.drawLine(9, 17, 9, 6, p);
                c.drawLine(9, 6, 18, 4, p);
                c.drawLine(18, 4, 18, 15, p);
                c.drawCircle(7, 17, 2, p);
                c.drawCircle(16, 15, 2, p);
                break;
            case "brain":
                c.drawCircle(9, 10, 4, p);
                c.drawCircle(15, 10, 4, p);
                c.drawCircle(10, 15, 3.5f, p);
                c.drawCircle(14, 15, 3.5f, p);
                break;
            case "lock":
                c.drawRoundRect(6, 11, 18, 20, 2, 2, p);
                c.drawArc(8, 5, 16, 14, 180, 180, false, p);
                break;
            case "jetpack":
                c.drawRoundRect(5, 4, 10, 16, 2.5f, 2.5f, p);
                c.drawRoundRect(14, 4, 19, 16, 2.5f, 2.5f, p);
                c.drawLine(10, 10, 14, 10, p);
                c.drawLine(7.5f, 16, 6, 21, p);
                c.drawLine(7.5f, 16, 9, 21, p);
                c.drawLine(16.5f, 16, 15, 21, p);
                c.drawLine(16.5f, 16, 18, 21, p);
                break;
            case "qr_scan":
            case "camera":
                c.drawRoundRect(3.5f, 3.5f, 9.5f, 9.5f, 1, 1, p);
                c.drawRoundRect(14.5f, 3.5f, 20.5f, 9.5f, 1, 1, p);
                c.drawRoundRect(3.5f, 14.5f, 9.5f, 20.5f, 1, 1, p);
                c.drawRect(14.5f, 14.5f, 17.2f, 17.2f, p);
                c.drawRect(18, 18, 20.5f, 20.5f, p);
                break;
            case "pull":
                c.drawLine(12, 4, 12, 16, p);
                c.drawLine(7.5f, 11.5f, 12, 16, p);
                c.drawLine(16.5f, 11.5f, 12, 16, p);
                c.drawLine(5, 20, 19, 20, p);
                break;
            case "push":
                c.drawLine(12, 16, 12, 4, p);
                c.drawLine(7.5f, 8.5f, 12, 4, p);
                c.drawLine(16.5f, 8.5f, 12, 4, p);
                c.drawLine(5, 20, 19, 20, p);
                break;
            case "sync":
                c.drawArc(4.5f, 4.5f, 19.5f, 19.5f, 20, 140, false, p);
                c.drawArc(4.5f, 4.5f, 19.5f, 19.5f, 200, 140, false, p);
                c.drawLine(18.5f, 7.5f, 19.5f, 12, p);
                c.drawLine(5.5f, 16.5f, 4.5f, 12, p);
                break;
            case "ninja":
                c.drawCircle(12, 12, 7.5f, p);
                c.drawLine(5, 10.5f, 19, 10.5f, p);
                c.drawLine(5, 13.5f, 19, 13.5f, p);
                c.drawCircle(9.5f, 12, 0.9f, p);
                c.drawCircle(14.5f, 12, 0.9f, p);
                break;
            case "drama":
                c.drawCircle(12, 12, 8, p);
                c.drawLine(8, 8.5f, 10.5f, 11, p);
                c.drawLine(10.5f, 8.5f, 8, 11, p);
                c.drawLine(13.5f, 8.5f, 16, 11, p);
                c.drawLine(16, 8.5f, 13.5f, 11, p);
                c.drawArc(8.5f, 14.5f, 15.5f, 18.5f, 180, 180, false, p);
                break;
            case "sparkles":
            case "fireworks":
                path.moveTo(12, 3);
                path.lineTo(14.2f, 9.8f);
                path.lineTo(21, 12);
                path.lineTo(14.2f, 14.2f);
                path.lineTo(12, 21);
                path.lineTo(9.8f, 14.2f);
                path.lineTo(3, 12);
                path.lineTo(9.8f, 9.8f);
                path.close();
                c.drawPath(path, p);
                break;
            case "theme":
                c.drawCircle(12, 12, 7.5f, p);
                c.drawLine(12, 4.5f, 12, 19.5f, p);
                break;
            case "speed":
                c.drawArc(3.5f, 5, 20.5f, 22, 180, 180, false, p);
                c.drawLine(12, 14, 17.5f, 8.5f, p);
                c.drawCircle(12, 14, 1.5f, p);
                break;
            case "shield":
                path.moveTo(12, 3.5f);
                path.lineTo(19, 6.5f);
                path.lineTo(19, 12.5f);
                path.cubicTo(19, 16.5f, 15.5f, 19.2f, 12, 20.8f);
                path.cubicTo(8.5f, 19.2f, 5, 16.5f, 5, 12.5f);
                path.lineTo(5, 6.5f);
                path.close();
                c.drawPath(path, p);
                break;
            case "settings":
                c.drawCircle(12, 12, 3.2f, p);
                c.drawCircle(12, 12, 7.2f, p);
                c.drawLine(12, 2.5f, 12, 4.8f, p);
                c.drawLine(12, 19.2f, 12, 21.5f, p);
                c.drawLine(2.5f, 12, 4.8f, 12, p);
                c.drawLine(19.2f, 12, 21.5f, 12, p);
                break;
            case "meme":
                c.drawRoundRect(3.5f, 4.5f, 20.5f, 19.5f, 2.5f, 2.5f, p);
                c.drawCircle(8.5f, 9.5f, 1.5f, p);
                path.moveTo(5, 17.5f);
                path.lineTo(10, 13);
                path.lineTo(14, 16);
                path.lineTo(17, 12.5f);
                path.lineTo(19.5f, 17.5f);
                c.drawPath(path, p);
                break;
            case "activity":
                path.moveTo(3, 12);
                path.lineTo(7.5f, 12);
                path.lineTo(10, 6);
                path.lineTo(14, 18);
                path.lineTo(16.5f, 12);
                path.lineTo(21, 12);
                c.drawPath(path, p);
                break;
            case "flash":
                path.moveTo(13.5f, 3);
                path.lineTo(6.5f, 13);
                path.lineTo(12, 13);
                path.lineTo(10.5f, 21);
                path.lineTo(17.5f, 11);
                path.lineTo(12, 11);
                path.close();
                c.drawPath(path, p);
                break;
            case "backpack":
                c.drawRoundRect(5, 7, 19, 20.5f, 3, 3, p);
                c.drawArc(8.5f, 3, 15.5f, 9, 180, 180, false, p);
                c.drawRoundRect(8, 12.5f, 16, 17.5f, 1.5f, 1.5f, p);
                c.drawLine(5, 10.5f, 19, 10.5f, p);
                break;
            case "news":
                c.drawRoundRect(3.5f, 4.5f, 20.5f, 19.5f, 2, 2, p);
                c.drawRect(6, 7.5f, 11.5f, 12, p);
                c.drawLine(13.5f, 8, 18, 8, p);
                c.drawLine(13.5f, 11.5f, 18, 11.5f, p);
                c.drawLine(6, 15, 18, 15, p);
                c.drawLine(6, 17.5f, 14.5f, 17.5f, p);
                break;
            case "weather":
                c.drawCircle(9, 9, 3.2f, p);
                c.drawRoundRect(8, 12, 20, 18, 3, 3, p);
                c.drawLine(9, 3.5f, 9, 5, p);
                c.drawLine(3.5f, 9, 5, 9, p);
                c.drawLine(11, 20, 10, 21.5f, p);
                c.drawLine(15, 20, 14, 21.5f, p);
                break;
            case "markets":
                c.drawLine(4, 19.5f, 20, 19.5f, p);
                c.drawLine(4, 5, 4, 19.5f, p);
                path.moveTo(6, 15.5f);
                path.lineTo(10.5f, 11);
                path.lineTo(14, 13.5f);
                path.lineTo(19.5f, 6.5f);
                c.drawPath(path, p);
                break;
            case "health":
                c.drawRoundRect(3.5f, 5, 20.5f, 19, 2.5f, 2.5f, p);
                path.moveTo(5.5f, 12);
                path.lineTo(9, 12);
                path.lineTo(11, 8);
                path.lineTo(13.5f, 16);
                path.lineTo(15.5f, 12);
                path.lineTo(18.5f, 12);
                c.drawPath(path, p);
                break;
            case "terminal":
            case "petos":
                c.drawRoundRect(3.5f, 4.5f, 20.5f, 19.5f, 2.2f, 2.2f, p);
                c.drawLine(7, 9.5f, 10.5f, 12, p);
                c.drawLine(10.5f, 12, 7, 14.5f, p);
                c.drawLine(12.5f, 14.5f, 17, 14.5f, p);
                break;
            case "shop":
                c.drawRoundRect(5, 8.5f, 19, 20, 2, 2, p);
                c.drawArc(8.5f, 4, 15.5f, 10.5f, 180, 180, false, p);
                c.drawLine(5, 12, 19, 12, p);
                break;
            case "coin":
                c.drawCircle(12, 12, 8, p);
                c.drawCircle(12, 12, 5, p);
                c.drawLine(12, 8.8f, 12, 15.2f, p);
                break;
            case "laser":
                c.drawCircle(12, 12, 3.2f, p);
                c.drawLine(12, 3.5f, 12, 6.5f, p);
                c.drawLine(12, 17.5f, 12, 20.5f, p);
                c.drawLine(3.5f, 12, 6.5f, 12, p);
                c.drawLine(17.5f, 12, 20.5f, 12, p);
                break;
            case "musicbox":
                c.drawRoundRect(4, 7, 20, 19, 2.2f, 2.2f, p);
                c.drawLine(10, 15, 10, 10, p);
                c.drawLine(10, 10, 15, 9, p);
                c.drawLine(15, 9, 15, 14, p);
                c.drawCircle(8.8f, 15.2f, 1.3f, p);
                c.drawCircle(13.8f, 14.2f, 1.3f, p);
                break;
            case "treat":
                c.drawRoundRect(6, 9, 18, 15, 3, 3, p);
                c.drawCircle(6.5f, 9, 2.1f, p);
                c.drawCircle(6.5f, 15, 2.1f, p);
                c.drawCircle(17.5f, 9, 2.1f, p);
                c.drawCircle(17.5f, 15, 2.1f, p);
                break;
            case "report":
                c.drawRoundRect(5, 3.5f, 19, 20.5f, 2, 2, p);
                c.drawLine(8, 8, 16, 8, p);
                c.drawLine(8, 12, 16, 12, p);
                c.drawLine(8, 16, 13, 16, p);
                break;
            case "poll":
                c.drawRoundRect(4, 4, 20, 20, 3, 3, p);
                c.drawLine(7.5f, 9, 13.5f, 9, p);
                c.drawLine(7.5f, 12.5f, 16.5f, 12.5f, p);
                c.drawLine(7.5f, 16, 11.5f, 16, p);
                break;
            case "debug":
                c.drawCircle(10.5f, 10.5f, 6.2f, p);
                c.drawLine(15.2f, 15.2f, 20.5f, 20.5f, p);
                c.drawLine(7.2f, 10.5f, 9.2f, 10.5f, p);
                c.drawLine(9.2f, 10.5f, 10.5f, 8.0f, p);
                c.drawLine(10.5f, 8.0f, 11.8f, 13.0f, p);
                c.drawLine(11.8f, 13.0f, 13.5f, 10.5f, p);
                break;
            default:
                c.drawCircle(12, 12, 7, p);
                c.drawLine(12, 8, 12, 12, p);
                c.drawLine(12, 12, 15, 14, p);
                break;
        }
        c.restore();
    }
}
