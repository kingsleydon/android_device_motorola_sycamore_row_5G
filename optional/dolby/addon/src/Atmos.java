package org.lineageos.sycamore.atmos;

import android.media.audiofx.AudioEffect;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.Arrays;
import java.util.UUID;

/** Stock DAX global output mix. Release control back to DaxService after each operation. */
final class Atmos extends AudioEffect implements AutoCloseable {
    private static final UUID DAP = UUID.fromString("9d4921da-8225-4f29-aefa-39537a04bcaa");
    private static final int COMMAND = 5;
    private static final int POWER = 0;
    private static final int PROFILE_COUNT = 0x03000000;
    private static final int PROFILE = 0x0a000000;
    static final int MUSIC = 2;
    private static final int PROFILE_PARAMETER = 0x01000000;
    private static final int GRAPHIC_GAINS = 110;
    private static final int BANDS = 20;

    Atmos() {
        super(EFFECT_TYPE_NULL, DAP, 1, 0);
    }

    private int read(int parameter) {
        ByteBuffer value = ByteBuffer.allocate(12).order(ByteOrder.LITTLE_ENDIAN);
        value.putInt(parameter);
        if (getParameter(COMMAND + parameter, value.array()) < Integer.BYTES) {
            throw new IllegalStateException("DAX parameter unavailable");
        }
        return value.getInt(0);
    }

    private void write(int parameter, int value) {
        byte[] request = ByteBuffer.allocate(12).order(ByteOrder.LITTLE_ENDIAN)
                .putInt(parameter).putInt(1).putInt(value).array();
        if (!hasControl() || setParameter(COMMAND, request) != SUCCESS) {
            throw new IllegalStateException("DAX write failed");
        }
    }

    boolean enabled() {
        return read(POWER) > 0;
    }

    void enable(boolean on) {
        boolean previous = enabled();
        write(POWER, on ? 1 : 0);
        if (setEnabled(on) != SUCCESS || enabled() != on) {
            write(POWER, previous ? 1 : 0);
            setEnabled(previous);
            throw new IllegalStateException("DAX power change failed");
        }
    }

    int profileCount() {
        return read(PROFILE_COUNT);
    }

    int profile() {
        return read(PROFILE);
    }

    void select(int profile) {
        if (profile < 0 || profile >= profileCount()) {
            throw new IllegalArgumentException("Unsupported DAX profile");
        }
        write(PROFILE, profile);
        if (profile() != profile) throw new IllegalStateException("DAX profile change failed");
    }

    int[] gains() {
        if (!enabled() || profile() != MUSIC) throw new IllegalStateException("Music required");
        int key = PROFILE_PARAMETER | (GRAPHIC_GAINS << 16) | (MUSIC << 8) | COMMAND;
        byte[] data = new byte[(BANDS + 2) * Integer.BYTES];
        if (getParameter(key, data) < BANDS * Integer.BYTES) {
            throw new IllegalStateException("Missing equalizer data");
        }
        int[] values = new int[BANDS];
        ByteBuffer.wrap(data).order(ByteOrder.LITTLE_ENDIAN).asIntBuffer().get(values);
        return values;
    }

    void applyGains(int[] original, int[] values) {
        if (values.length != BANDS || !hasControl() || !Arrays.equals(original, gains())) {
            throw new IllegalStateException("Equalizer state changed");
        }
        ByteBuffer data = ByteBuffer.allocate((BANDS + 4) * Integer.BYTES)
                .order(ByteOrder.LITTLE_ENDIAN);
        data.putInt(PROFILE_PARAMETER).putInt(BANDS + 1).putInt(MUSIC).putInt(GRAPHIC_GAINS);
        for (int gain : values) {
            if (gain < -96 || gain > 96) throw new IllegalArgumentException("Gain outside ±6 dB");
            data.putInt(gain);
        }
        if (setParameter(COMMAND, data.array()) != SUCCESS || !Arrays.equals(values, gains())) {
            throw new IllegalStateException("Equalizer readback failed");
        }
    }

    @Override public void close() {
        release();
    }
}
