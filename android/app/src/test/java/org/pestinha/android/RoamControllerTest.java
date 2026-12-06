package org.pestinha.android;

import org.junit.Test;
import java.util.Random;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

public class RoamControllerTest {

    @Test
    public void committedWalkReachesTargetAndPausesInsteadOfOscillating() {
        RoamController rc = new RoamController(new Random(42));
        float x = 100f;
        float y = 800f;
        float vx = 0f;
        float vy = 0f;
        long now = 1000L;
        float minX = 0f, maxX = 900f, minY = 50f, maxY = 800f;

        RoamController.StepOutput first = rc.step(0.033f, x, y, vx, vy, minX, maxX, minY, maxY, 1f, 80, 0.5, 1f, "ativo", "observando", false, false, 0f, now);
        float chosenTarget = rc.targetX();
        assertTrue(chosenTarget >= minX && chosenTarget <= maxX);
        assertTrue(Math.abs(chosenTarget - x) >= 200f);

        int signChanges = 0;
        float prevSign = 0f;
        boolean arrived = false;
        for (int i = 0; i < 400; i++) {
            now += 33L;
            RoamController.StepOutput out = rc.step(0.033f, x, y, vx, vy, minX, maxX, minY, maxY, 1f, 80, 0.5, 1f, "ativo", "observando", false, false, 0f, now);
            vx = out.vx;
            vy = out.vy;
            x = Math.max(minX, Math.min(maxX, x + vx * 0.033f));
            y = Math.min(maxY, y + vy * 0.033f);
            if (Math.abs(vx) > 5f) {
                float s = Math.signum(vx);
                if (prevSign != 0f && s != prevSign) signChanges++;
                prevSign = s;
            }
            if (rc.targetX() < 0f && Math.abs(x - chosenTarget) < 20f) {
                arrived = true;
                break;
            }
        }
        assertTrue(arrived);
        assertEquals(0, signChanges);
    }

    @Test
    public void freezesDuringScaredDramaOrCaress() {
        RoamController rc = new RoamController(new Random(7));
        rc.nudgeRoam(100f, 0f, 900f, 1f, 100, 1f, "hiperativo", 1000L);
        assertTrue(rc.targetX() >= 0f);
        RoamController.StepOutput out = rc.step(0.033f, 100f, 800f, 120f, 0f, 0f, 900f, 50f, 800f, 1f, 100, 0.5, 1f, "hiperativo", "assustado", false, false, 0f, 1033L);
        assertTrue(rc.targetX() < 0f);
        assertTrue(Math.abs(out.vx) < 120f);
    }

    @Test
    public void jetpackFlightBurnsFuelAndLandsSmoothly() {
        RoamController rc = new RoamController(new Random(9));
        rc.triggerFlight(0f, 900f, 50f, 800f, "ativo", true, 1000L);
        assertTrue(rc.jetpackFlying);
        float fuelBefore = rc.jetpackFuel;
        RoamController.StepOutput out = rc.step(0.5f, 300f, 500f, 0f, -100f, 0f, 900f, 50f, 800f, 1f, 80, 0.5, 1f, "ativo", "feliz", false, true, 1f, 1500L);
        assertTrue(out.emitExhaust);
        assertTrue(rc.jetpackFuel < fuelBefore);

        RoamController.StepOutput endOut = rc.step(0.1f, 300f, 500f, 20f, 50f, 0f, 900f, 50f, 800f, 1f, 80, 0.5, 1f, "ativo", "feliz", false, true, 0.88f, 20000L);
        assertFalse(rc.jetpackFlying);
        assertTrue(rc.jetpackLanding);
        RoamController.StepOutput landed = rc.step(0.1f, 300f, 798f, endOut.vx, endOut.vy, 0f, 900f, 50f, 800f, 1f, 80, 0.5, 1f, "ativo", "feliz", false, true, 0.35f, 20100L);
        assertFalse(rc.jetpackLanding);
        assertEquals(0f, landed.jetpackThrust, 0.001f);
    }
}
