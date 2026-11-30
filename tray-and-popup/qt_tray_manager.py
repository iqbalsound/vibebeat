"""
VibeBeat v4.0.0 — PySide6 (with PyQt6 fallback) System Tray, Taskbar State Icons & Track Popup
"""
import os
import sys

try:
    from PySide6.QtCore import Qt, QTimer, Signal, QObject
    from PySide6.QtGui import QIcon, QAction, QActionGroup
    from PySide6.QtWidgets import (
        QSystemTrayIcon, QMenu, QWidget, QHBoxLayout, QVBoxLayout,
        QLabel, QPushButton, QApplication
    )
except ImportError:
    from PyQt6.QtCore import Qt, QTimer, pyqtSignal as Signal, QObject
    from PyQt6.QtGui import QIcon, QAction, QActionGroup
    from PyQt6.QtWidgets import (
        QSystemTrayIcon, QMenu, QWidget, QHBoxLayout, QVBoxLayout,
        QLabel, QPushButton, QApplication
    )


def resolve_resource_path(relative_path: str) -> str:
    """Works both in development and inside PyInstaller --onefile bundles."""
    base_path = getattr(sys, "_MEIPASS", os.path.abspath("."))
    return os.path.join(base_path, relative_path)


class TrackChangePopup(QWidget):
    """Frameless fluorescent-green popup toast triggered whenever a new track starts."""
    commandTriggered = Signal(str)

    def __init__(self, icons_dir: str):
        super().__init__(
            None,
            Qt.WindowType.ToolTip
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(368, 112)

        container = QWidget(self)
        container.setGeometry(4, 4, 360, 104)
        container.setStyleSheet("""
            QWidget {
                background-color: #0b140e;
                border: 1.5px solid #39FF14;
                border-radius: 10px;
                color: #e9ffe6;
                font-family: 'Segoe UI', sans-serif;
            }
            QPushButton {
                background-color: rgba(57, 255, 20, 0.16);
                border: 1px solid #39FF14;
                border-radius: 4px;
                color: #39FF14;
                padding: 3px 9px;
                font-size: 11px;
            }
            QPushButton:hover {
                background-color: #39FF14;
                color: #08100a;
                font-weight: bold;
            }
        """)

        layout = QHBoxLayout(container)
        self.icon_label = QLabel()
        icon_file = os.path.join(icons_dir, "png", "64x64", "vibebeat-playing.png")
        if os.path.exists(icon_file):
            self.icon_label.setPixmap(QIcon(icon_file).pixmap(54, 54))
        layout.addWidget(self.icon_label)

        right = QVBoxLayout()
        header = QLabel("NOW PLAYING • VIBEBEAT")
        header.setStyleSheet("color: #39FF14; font-size: 10px; font-weight: bold; border: none;")
        self.title_lbl = QLabel("Track Title")
        self.title_lbl.setStyleSheet("color: #ffffff; font-size: 13px; font-weight: bold; border: none;")
        self.artist_lbl = QLabel("Artist")
        self.artist_lbl.setStyleSheet("color: #9be892; font-size: 11px; border: none;")

        btn_row = QHBoxLayout()
        for label, cmd in [("⏮ Prev", "prev-track"), ("⏯ Play/Pause", "toggle-play"), ("⏭ Next", "next-track")]:
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, c=cmd: self.commandTriggered.emit(c))
            btn_row.addWidget(b)

        right.addWidget(header)
        right.addWidget(self.title_lbl)
        right.addWidget(self.artist_lbl)
        right.addLayout(btn_row)
        layout.addLayout(right)

        self.hide_timer = QTimer(self)
        self.hide_timer.setSingleShot(True)
        self.hide_timer.timeout.connect(self.hide)

    def show_track(self, title: str, artist: str = "VibeBeat"):
        self.title_lbl.setText(title)
        self.artist_lbl.setText(artist)
        screen_geo = QApplication.primaryScreen().availableGeometry()
        self.move(screen_geo.right() - self.width() - 16, screen_geo.bottom() - self.height() - 16)
        self.show()
        self.hide_timer.start(4500)


class VibeBeatQtTrayController(QObject):
    """Manages System Tray drop, background playback controls, and dynamic state icons."""
    commandTriggered = Signal(str, object)

    def __init__(self, main_window, icons_dir: str | None = None):
        super().__init__(main_window)
        self.main_window = main_window
        self.icons_dir = icons_dir or resolve_resource_path("icons")
        self.state = "default"

        if os.name == "nt":
            try:
                import ctypes
                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("iqbalsound.vibebeat.v4")
            except Exception:
                pass

        self.tray = QSystemTrayIcon(self._state_icon("default"), main_window)
        self.tray.setToolTip("VibeBeat v4.0.0 — Ready")
        self.tray.activated.connect(self._on_tray_activated)

        self.popup = TrackChangePopup(self.icons_dir)
        self.popup.commandTriggered.connect(lambda cmd: self.commandTriggered.emit(cmd, None))

        self._build_menu()
        self.tray.show()
        self.set_state("default")

    def _state_icon(self, state: str) -> QIcon:
        ico = os.path.join(self.icons_dir, "ico", f"vibebeat-{state}.ico")
        png = os.path.join(self.icons_dir, "png", "256x256", f"vibebeat-{state}.png")
        return QIcon(ico if os.name == "nt" and os.path.exists(ico) else png)

    def set_state(self, state: str):
        self.state = state
        icon = self._state_icon(state)
        self.tray.setIcon(icon)
        self.main_window.setWindowIcon(icon)
        app = QApplication.instance()
        if app is not None:
            app.setWindowIcon(icon)

    def on_new_track(self, title: str, artist: str = "VibeBeat"):
        self.tray.setToolTip(f"VibeBeat [{self.state.upper()}] — {title}")
        self.popup.show_track(title, artist)

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            if self.main_window.isVisible():
                self.main_window.hide()
            else:
                self.main_window.showNormal()
                self.main_window.activateWindow()

    def _build_menu(self):
        menu = QMenu()
        for text, cmd in [
            ("Play / Pause", "toggle-play"),
            ("Previous Track", "prev-track"),
            ("Next Track", "next-track"),
            ("Stop", "stop"),
            ("Mute / Unmute", "toggle-mute"),
        ]:
            act = QAction(text, menu)
            act.triggered.connect(lambda _=False, c=cmd: self.commandTriggered.emit(c, None))
            menu.addAction(act)

        menu.addSeparator()
        skin_menu = menu.addMenu("Skins")
        group = QActionGroup(skin_menu)
        for label, payload in [
            ("Default", "default"),
            ("Minimal Desktop Bar (Top)", ("minimal-bar", "top")),
            ("Minimal Desktop Bar (Bottom)", ("minimal-bar", "bottom")),
            ("JetAudio Classic", "jetaudio"),
        ]:
            s_act = QAction(label, skin_menu, checkable=True)
            if payload == "default":
                s_act.setChecked(True)
            s_act.triggered.connect(lambda _=False, p=payload: self.commandTriggered.emit("set-skin", p))
            group.addAction(s_act)
            skin_menu.addAction(s_act)

        menu.addSeparator()
        show_act = QAction("Show VibeBeat", menu)
        show_act.triggered.connect(lambda: (self.main_window.showNormal(), self.main_window.activateWindow()))
        menu.addAction(show_act)

        quit_act = QAction("Quit VibeBeat", menu)
        quit_act.triggered.connect(QApplication.instance().quit)
        menu.addAction(quit_act)

        self.tray.setContextMenu(menu)
