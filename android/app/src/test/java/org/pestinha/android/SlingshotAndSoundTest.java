package org.pestinha.android;

import org.junit.Test;
import java.util.ArrayList;
import static org.junit.Assert.*;

public class SlingshotAndSoundTest {
    @Test
    public void slingshotPullPreviewLaunchAndSimulate() {
        ArrayList<String> events = new ArrayList<>();
        SlingshotGameModel model = new SlingshotGameModel(640f, (k, x, y) -> events.add(k));
        assertEquals(SlingshotGameModel.State.READY, model.state);
        assertTrue(model.remainingTargets() >= 2);

        model.pull(SlingshotGameModel.ANCHOR_X - 60f, model.anchorY + 30f);
        assertEquals(SlingshotGameModel.State.AIMING, model.state);
        assertTrue(model.previewTrajectory(10).length >= 3);

        assertTrue(model.release());
        assertEquals(SlingshotGameModel.State.FLYING, model.state);
        assertTrue(events.contains("launch"));

        for (int i = 0; i < 400 && model.state == SlingshotGameModel.State.FLYING; i++) {
            model.tick(0.016f);
        }
        assertNotEquals(SlingshotGameModel.State.FLYING, model.state);
    }

    @Test
    public void soundEngineSynthesizesNonEmptyPcmWaveforms() {
        for (String kind : new String[]{"caress", "poke", "bounce", "care", "brick", "launch", "win", "achievement", "portal", "dance", "ninja", "drama", "bug_hit", "cheat", "roulette", "quiz_ok"}) {
            short[] pcm = SoundEngine.synthesize(kind, 0.5f);
            assertTrue("Expected PCM samples for " + kind, pcm.length > 500);
            int peak = 0;
            for (short s : pcm) peak = Math.max(peak, Math.abs((int) s));
            assertTrue("Expected audible waveform for " + kind, peak > 1000);
        }
        assertEquals(16, Characters.ALL_ACCESSORIES.length);
    }
}
