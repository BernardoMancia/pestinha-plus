package org.pestinha.android;

import org.junit.Test;
import java.io.DataInputStream;
import java.io.File;
import java.io.FileInputStream;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;

public class PetArtPerformanceTest {

    private static int[] readPngMeta(File file) throws Exception {
        try (DataInputStream in = new DataInputStream(new FileInputStream(file))) {
            byte[] sig = new byte[8];
            in.readFully(sig);
            assertEquals((byte) 0x89, sig[0]);
            assertEquals((byte) 'P', sig[1]);
            assertEquals((byte) 'N', sig[2]);
            assertEquals((byte) 'G', sig[3]);
            in.readInt();
            in.readInt();
            int w = in.readInt();
            int h = in.readInt();
            in.readUnsignedByte();
            int colorType = in.readUnsignedByte();
            return new int[]{w, h, colorType};
        }
    }

    @Test
    public void calculateInSampleSizeReducesLargeAtlasSafely() {
        assertEquals(4, PetArt.calculateInSampleSize(3072, 2048, 768, 512));
        assertEquals(8, PetArt.calculateInSampleSize(2048, 2048, 256, 256));
        assertEquals(1, PetArt.calculateInSampleSize(256, 256, 256, 256));
    }

    @Test
    public void hdArtAssetsExistHaveTransparencyAndFitMemoryBudget() throws Exception {
        File atlasFile = new File("src/main/assets/art/pets-hd.png");
        File presFile = new File("src/main/assets/art/presidente-hd.png");
        assertTrue(atlasFile.isFile());
        assertTrue(presFile.isFile());

        int[] atlas = readPngMeta(atlasFile);
        int[] pres = readPngMeta(presFile);
        assertTrue(atlas[0] > 500 && atlas[1] > 400);
        assertTrue(pres[0] > 400 && pres[1] > 400);
        assertTrue("Atlas must have alpha channel", atlas[2] == 6 || atlas[2] == 4);
        assertTrue("Presidente must have alpha channel", pres[2] == 6 || pres[2] == 4);

        int sampleAtlas = PetArt.calculateInSampleSize(atlas[0], atlas[1], PetArt.DEFAULT_TARGET_SIZE * 3, PetArt.DEFAULT_TARGET_SIZE * 2);
        int samplePres = PetArt.calculateInSampleSize(pres[0], pres[1], PetArt.DEFAULT_TARGET_SIZE, PetArt.DEFAULT_TARGET_SIZE);
        assertTrue(sampleAtlas >= 1);
        assertTrue(samplePres >= 2);

        int fivePetCacheBytes = 5 * PetArt.DEFAULT_TARGET_SIZE * PetArt.DEFAULT_TARGET_SIZE * 4;
        assertTrue("Expected 5 HD sprites < 3 MB, got " + fivePetCacheBytes, fivePetCacheBytes < 3 * 1024 * 1024);
    }

    @Test
    public void accessoryLayersKeepCleanHdBaseWhenSwapped() {
        assertEquals("jorge", PetView.resolveArtId("jorge", true, false, false, false, false, false));
        assertEquals("bryan", PetView.resolveArtId("jorge", false, false, false, false, false, false));
        assertEquals("bryan", PetView.resolveArtId("jorge", true, false, false, false, false, true));
        assertEquals("mimir", PetView.resolveArtId("mimir", false, true, false, false, false, false));
        assertEquals("bryan", PetView.resolveArtId("mimir", false, false, false, false, false, false));
        assertEquals("luna", PetView.resolveArtId("luna", false, false, true, false, false, false));
        assertEquals("lula", PetView.resolveArtId("lula", false, false, false, true, true, false));
        assertEquals("bryan", PetView.resolveArtId("lula", false, false, false, true, false, false));
        assertEquals("bryan", PetView.resolveArtId("custom-pet", false, false, false, false, false, false));
    }
}
