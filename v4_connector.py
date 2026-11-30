"""
VibeBeat v4.0.0 — One-Call Integration Connector
Attaches all VibeBeat v4.0.0 capabilities to any PySide6 QMainWindow while
preserving the original v3 theme, Dark/Light mode switching, and Bar Graph detachment:
  - Fluorescent Green Multi-State Taskbar & Tray Icons (default/playing/paused/stopped/muted/buffering)
  - PySide6SkinManager (Default Original Theme, Minimal Desktop Bar Top/Bottom, JetAudio Classic + Dark/Light + ThemeMotion)
  - DetachableVisualizerContainer + SmoothBarVisualizerWidget (60 FPS fading FFT bar graph with pop-out window)
  - System Tray background playback & close-to-tray behavior
  - Bottom-right TrackChangePopup toast on every track change
"""
import os
import sys


def resolve_resource_path(rel: str) -> str:
    return os.path.join(getattr(sys, "_MEIPASS", os.path.abspath(".")), rel)


for _sub in ("tray-and-popup", "visualizer", "skins"):
    _p = resolve_resource_path(_sub)
    if _p not in sys.path:
        sys.path.insert(0, _p)

from qt_tray_manager import VibeBeatQtTrayController  # noqa: E402
from smooth_bar_visualizer import DetachableVisualizerContainer  # noqa: E402
from pyside6_skins import PySide6SkinManager  # noqa: E402


class VibeBeatV4Bridge:
    """Unified controller connecting Skins, Dark/Light Mode, Tray, State Icons, Popup, and Detachable Visualizer."""

    def __init__(
        self,
        window,
        callbacks: dict | None = None,
        attach_visualizer_to_layout=None,
        preserve_original_theme: bool = False,
    ):
        self.window = window
        self.callbacks = callbacks or {}

        self.skin_manager = PySide6SkinManager(window, preserve_original_theme=preserve_original_theme)
        self.tray_controller = VibeBeatQtTrayController(window)
        self.visualizer_container = DetachableVisualizerContainer(window, bar_count=36)
        self.visualizer = self.visualizer_container.visualizer

        if attach_visualizer_to_layout is not None:
            attach_visualizer_to_layout.addWidget(self.visualizer_container)

        self.tray_controller.commandTriggered.connect(self._on_command)
        self.skin_manager.skinChanged.connect(self._on_skin_or_mode_changed)
        self.skin_manager.apply()

    def _on_skin_or_mode_changed(self, skin_id: str, dock: str, thememotion: bool, color_mode: str):
        self.visualizer_container.set_color_mode(color_mode)
        self.tray_controller.sync_skin_state(skin_id, dock, thememotion, color_mode)

    def _on_command(self, cmd: str, payload):
        if cmd == "set-skin":
            if isinstance(payload, tuple):
                self.skin_manager.set_skin(payload[0], payload[1])
            else:
                self.skin_manager.set_skin(payload)
            return
        if cmd == "set-color-mode":
            self.skin_manager.set_color_mode(str(payload))
            return
        if cmd == "toggle-thememotion":
            self.skin_manager.set_thememotion(bool(payload))
            return
        if cmd == "toggle-detach-visualizer":
            self.visualizer_container.toggle_detach()
            return

        fn = self.callbacks.get(cmd)
        if callable(fn):
            fn()

    def set_playback_state(self, state: str):
        """state in {'default', 'playing', 'paused', 'stopped', 'muted', 'buffering'}"""
        self.tray_controller.set_state(state)
        self.skin_manager.set_playback_active(state == "playing")
        if state in ("paused", "stopped", "default"):
            self.visualizer_container.clear()

    def notify_track_changed(self, title: str, artist: str = "VibeBeat"):
        self.tray_controller.on_new_track(title, artist)

    def push_audio_pcm(self, samples, sample_rate: int = 44100):
        self.visualizer_container.push_pcm_samples(samples, sample_rate=sample_rate)


def attach_v4_features(
    window,
    callbacks: dict | None = None,
    attach_visualizer_to_layout=None,
    preserve_original_theme: bool = False,
) -> VibeBeatV4Bridge:
    """Attach v4.0.0 bridge and enable close-to-tray background playback."""
    bridge = VibeBeatV4Bridge(
        window,
        callbacks=callbacks,
        attach_visualizer_to_layout=attach_visualizer_to_layout,
        preserve_original_theme=preserve_original_theme,
    )
    window.v4 = bridge

    orig_close = getattr(window, "closeEvent", None)

    def _close_to_tray(event):
        if bridge.tray_controller.tray.isSystemTrayAvailable():
            event.ignore()
            window.hide()
        elif callable(orig_close):
            orig_close(event)

    window.closeEvent = _close_to_tray
    return bridge
