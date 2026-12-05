package org.pestinha.android;

import org.junit.Test;
import java.util.Arrays;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;

public class JetpackMobilityTest {

    @Test
    public void jetpackRegisteredInCharactersWithLabelAndColor() {
        assertTrue(Arrays.asList(Characters.ALL_ACCESSORIES).contains("jetpack"));
        assertEquals(17, Characters.ALL_ACCESSORIES.length);
        assertEquals("#546e7a", Characters.defaultAccessoryColor("jetpack"));
        assertEquals("Jetpack Voador", Characters.accessoryLabel("jetpack"));
    }

    @Test
    public void soundEngineSynthesizesJetpackThrusterAudio() {
        short[] pcm = SoundEngine.synthesize("jetpack", 0.5f);
        assertTrue(pcm.length > 2000);
        int maxAmp = 0;
        for (short s : pcm) {
            maxAmp = Math.max(maxAmp, Math.abs(s));
        }
        assertTrue(maxAmp > 500);
    }
}
