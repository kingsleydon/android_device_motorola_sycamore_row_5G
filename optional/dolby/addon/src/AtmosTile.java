package org.lineageos.sycamore.atmos;

import android.service.quicksettings.Tile;
import android.service.quicksettings.TileService;
import android.util.Log;

public final class AtmosTile extends TileService {
    @Override public void onStartListening() {
        update(false);
    }

    @Override public void onClick() {
        update(true);
    }

    private void update(boolean toggle) {
        Tile tile = getQsTile();
        if (tile == null) return;
        try (Atmos effect = new Atmos()) {
            if (toggle) effect.enable(!effect.enabled());
            tile.setState(effect.enabled() ? Tile.STATE_ACTIVE : Tile.STATE_INACTIVE);
        } catch (RuntimeException e) {
            Log.w("AtmosTile", "Cannot access DAX", e);
            tile.setState(Tile.STATE_UNAVAILABLE);
        }
        tile.updateTile();
    }
}
