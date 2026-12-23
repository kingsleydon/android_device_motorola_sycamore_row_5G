// SPDX-License-Identifier: Apache-2.0
package org.lineageos.sycamore;

import android.content.Context;
import android.database.ContentObserver;
import android.hardware.display.DisplayManager;
import android.os.Handler;
import android.os.UserHandle;
import android.provider.Settings;
import android.util.Slog;
import android.view.Display;

import com.android.server.SystemService;
import com.android.internal.os.BackgroundThread;

import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

/** Synchronize Himax edge rejection with the built-in portrait-native panel. */
public final class PanelService extends SystemService implements DisplayManager.DisplayListener {
    private final Handler handler = BackgroundThread.getHandler();
    private DisplayManager manager;
    private int applied = -1;
    private static final String WAKE = "/proc/gesture_control";
    private static final String DIRECTION = "/proc/panel_direction";

    public PanelService(Context context) {
        super(context);
    }

    @Override public void onStart() {
        manager = getContext().getSystemService(DisplayManager.class);
        manager.registerDisplayListener(this, handler);
        getContext().getContentResolver().registerContentObserver(
                Settings.Secure.getUriFor(Settings.Secure.DOUBLE_TAP_TO_WAKE), false,
                new ContentObserver(handler) {
                    @Override public void onChange(boolean selfChange) {
                        updateWakeGesture();
                    }
                }, UserHandle.USER_ALL);
        handler.post(() -> onDisplayChanged(Display.DEFAULT_DISPLAY));
    }

    @Override public void onUserSwitching(TargetUser from, TargetUser to) {
        handler.post(this::updateWakeGesture);
    }

    private void updateWakeGesture() {
        Display display = manager.getDisplay(Display.DEFAULT_DISPLAY);
        if (display == null || display.getState() != Display.STATE_ON) return;
        int enabled = Settings.Secure.getIntForUser(getContext().getContentResolver(),
                Settings.Secure.DOUBLE_TAP_TO_WAKE, 0, UserHandle.USER_CURRENT);
        // Each write changes the kernel IRQ wake reference count, even for the same value.
        try {
            String current = readNode(WAKE).trim();
            String requested = enabled == 1 ? "1" : "0";
            if (current.equals(requested) || !(current.equals("0") || current.equals("1"))) return;
            try (FileOutputStream output = new FileOutputStream(WAKE)) {
                output.write(requested.charAt(0));
            }
        } catch (IOException e) {
            Slog.w("SycamorePanel", "Cannot update double tap to wake", e);
        }
    }

    // Read through EOF to reset the Himax gesture driver's per-read state.
    private static String readNode(String path) throws IOException {
        try (FileInputStream input = new FileInputStream(path)) {
            byte[] buffer = new byte[4096];
            int count = input.read(buffer);
            if (count <= 0) return "";
            String value = new String(buffer, 0, count, StandardCharsets.US_ASCII);
            if (input.read(buffer) > 0) throw new IOException("Unexpected driver response");
            return value;
        }
    }

    @Override public void onDisplayAdded(int id) {
        onDisplayChanged(id);
    }

    @Override public void onDisplayRemoved(int id) {
        if (id == Display.DEFAULT_DISPLAY) applied = -1;
    }

    @Override public void onDisplayChanged(int id) {
        if (id != Display.DEFAULT_DISPLAY) return;
        Display display = manager.getDisplay(id);
        if (display == null || display.getState() != Display.STATE_ON) {
            applied = -1;
            return;
        }
        int rotation = display.getRotation();
        if (rotation == applied) return;
        if (applied == -1) updateWakeGesture();
        try (FileOutputStream output = new FileOutputStream(DIRECTION)) {
            output.write('0' + rotation);
            if (readNode(DIRECTION).startsWith("direction= " + rotation)) applied = rotation;
        } catch (IOException e) {
            Slog.w("SycamorePanel", "Cannot update touch orientation", e);
        }
    }
}
