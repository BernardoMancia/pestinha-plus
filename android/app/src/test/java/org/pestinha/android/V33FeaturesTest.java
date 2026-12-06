package org.pestinha.android;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.view.View;
import android.view.WindowManager;
import android.widget.LinearLayout;
import java.lang.reflect.Proxy;
import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;
import static org.junit.Assert.*;

@RunWith(RobolectricTestRunner.class)
@Config(sdk = 28, manifest = Config.NONE)
public class V33FeaturesTest {

    @Test public void newsCatalogAndTopicsAre100PercentPortuguese() throws Exception {
        Context c = RuntimeEnvironment.getApplication();
        JSONArray entries = FeedCatalog.entries(c);
        assertEquals(16, entries.length());
        for (int i = 0; i < entries.length(); i++) {
            JSONObject row = entries.getJSONObject(i);
            assertEquals("pt-BR", row.getString("language"));
            assertTrue(row.getString("url").startsWith("https://"));
        }
        assertEquals(9, NewsRepository.TOPICS.length);
        for (String src : NewsRepository.SOURCES) {
            assertFalse(src.toLowerCase().contains("inglês"));
            assertTrue(src.contains("PT-BR"));
        }
    }

    @Test public void v33VectorIconsAndSoundsWork() {
        Context c = RuntimeEnvironment.getApplication();
        String[] icons = {"backpack", "news", "weather", "markets", "health", "terminal", "petos", "shop", "coin", "laser", "musicbox", "treat", "report"};
        for (String kind : icons) {
            assertNotNull(ActionIcon.drawable(c, kind, 24, 0xff63e56f));
        }
        String[] sfx = {"pickup", "stow", "coin", "news", "weather", "chime"};
        for (String s : sfx) {
            short[] pcm = SoundEngine.synthesize(s, 0.5f);
            assertTrue(pcm.length > 200);
        }
        short[] custom = SoundEngine.synthesizeNotes(new double[][]{{523.25, 0.08, 1}, {659.25, 0.08, 0}}, 0.5f);
        assertTrue(custom.length > 400);
    }

    @Test public void petViewRendersThemesAndWeatherFx() {
        Context c = RuntimeEnvironment.getApplication();
        PetView pv = new PetView(c);
        pv.measure(View.MeasureSpec.makeMeasureSpec(180, View.MeasureSpec.EXACTLY),
                View.MeasureSpec.makeMeasureSpec(150, View.MeasureSpec.EXACTLY));
        pv.layout(0, 0, 180, 150);
        Bitmap bmp = Bitmap.createBitmap(180, 150, Bitmap.Config.ARGB_8888);
        Canvas canvas = new Canvas(bmp);
        pv.notebook = true;
        pv.notebookApp = "NOTÍCIAS";
        for (String theme : new String[]{"classic", "cyberpunk", "retro", "gold", "pastel"}) {
            pv.notebookTheme = theme;
            pv.draw(canvas);
        }
        pv.hasUmbrella = true;
        pv.hasScarf = true;
        for (String fx : new String[]{"rain", "storm", "hot", "cold", "night"}) {
            pv.weatherFx = fx;
            pv.draw(canvas);
        }
        bmp.recycle();
    }

    @Test public void quickMenuIncludesV33Shortcuts() {
        Context c = RuntimeEnvironment.getApplication();
        WindowManager wm = (WindowManager) Proxy.newProxyInstance(
                WindowManager.class.getClassLoader(),
                new Class[]{WindowManager.class},
                (o, m, a) -> null);
        QuickMenu qm = new QuickMenu(c, wm, act -> {});
        LinearLayout content = qm.content(false, false, false, 4);
        assertNotNull(content.findViewWithTag("petos"));
        assertNotNull(content.findViewWithTag("backpack"));
        assertNotNull(content.findViewWithTag("news"));
        assertNotNull(content.findViewWithTag("treat"));
    }
}
