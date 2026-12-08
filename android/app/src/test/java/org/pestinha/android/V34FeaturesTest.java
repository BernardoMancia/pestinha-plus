package org.pestinha.android;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.view.View;
import android.view.WindowManager;
import android.widget.LinearLayout;
import java.lang.reflect.Proxy;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;
import static org.junit.Assert.*;

@RunWith(RobolectricTestRunner.class)
@Config(sdk = 28, manifest = Config.NONE)
public class V34FeaturesTest {
    private Context ctx;

    @Before public void setUp() {
        ctx = RuntimeEnvironment.getApplication();
        ctx.getSharedPreferences("pet", 0).edit().clear().commit();
        Characters.invalidateCache();
    }

    @Test public void petCustomNameAndOwnerNamePersistAndReset() {
        assertEquals("Bryan", Characters.name(ctx, "bryan"));
        String updated = Characters.setCustomName(ctx, "bryan", "Pipoca");
        assertEquals("Pipoca", updated);
        assertEquals("Pipoca", Characters.name(ctx, "bryan"));
        assertEquals("Bryan", Characters.setCustomName(ctx, "bryan", ""));

        assertEquals("Lucas", Characters.setOwnerName(ctx, "Lucas"));
        assertEquals("Lucas", Characters.ownerName(ctx));
    }

    @Test public void petViewLivingAnimationsAndStarFxRenderCleanly() {
        PetView pv = new PetView(ctx);
        pv.measure(View.MeasureSpec.makeMeasureSpec(180, View.MeasureSpec.EXACTLY),
                View.MeasureSpec.makeMeasureSpec(150, View.MeasureSpec.EXACTLY));
        pv.layout(0, 0, 180, 150);
        Bitmap bmp = Bitmap.createBitmap(180, 150, Bitmap.Config.ARGB_8888);
        Canvas canvas = new Canvas(bmp);
        pv.starFxEnabled = true;
        pv.pulseSquash(1.15f, 0.85f);
        String[] anims = {"stretch_yawn", "wave_hello", "wiggle_excite", "celebrate", "curious_tilt", "joy_bounce", "nod_off", "purr_glow"};
        for (String a : anims) {
            pv.triggerLivingAnim(a, 1500L);
            pv.draw(canvas);
        }
        pv.startDrama(3000L);
        pv.clearDrama();
        pv.draw(canvas);
        bmp.recycle();
    }

    @Test public void quickMenuHasPollAndV5LabelAndLightThemeWorks() {
        Design.toggleTheme(ctx);
        assertTrue(Design.isLight(ctx));
        WindowManager wm = (WindowManager) Proxy.newProxyInstance(
                WindowManager.class.getClassLoader(),
                new Class[]{WindowManager.class},
                (o, m, a) -> null);
        QuickMenu qm = new QuickMenu(ctx, wm, act -> {});
        LinearLayout content = qm.content(false, false, false, 4);
        assertNotNull(content.findViewWithTag("poll"));
        assertNotNull(content.findViewWithTag("debug"));
        assertNotNull(ActionIcon.drawable(ctx, "poll", 24, Design.accent(ctx)));
        assertNotNull(ActionIcon.drawable(ctx, "debug", 24, Design.accent(ctx)));
    }
}
