# VibeBeat v2.0.0 Upgrade Kit

## Included Assets & Modules
1. **`icons/`**: High-contrast fluorescent green (`#39FF14`) icons on obsidian backing plates for every playback state (`default`, `playing`, `paused`, `stopped`, `muted`, `buffering`) in multi-size `.ico` (Windows taskbar/tray), `.png` (`16x16` to `512x512`), and `.svg`.
2. **`skins/`**:
   - `Default` (preserves all existing layout & features intact)
   - `Minimal Desktop Bar` (dockable Top or Bottom of desktop)
   - `JetAudio Classic` (metallic rack chassis + recessed fluorescent VFD LCD)
   - `ThemeMotion` engine (`data-thememotion="on"`) synced to audio RMS/bass energy.
3. **`visualizer/`**: Smooth exponential attack/decay bar graph with motion-trail persistence fade and gravity peak caps (both Web Canvas JS and Python PyQt6 versions).
4. **`tray-and-popup/`**: Drop-to-system-tray on close, full playback & skin menu in tray, dynamic state icons, and custom floating popup on every track change.
5. **`packaging/` & `.github/workflows/release.yml`**: Automated `.deb`, `.rpm`, and Windows `.exe` builds triggered by pushing a `v*` Git tag over SSH.
