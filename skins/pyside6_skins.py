"""
VibeBeat v4.0.0 — PySide6 Skin Manager + ThemeMotion Engine
Preserves the original v3 themes ("Dark", "Light", "Green on Black") when
"Original (Default)" is active, and adds:
  - "Minimal Desktop Bar" (Top or Bottom edge-docked 54px compact bar)
  - "JetAudio Classic" (Brushed metallic rack + recessed VFD fluorescent LCD)
  - Live ThemeMotion pulse across skins
"""
import math

try:
    from PySide6.QtCore import QObject, QTimer, Signal
    from PySide6.QtWidgets import QApplication
except ImportError:
    from PyQt6.QtCore import QObject, QTimer, pyqtSignal as Signal
    from PyQt6.QtWidgets import QApplication


SKIN_LABELS = {
    "original": "Original (Default)",
    "minimal-top": "Minimal Desktop Bar (Top)",
    "minimal-bottom": "Minimal Desktop Bar (Bottom)",
    "jetaudio": "JetAudio Classic",
}


def build_overlay_skin_qss(skin_id: str, pulse_alpha: float = 0.65) -> str:
    a_main = max(0.30, min(1.0, pulse_alpha))
    a_soft = max(0.12, min(0.45, pulse_alpha * 0.45))
    rgba_border = f"rgba(57, 255, 20, {a_main:.2f})"
    rgba_glow = f"rgba(57, 255, 20, {a_soft:.2f})"

    if skin_id in ("minimal-top", "minimal-bottom"):
        return f"""
QWidget#vibebeat_root {{
    background-color: #0b140e;
    border-top: 2px solid {rgba_border};
    border-bottom: 2px solid {rgba_border};
    color: #d8ffd2;
}}
QLabel {{
    color: #d8ffd2;
}}
QPushButton, QComboBox {{
    background-color: {rgba_glow};
    color: #39FF14;
    border: 1px solid {rgba_border};
    border-radius: 6px;
    padding: 4px 8px;
    font-weight: bold;
}}
QPushButton:hover, QComboBox:hover {{
    background-color: #39FF14;
    color: #08100a;
}}
QSlider::groove:horizontal {{ height: 5px; background: #183020; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: #39FF14; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: #b8ffaa; width: 12px; margin: -4px 0; border-radius: 6px; }}
"""

    if skin_id == "jetaudio":
        return f"""
QWidget#vibebeat_root {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #3b424c, stop:0.18 #252a31, stop:0.85 #1a1e24, stop:1 #111418);
    border: 2px solid #596270;
    border-radius: 10px;
    color: #d8e2ec;
    font-family: 'Tahoma', 'Segoe UI', sans-serif;
}}
QWidget#vfd_panel {{
    background-color: #06120b;
    border: 2px solid {rgba_border};
    border-radius: 8px;
    padding: 4px;
}}
QLabel#vfd_title, QLabel#vfd_artist, QLabel#vfd_album, QLabel#vfd_time {{
    color: #39FF14;
    font-family: 'Consolas', 'Courier New', monospace;
}}
QListWidget {{
    background-color: #10151b;
    color: #9bff82;
    border: 1px solid #49525e;
    border-radius: 8px;
    padding: 4px;
}}
QListWidget::item:selected {{
    background-color: #1b3b24;
    color: #39FF14;
}}
QPushButton, QComboBox {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #5e6775, stop:0.5 #383e47, stop:1 #262b32);
    color: #e8f5e9;
    border: 1px solid #768191;
    border-radius: 6px;
    padding: 4px 9px;
    font-weight: bold;
}}
QPushButton:hover, QComboBox:hover, QPushButton:checked {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #1d3624, stop:1 #102115);
    border: 1px solid {rgba_border};
    color: #39FF14;
}}
QSlider::groove:horizontal {{ height: 6px; background: #14181f; border-radius: 3px; }}
QSlider::sub-page:horizontal {{ background: #39FF14; border-radius: 3px; }}
QSlider::handle:horizontal {{ background: #d0ffca; width: 14px; margin: -5px 0; border-radius: 7px; }}
"""
    return ""


class PySide6SkinManager(QObject):
    skinChanged = Signal(str, bool)

    def __init__(self, main_window, apply_base_theme_fn):
        super().__init__(main_window)
        self.win = main_window
        self.apply_base_theme_fn = apply_base_theme_fn
        self.current_skin = "original"
        self.thememotion = True
        self._original_geo = None
        self._is_playing = False
        self._phase = 0.0

        self._pulse_timer = QTimer(self)
        self._pulse_timer.timeout.connect(self._tick_pulse)
        self._pulse_timer.start(90)

    def set_playback_active(self, playing: bool):
        self._is_playing = bool(playing)
        if not self._is_playing:
            self._apply_qss(0.60)

    def _tick_pulse(self):
        if not self.thememotion or not self._is_playing:
            return
        self._phase = (self._phase + 0.24) % (2.0 * math.pi)
        pulse = 0.62 + 0.36 * math.sin(self._phase)
        self._apply_qss(pulse)

    def _apply_qss(self, pulse: float = 0.65):
        if self.current_skin == "original":
            # Restore original v3 theme completely untouched
            self.apply_base_theme_fn()
            return
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(build_overlay_skin_qss(self.current_skin, pulse))

    def set_skin(self, skin_id: str):
        if skin_id not in SKIN_LABELS:
            skin_id = "original"
        if self._original_geo is None and self.current_skin == "original":
            self._original_geo = self.win.geometry()
        self.current_skin = skin_id
        self.apply()

    def set_thememotion(self, enabled: bool):
        self.thememotion = bool(enabled)
        self._apply_qss(0.68 if self.thememotion else 0.55)
        self.skinChanged.emit(self.current_skin, self.thememotion)

    def apply(self):
        self._apply_qss(0.68 if self.thememotion else 0.55)
        screen = QApplication.primaryScreen().availableGeometry()
        if self.current_skin == "minimal-top":
            bar_h = 56
            self.win.setMinimumHeight(bar_h)
            self.win.setGeometry(screen.left(), screen.top(), screen.width(), bar_h)
        elif self.current_skin == "minimal-bottom":
            bar_h = 56
            self.win.setMinimumHeight(bar_h)
            self.win.setGeometry(screen.left(), screen.bottom() - bar_h + 1, screen.width(), bar_h)
        elif self.current_skin == "jetaudio":
            self.win.setMinimumHeight(520)
            if self._original_geo is not None:
                self.win.resize(max(640, self._original_geo.width()), max(860, self._original_geo.height()))
        else:
            self.win.setMinimumHeight(480)
            if self._original_geo is not None:
                self.win.setGeometry(self._original_geo)
        self.skinChanged.emit(self.current_skin, self.thememotion)
