// SPDX-License-Identifier: Apache-2.0
package org.lineageos.sycamore.atmos;

import android.app.AlertDialog;
import android.content.Context;
import android.media.AudioAttributes;
import android.media.AudioDeviceInfo;
import android.media.AudioManager;
import android.util.Log;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.SeekBar;
import android.widget.TextView;
import android.widget.Toast;
import java.util.Arrays;
import java.util.List;

final class SpeakerEqualizer {
    private static final int[] HZ = {47, 234, 469, 844, 1313, 2250, 3750, 5813, 9000, 13875};

    private static boolean speaker(Context context) {
        AudioAttributes media = new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA)
                .setContentType(AudioAttributes.CONTENT_TYPE_MUSIC).build();
        List<AudioDeviceInfo> devices = context.getSystemService(AudioManager.class)
                .getAudioDevicesForAttributes(media);
        return devices.size() == 1 && devices.get(0).getType() == AudioDeviceInfo.TYPE_BUILTIN_SPEAKER;
    }

    static void open(Context context) {
        if (!speaker(context)) {
            Toast.makeText(context, R.string.speaker_required, Toast.LENGTH_SHORT).show();
            return;
        }
        int[] original;
        try (Atmos effect = new Atmos()) {
            original = effect.gains();
        } catch (RuntimeException e) {
            report(context, e);
            return;
        }
        int[] edited = original.clone();
        ScrollView scroll = new ScrollView(context);
        LinearLayout layout = new LinearLayout(context);
        layout.setOrientation(LinearLayout.VERTICAL);
        int padding = Math.round(20 * context.getResources().getDisplayMetrics().density);
        layout.setPadding(padding, padding, padding, padding);
        scroll.addView(layout);
        for (int i = 0; i < HZ.length; i++) addBand(layout, i, edited);
        new AlertDialog.Builder(context).setTitle(R.string.equalizer).setView(scroll)
                .setNegativeButton(android.R.string.cancel, null)
                .setNeutralButton(R.string.flat, (dialog, which) -> save(context, original, new int[20]))
                .setPositiveButton(android.R.string.ok, (dialog, which) -> save(context, original, edited))
                .show();
    }

    private static void addBand(LinearLayout layout, int index, int[] gains) {
        Context context = layout.getContext();
        TextView label = new TextView(context);
        SeekBar slider = new SeekBar(context);
        slider.setMax(24);
        int band = index * 2;
        slider.setProgress(Math.round(gains[band] / 8f) + 12);
        label.setText(context.getString(R.string.gain, HZ[index], gains[band] / 16f));
        slider.setContentDescription(label.getText());
        slider.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            @Override public void onProgressChanged(SeekBar bar, int progress, boolean user) {
                if (!user) return;
                // DAX stores sixteenths of a dB. Interpolate between the ten visible bands.
                gains[band] = (progress - 12) * 8;
                if (band > 0) gains[band - 1] = (gains[band - 2] + gains[band]) / 2;
                gains[band + 1] = band + 2 < gains.length
                        ? (gains[band] + gains[band + 2]) / 2 : gains[band];
                label.setText(context.getString(R.string.gain, HZ[index], gains[band] / 16f));
                bar.setContentDescription(label.getText());
            }
            @Override public void onStartTrackingTouch(SeekBar bar) {}
            @Override public void onStopTrackingTouch(SeekBar bar) {}
        });
        layout.addView(label);
        layout.addView(slider);
    }

    private static void save(Context context, int[] original, int[] values) {
        if (Arrays.equals(original, values)) return;
        if (!speaker(context)) {
            Toast.makeText(context, R.string.speaker_required, Toast.LENGTH_SHORT).show();
            return;
        }
        try (Atmos effect = new Atmos()) {
            effect.applyGains(original, values);
        } catch (RuntimeException e) {
            report(context, e);
        }
    }

    private static void report(Context context, RuntimeException e) {
        Log.w("SpeakerEqualizer", "Cannot access DAX gains", e);
        Toast.makeText(context, R.string.unavailable, Toast.LENGTH_SHORT).show();
    }
}
