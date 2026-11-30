"""
VibeBeat v4.0.0 — PySide6 (with PyQt6 fallback) System Tray, Taskbar State Icons & Track Popup
"""
import os
import sys

try:
    from PySide6.QtCore import Qt, QTimer, Signal, QObject
    from PySide6.QtGui import QIcon, QAction, QActionGroup, QPixmap
    from PySide6.QtWidgets import (
        QSystemTrayIcon, QMenu, QWidget, QHBoxLayout, QVBoxLayout,
        QLabel, QPushButton, QApplication
    )
except ImportError:
    from PyQt6.QtCore import Qt, QTimer, pyqtSignal as Signal, QObject
    from PyQt6.QtGui import QIcon, QAction, QActionGroup, QPixmap
    from PyQt6.QtWidgets import (
        QSystemTrayIcon, QMenu, QWidget, QHBoxLayout, QVBoxLayout,
        QLabel, QPushButton, QApplication
    )


def resolve_resource_path(relative_path: str) -> str:
    base_path = getattr(sys, "_MEIPASS", os.path.abspath("."))
    return os.path.join(base_path, relative_path)


class TrackChangePopup(QWidget):
    """Frameless fluorescent-green popup toast triggered whenever a new track starts."""
    commandTriggered = Signal(str)

    def __init__(self, icons_dir: str):
        super().__init__(
            None,
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFixedSize(382, 116)
        self.icons_dir = icons_dir

        container = QWidget(self)
        container.setGeometry(4, 4, 374, 108)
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
        self.icon_label.setFixedSize(56, 56)
        self._set_default_art()
        layout.addWidget(self.icon_label)

        right = QVBoxLayout()
        header = QLabel("NOW PLAYING • VIBEBEAT v4.0.0")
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

    def _set_default_art(self):
        icon_file = os.path.join(self.icons_dir, "png", "64x64", "vibebeat-playing.png")
        if os.path.exists(icon_file):
            self.icon_label.setPixmap(QIcon(icon_file).pixmap(54, 54))

    def show_track(self, title: str, artist: str = "", art_pixmap: QPixmap | None = None):
        self.title_lbl.setText(title[:40] + ("…" if len(title) > 40 else ""))
        sub = artist.strip() if artist and artist.strip() else "VibeBeat Audio"
        self.artist_lbl.setText(sub[:46] + ("…" if len(sub) > 46 else ""))
        if art_pixmap is not None and not art_pixmap.isNull():
            self.icon_label.setPixmap(
                art_pixmap.scaled(54, 54, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
            )
        else:
            self._set_default_art()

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
        self._skin_actions = {}
        self._theme_actions = {}
        self._motion_action = None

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
        if os.name == "nt" and os.path.exists(ico):
            return QIcon(ico)
        if os.path.exists(png):
            return QIcon(png)
        fallback = resolve_resource_path("icon.png")
        return QIcon(fallback)

    def set_state(self, state: str):
        self.state = state
        icon = self._state_icon(state)
        self.tray.setIcon(icon)
        self.main_window.setWindowIcon(icon)
        app = QApplication.instance()
        if app is not None:
            app.setWindowIcon(icon)

    def sync_menu_state(self, skin_id: str, thememotion: bool, theme_name: str):
        s_act = self._skin_actions.get(skin_id)
        if s_act is not None:
            s_act.setChecked(True)
        t_act = self._theme_actions.get(theme_name)
        if t_act is not None:
            t_act.setChecked(True)
        if self._motion_action is not None:
            self._motion_action.setChecked(bool(thememotion))

    def on_new_track(self, title: str, artist: str = "", art_pixmap: QPixmap | None = None):
        label = f"{artist} - {title}" if artist else title
        self.tray.setToolTip(f"VibeBeat [{self.state.upper()}] — {label}")
        self.popup.show_track(title, artist, art_pixmap)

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
        theme_menu = menu.addMenu("Theme")
        t_group = QActionGroup(theme_menu)
        for t_name in ("Light", "Dark", "Green on Black"):
            t_act = QAction(t_name, theme_menu, checkable=True)
            if t_name == "Dark":
                t_act.setChecked(True)
            t_act.triggered.connect(lambda _=False, tn=t_name: self.commandTriggered.emit("set-theme", tn))
            t_group.addAction(t_act)
            theme_menu.addAction(t_act)
            self._theme_actions[t_name] = t_act

        skin_menu = menu.addMenu("Skins")
        s_group = QActionGroup(skin_menu)
        for label, sid in [
            ("Original (Default)", "original"),
            ("Minimal Desktop Bar (Top)", "minimal-top"),
            ("Minimal Desktop Bar (Bottom)", "minimal-bottom"),
            ("JetAudio Classic", "jetaudio"),
        ]:
            s_act = QAction(label, skin_menu, checkable=True)
            if sid == "original":
                s_act.setChecked(True)
            s_act.triggered.connect(lambda _=False, p=sid: self.commandTriggered.emit("set-skin", p))
            s_group.addAction(s_act)
            skin_menu.addAction(s_act)
            self._skin_actions[sid] = s_act

        skin_menu.addSeparator()
        self._motion_action = QAction("ThemeMotion Pulse", skin_menu, checkable=True)
        self._motion_action.setChecked(True)
        self._motion_action.triggered.connect(
            lambda checked: self.commandTriggered.emit("toggle-thememotion", checked)
        )
        skin_menu.addAction(self._motion_action)

        detach_act = QAction("Detach / Attach Bars", menu)
        detach_act.triggered.connect(lambda: self.commandTriggered.emit("toggle-detach-bars", None))
        menu.addAction(detach_act)

        menu.addSeparator()
        show_act = QAction("Show VibeBeat", menu)
        show_act.triggered.connect(lambda: (self.main_window.showNormal(), self.main_window.activateWindow()))
        menu.addAction(show_act)

        quit_act = QAction("Quit VibeBeat", menu)
        quit_act.triggered.connect(lambda: self.commandTriggered.emit("quit-app", None))
        menu.addAction(quit_act)

        self.tray.setContextMenu(menu)
