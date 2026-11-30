/**
 * VibeBeat v4.0.0 — SkinManager + ThemeMotion Controller
 * Supports:
 *  - "default"     -> Default (original layout preserved)
 *  - "minimal-bar" -> Minimal Desktop Bar (dockable: "top" | "bottom")
 *  - "jetaudio"    -> JetAudio Classic (metallic rack deck + VFD LCD)
 */
export class SkinManager {
  constructor(options = {}) {
    this.root = options.root || document.documentElement;
    this.storageKey = options.storageKey || 'vibebeat.skin.v4';
    this.onWindowResizeRequest = options.onWindowResizeRequest || null;

    this.skins = [
      { id: 'default', label: 'Default', width: 920, height: 620 },
      { id: 'minimal-bar', label: 'Minimal Desktop Bar', width: 'screen', height: 46 },
      { id: 'jetaudio', label: 'JetAudio Classic', width: 860, height: 480 }
    ];

    const saved = this._loadState();
    this.currentSkin = saved.skin || 'default';
    this.dockPosition = saved.dockPosition || 'top'; // 'top' | 'bottom'
    this.themeMotion = saved.themeMotion !== undefined ? saved.themeMotion : true;

    this.apply();
  }

  _loadState() {
    try {
      return JSON.parse(localStorage.getItem(this.storageKey) || '{}');
    } catch {
      return {};
    }
  }

  _saveState() {
    try {
      localStorage.setItem(
        this.storageKey,
        JSON.stringify({
          skin: this.currentSkin,
          dockPosition: this.dockPosition,
          themeMotion: this.themeMotion
        })
      );
    } catch {
      // Ignore storage quota errors
    }
  }

  setSkin(skinId) {
    if (!this.skins.some((s) => s.id === skinId)) {
      throw new Error(`Unknown VibeBeat skin: ${skinId}`);
    }
    this.currentSkin = skinId;
    this._saveState();
    this.apply();
  }

  setDockPosition(position) {
    if (position !== 'top' && position !== 'bottom') return;
    this.dockPosition = position;
    this._saveState();
    this.apply();
  }

  toggleDockPosition() {
    this.setDockPosition(this.dockPosition === 'top' ? 'bottom' : 'top');
  }

  setThemeMotion(enabled) {
    this.themeMotion = Boolean(enabled);
    this._saveState();
    this.apply();
  }

  /**
   * Called from audio render loop (0.0 -> 1.0) to drive ThemeMotion glow pulses
   */
  updateAudioEnergy(rms = 0.2, bass = 0.2) {
    if (!this.themeMotion) return;
    this.root.style.setProperty('--vb-energy', Math.min(1, Math.max(0, rms)).toFixed(3));
    this.root.style.setProperty('--vb-bass', Math.min(1, Math.max(0, bass)).toFixed(3));
  }

  apply() {
    this.root.setAttribute('data-skin', this.currentSkin);
    this.root.setAttribute('data-dock', this.dockPosition);
    this.root.setAttribute('data-thememotion', this.themeMotion ? 'on' : 'off');

    const meta = this.skins.find((s) => s.id === this.currentSkin);
    if (typeof this.onWindowResizeRequest === 'function' && meta) {
      this.onWindowResizeRequest({
        skin: this.currentSkin,
        dockPosition: this.dockPosition,
        width: meta.width,
        height: meta.height
      });
    }

    window.dispatchEvent(
      new CustomEvent('vibebeat:skin-changed', {
        detail: {
          skin: this.currentSkin,
          dockPosition: this.dockPosition,
          themeMotion: this.themeMotion
        }
      })
    );
  }
}
