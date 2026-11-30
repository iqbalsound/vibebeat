"""
VibeBeat v4.0.0 — PySide6 Skin Manager + ThemeMotion QSS Engine
Provides:
  1. "Default"             -> Preserves original layout with fluorescent green accents
  2. "Minimal Desktop Bar" -> Top or Bottom edge-docked 46px compact bar
  3. "JetAudio Classic"    -> Brushed metallic rack + recessed VFD fluorescent LCD
  + ThemeMotion pulse timer across all skins
"""
try:
    from PySide6.QtCore import QObject, QTimer, Signal, QSettings
    from PySide6.QtWidgets import QApplication
except ImportError:
    from PyQt6.QtCore import QObject, QTimer, pyqtSignal as Signal, QSettings
    from PyQt6.QtWidgets import QApplication


THEMEMOTION_BASE = """
QPushButton {
    border-radius: 5px;
    padding: 5px 10px;
}
QPushButton:hover {
    border: 1px solid #39FF14;
}
QPushButton:pressed {
    background-color: #16331d;
}
"""

SKINS_QSS = {
    "default": THEMEMOTION_BASE + """
        QMainWindow, QWidget#vibebeat_root {
            border: 1.5px solid rgba(57, 255, 20, 0.45);
            border-radius: 10px;
        }
    """,
    "minimal-bar": THEMEMOTION_BASE + """
        QMainWindow, QWidget#vibebeat_root {
            background-color: #0b140e;
            border-top: 1.5px solid #39FF14;
            border-bottom: 1.5px solid #39FF14;
            color: #9bff82;
        }
        QPushButton {
            background-color: rgba(57, 255, 20, 0.14);
            border: 1px solid rgba(57, 255, 20, 0.45);
            color: #39FF14;
            font-weight: bold;
        }
    """,
    "jetaudio": THEMEMOTION_BASE + """
        QMainWindow, QWidget#vibebeat_root {
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 #3b424c, stop:0.18 #252a31, stop:0.85 #1a1e24, stop:1 #111418);
            border: 2px solid #596270;
            border-radius: 8px;
            color: #d8e2ec;
            font-family: 'Tahoma', 'Segoe UI', sans-serif;
        }
        QLabel#vfd_display, QFrame#vfd_panel {
            background-color: #06120b;
            border: 2px inset #12161b;
            border-radius: 5px;
            color: #39FF14;
            font-family: 'Consolas', 'Courier New', monospace;
        }
        QPushButton {
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 #5e6775, stop:0.5 #383e47, stop:1 #262b32);
            border: 1px solid #768191;
            color: #e8f5e9;
            font-weight: bold;
        }
        QPushButton:checked, QPushButton:hover {
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 #1d3624, stop:1 #102115);
            border: 1px solid #39FF14;
            color: #39FF14;
        }
    """
}


class PySide6SkinManager(QObject):
    skinChanged = Signal(str, str, bool)

    def __init__(self, main_window):
        super().__init__(main_window)
        self.win = main_window
        self.settings = QSettings("iqbalsound", "VibeBeatV4")
        self.current_skin = self.settings.value("skin", "default")
        self.dock_position = self.settings.value("dock", "top")
        self.thememotion = self.settings.value("thememotion", True, type=bool)
        self._default_geo = None

    def set_skin(self, skin_id: str, dock: str | None = None):
        if skin_id not in SKINS_QSS:
            return
        if self._default_geo is None and self.current_skin == "default":
            self._default_geo = self.win.geometry()

        self.current_skin = skin_id
        if dock in ("top", "bottom"):
            self.dock_position = dock

        self.settings.setValue("skin", self.current_skin)
        self.settings.setValue("dock", self.dock_position)
        self.apply()

    def set_thememotion(self, enabled: bool):
        self.thememotion = bool(enabled)
        self.settings.setValue("thememotion", self.thememotion)
        self.apply()

    def apply(self):
        self.win.setStyleSheet(SKINS_QSS[self.current_skin])
        screen = QApplication.primaryScreen().availableGeometry()

        if self.current_skin == "minimal-bar":
            bar_h = 46
            y = screen.top() if self.dock_position == "top" else (screen.bottom() - bar_h + 1)
            self.win.setGeometry(screen.left(), y, screen.width(), bar_h)
        elif self.current_skin == "jetaudio":
            self.win.resize(860, 480)
        elif self._default_geo is not None:
            self.win.setGeometry(self._default_geo)

        self.skinChanged.emit(self.current_skin, self.dock_position, self.thememotion)
