package org.lineageos.sycamore.atmos;

import android.os.Bundle;
import android.preference.ListPreference;
import android.preference.Preference;
import android.preference.PreferenceActivity;
import android.preference.PreferenceScreen;
import android.preference.SwitchPreference;
import android.util.Log;
import java.util.Arrays;

public final class AtmosSettings extends PreferenceActivity {
    private SwitchPreference power;
    private ListPreference profile;
    private Preference equalizer;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        PreferenceScreen screen = getPreferenceManager().createPreferenceScreen(this);
        power = new SwitchPreference(this);
        power.setPersistent(false);
        power.setTitle(R.string.title);
        power.setOnPreferenceChangeListener((pref, value) -> {
            refresh((Boolean) value, null);
            return false; // The controls use the values read back from DAX.
        });
        screen.addPreference(power);
        profile = new ListPreference(this);
        profile.setPersistent(false);
        profile.setTitle(R.string.mode);
        profile.setOnPreferenceChangeListener((pref, value) -> {
            refresh(null, Integer.parseInt((String) value));
            return false;
        });
        screen.addPreference(profile);
        equalizer = new Preference(this);
        equalizer.setTitle(R.string.equalizer);
        equalizer.setOnPreferenceClickListener(pref -> {
            SpeakerEqualizer.open(this);
            return true;
        });
        screen.addPreference(equalizer);
        setPreferenceScreen(screen);
    }

    @Override protected void onResume() {
        super.onResume();
        refresh(null, null);
    }

    private void refresh(Boolean enabled, Integer selection) {
        try (Atmos effect = new Atmos()) {
            if (enabled != null) effect.enable(enabled);
            if (selection != null) effect.select(selection);
            String[] labels = getResources().getStringArray(R.array.profiles);
            int count = Math.min(labels.length, effect.profileCount());
            int current = effect.profile();
            String[] values = new String[count];
            for (int i = 0; i < count; i++) values[i] = Integer.toString(i);
            profile.setEntries(Arrays.copyOf(labels, count));
            profile.setEntryValues(values);
            profile.setValue(Integer.toString(current));
            profile.setSummary(profile.getEntry());
            power.setChecked(effect.enabled());
            power.setEnabled(true);
            power.setSummary(null);
            profile.setEnabled(power.isChecked() && count > 0);
            equalizer.setEnabled(power.isChecked() && current == Atmos.MUSIC);
        } catch (RuntimeException e) {
            Log.w("AtmosSettings", "Cannot access DAX", e);
            power.setEnabled(false);
            power.setSummary(R.string.unavailable);
            profile.setEnabled(false);
            profile.setSummary(null);
            equalizer.setEnabled(false);
        }
    }
}
