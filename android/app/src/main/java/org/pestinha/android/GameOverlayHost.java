package org.pestinha.android;

import android.view.MotionEvent;

final class GameOverlayHost {
    private BrickGameOverlay arcade;
    private SlingshotGameOverlay slingshot;
    private BugHuntOverlay bugHunt;

    boolean isActive() {
        return arcade != null || slingshot != null || bugHunt != null;
    }

    void attachArcade(BrickGameOverlay overlay) {
        arcade = overlay;
    }

    void clearArcade() {
        arcade = null;
    }

    void attachSlingshot(SlingshotGameOverlay overlay) {
        slingshot = overlay;
    }

    void clearSlingshot() {
        slingshot = null;
    }

    void attachBugHunt(BugHuntOverlay overlay) {
        bugHunt = overlay;
    }

    void clearBugHunt() {
        bugHunt = null;
    }

    boolean dispatchPetTouch(MotionEvent event) {
        return arcade != null && arcade.touch(event);
    }

    void onScreenChanged(boolean screenOn) {
        if (arcade != null) arcade.screen(screenOn);
        if (slingshot != null) slingshot.screen(screenOn);
        if (bugHunt != null) bugHunt.screen(screenOn);
    }

    void onConfigurationChanged() {
        if (arcade != null) arcade.resized();
    }

    void closeAll() {
        BrickGameOverlay a = arcade;
        arcade = null;
        if (a != null) {
            try { a.close(); } catch (Throwable ignored) {}
        }
        SlingshotGameOverlay s = slingshot;
        slingshot = null;
        if (s != null) {
            try { s.close(); } catch (Throwable ignored) {}
        }
        BugHuntOverlay b = bugHunt;
        bugHunt = null;
        if (b != null) {
            try { b.close(); } catch (Throwable ignored) {}
        }
    }
}
