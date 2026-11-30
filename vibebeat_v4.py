"""
VibeBeat v4.0.0 — Complete Connected Desktop Audio Player (PySide6 + miniaudio + mutagen)
All v4.0.0 features integrated alongside restored v3 features:
  1. Original VibeBeat Theme preserved as default + Dark Mode / Light Mode toggle
  2. Detachable Bar Graph Visualizer (pop-out floating window + Dock Back button / double-click)
  3. Fluorescent green multi-state taskbar & system tray icons (default, playing, paused, stopped, muted, buffering)
  4. Skin Engine: Default (Original), Minimal Desktop Bar (Top & Bottom docked), and JetAudio Classic + ThemeMotion pulse
  5. Smooth & fading 60 FPS FFT bar visualizer driven by live miniaudio PCM chunks
  6. Background playback when closed to system tray + tray controls + bottom-right NOW PLAYING popup toast
"""
import array
import os
import sys
import threading
import numpy as np

from PySide6.QtCore import Qt, QTimer, Signal, QObject
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QSlider, QListWidget, QFileDialog, QComboBox, QCheckBox, QFrame
)

try:
    import miniaudio
except ImportError:
    miniaudio = None

try:
    from mutagen import File as MutagenFile
except ImportError:
    MutagenFile = None

from v4_connector import attach_v4_features

SUPPORTED_EXTS = (".mp3", ".flac", ".wav", ".ogg", ".m4a", ".aac", ".opus", ".wma")


class AudioEngineSignals(QObject):
    pcmReady = Signal(object, int)
    trackFinished = Signal()
    positionUpdated = Signal(float, float)
    stateChanged = Signal(str)


class MiniaudioPlayerEngine:
    """Threaded miniaudio playback engine with live PCM tap for SmoothBarVisualizerWidget."""

    def __init__(self):
        self.signals = AudioEngineSignals()
        self.device = None
        self.is_playing = False
        self.is_paused = False
        self.is_muted = False
        self.volume = 0.85
        self.current_path = None
        self.duration = 0.0
        self.elapsed = 0.0
        self._stop_flag = threading.Event()
        self._lock = threading.Lock()

    def load_and_play(self, filepath: str, start_sec: float = 0.0):
        self.stop(emit_state=False)
        self.current_path = filepath
        self.signals.stateChanged.emit("buffering")

        if miniaudio is None:
            self.signals.stateChanged.emit("stopped")
            return

        try:
            info = miniaudio.get_file_info(filepath)
            self.duration = float(info.duration or 0.0)
            sample_rate = int(info.sample_rate or 44100)
            nchannels = int(info.nchannels or 2)
        except Exception:
            self.duration = 0.0
            sample_rate = 44100
            nchannels = 2

        self._stop_flag.clear()
        self.is_playing = True
        self.is_paused = False
        self.elapsed = start_sec

        def _stream_generator():
            seek_frame = int(start_sec * sample_rate)
            stream = miniaudio.stream_file(
                filepath,
                output_format=miniaudio.SampleFormat.SIGNED16,
                nchannels=nchannels,
                sample_rate=sample_rate,
                seek_frame=seek_frame,
            )
            next(stream)
            required_frames = yield b""
            while not self._stop_flag.is_set():
                if self.is_paused:
                    silence = array.array("h", [0] * (required_frames * nchannels))
                    required_frames = yield silence
                    continue

                try:
                    chunk = stream.send(required_frames)
                except StopIteration:
                    self.is_playing = False
                    self.signals.trackFinished.emit()
                    return

                samples = np.frombuffer(chunk, dtype=np.int16).astype(np.float32)
                gain = 0.0 if self.is_muted else self.volume
                scaled = np.clip(samples * gain, -32768.0, 32767.0).astype(np.int16)

                if samples.size >= 64:
                    self.signals.pcmReady.emit(samples.copy(), sample_rate)

                self.elapsed += (len(samples) / max(1, nchannels)) / float(sample_rate)
                self.signals.positionUpdated.emit(self.elapsed, self.duration)
                required_frames = yield scaled.tobytes()

        with self._lock:
            self.device = miniaudio.PlaybackDevice(
                output_format=miniaudio.SampleFormat.SIGNED16,
                nchannels=nchannels,
                sample_rate=sample_rate,
            )
            gen = _stream_generator()
            next(gen)
            self.device.start(gen)

        self.signals.stateChanged.emit("muted" if self.is_muted else "playing")

    def toggle_pause(self):
        if not self.is_playing:
            return
        self.is_paused = not self.is_paused
        if self.is_paused:
            self.signals.stateChanged.emit("paused")
        else:
            self.signals.stateChanged.emit("muted" if self.is_muted else "playing")

    def stop(self, emit_state: bool = True):
        self._stop_flag.set()
        with self._lock:
            if self.device is not None:
                try:
                    self.device.close()
                except Exception:
                    pass
                self.device = None
        self.is_playing = False
        self.is_paused = False
        self.elapsed = 0.0
        if emit_state:
            self.signals.stateChanged.emit("stopped")

    def toggle_mute(self):
        self.is_muted = not self.is_muted
        if self.is_playing and not self.is_paused:
            self.signals.stateChanged.emit("muted" if self.is_muted else "playing")
        return self.is_muted

    def set_volume(self, value_0_to_100: int):
        self.volume = max(0.0, min(1.0, value_0_to_100 / 100.0))


def read_track_metadata(filepath: str) -> tuple[str, str]:
    title = os.path.splitext(os.path.basename(filepath))[0]
    artist = "VibeBeat Audio"
    if MutagenFile is not None:
        try:
            audio = MutagenFile(filepath, easy=True)
            if audio:
                t = audio.get("title")
                a = audio.get("artist")
                if t:
                    title = str(t[0])
                if a:
                    artist = str(a[0])
        except Exception:
            pass
    return title, artist


def format_time(seconds: float) -> str:
    s = max(0, int(seconds))
    return f"{s // 60:02d}:{s % 60:02d}"


class VibeBeatMainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("VibeBeat v4.0.0")
        self.resize(860, 540)

        self.playlist: list[str] = []
        self.current_index = -1
        self.engine = MiniaudioPlayerEngine()

        self._build_ui()

        # Connect all v4.0.0 features (Tray, Multi-State Icons, Skins, Dark/Light Mode, Detachable Visualizer, Popup)
        self.v4 = attach_v4_features(
            self,
            callbacks={
                "toggle-play": self.on_play_pause,
                "prev-track": self.on_prev,
                "next-track": self.on_next,
                "stop": self.on_stop,
                "toggle-mute": self.on_mute,
            },
            attach_visualizer_to_layout=self.visualizer_slot,
            preserve_original_theme=False,
        )
        self.v4.skin_manager.skinChanged.connect(self._on_skin_changed)
        self._sync_toolbar_controls(
            self.v4.skin_manager.current_skin,
            self.v4.skin_manager.dock_position,
            self.v4.skin_manager.thememotion,
            self.v4.skin_manager.color_mode,
        )

        # Connect Audio Engine signals to Visualizer, State Icons, and Playlist auto-advance
        self.engine.signals.pcmReady.connect(self.v4.push_audio_pcm)
        self.engine.signals.stateChanged.connect(self.v4.set_playback_state)
        self.engine.signals.positionUpdated.connect(self._on_position_updated)
        self.engine.signals.trackFinished.connect(self._on_track_finished_threadsafe)

    def _build_ui(self):
        root = QWidget(self)
        root.setObjectName("vibebeat_root")
        self.setCentralWidget(root)

        main_layout = QVBoxLayout(root)
        main_layout.setContentsMargins(12, 10, 12, 10)
        main_layout.setSpacing(8)

        # Top Bar: Track Display + Dark/Light Mode Button + Skin Switcher + ThemeMotion Toggle
        top_row = QHBoxLayout()
        self.vfd_frame = QFrame()
        self.vfd_frame.setObjectName("vfd_panel")
        vfd_layout = QHBoxLayout(self.vfd_frame)
        vfd_layout.setContentsMargins(10, 6, 10, 6)

        self.track_label = QLabel("VIBEBEAT v4.0.0 • READY")
        self.track_label.setObjectName("vfd_display")
        self.track_label.setStyleSheet("font-weight: bold; font-size: 13px; border: none;")
        self.time_label = QLabel("00:00 / 00:00")
        self.time_label.setObjectName("vfd_display")
        self.time_label.setStyleSheet("font-size: 12px; border: none;")

        vfd_layout.addWidget(self.track_label, 1)
        vfd_layout.addWidget(self.time_label)
        top_row.addWidget(self.vfd_frame, 1)

        self.mode_btn = QPushButton("🌙 Dark Mode")
        self.mode_btn.setToolTip("Switch between Dark Mode and Light Mode")
        self.mode_btn.clicked.connect(lambda: self.v4.skin_manager.toggle_color_mode())
        top_row.addWidget(self.mode_btn)

        self.skin_combo = QComboBox()
        self.skin_combo.addItem("Skin: Default (Original)", "default")
        self.skin_combo.addItem("Skin: Minimal Bar (Top)", ("minimal-bar", "top"))
        self.skin_combo.addItem("Skin: Minimal Bar (Bottom)", ("minimal-bar", "bottom"))
        self.skin_combo.addItem("Skin: JetAudio Classic", "jetaudio")
        self.skin_combo.currentIndexChanged.connect(self._on_skin_combo_changed)
        top_row.addWidget(self.skin_combo)

        self.motion_chk = QCheckBox("ThemeMotion")
        self.motion_chk.setChecked(True)
        self.motion_chk.toggled.connect(lambda checked: self.v4.skin_manager.set_thememotion(checked))
        top_row.addWidget(self.motion_chk)

        main_layout.addLayout(top_row)

        # Detachable Visualizer Slot (DetachableVisualizerContainer attaches here)
        self.visualizer_slot = QVBoxLayout()
        main_layout.addLayout(self.visualizer_slot)

        # Seek Slider
        self.seek_slider = QSlider(Qt.Orientation.Horizontal)
        self.seek_slider.setRange(0, 1000)
        self.seek_slider.sliderReleased.connect(self._on_seek_released)
        main_layout.addWidget(self.seek_slider)

        # Transport Controls
        controls = QHBoxLayout()
        self.btn_open = QPushButton("📂 Add Files")
        self.btn_folder = QPushButton("📁 Add Folder")
        self.btn_prev = QPushButton("⏮ Prev")
        self.btn_play = QPushButton("⏯ Play / Pause")
        self.btn_stop = QPushButton("⏹ Stop")
        self.btn_next = QPushButton("⏭ Next")
        self.btn_mute = QPushButton("🔊 Mute")

        self.btn_open.clicked.connect(self.add_files)
        self.btn_folder.clicked.connect(self.add_folder)
        self.btn_prev.clicked.connect(self.on_prev)
        self.btn_play.clicked.connect(self.on_play_pause)
        self.btn_stop.clicked.connect(self.on_stop)
        self.btn_next.clicked.connect(self.on_next)
        self.btn_mute.clicked.connect(self.on_mute)

        for w in (self.btn_open, self.btn_folder, self.btn_prev, self.btn_play, self.btn_stop, self.btn_next, self.btn_mute):
            controls.addWidget(w)

        self.vol_slider = QSlider(Qt.Orientation.Horizontal)
        self.vol_slider.setRange(0, 100)
        self.vol_slider.setValue(85)
        self.vol_slider.setFixedWidth(96)
        self.vol_slider.valueChanged.connect(self.engine.set_volume)
        controls.addWidget(self.vol_slider)

        main_layout.addLayout(controls)

        # Playlist Widget (auto-hidden when in Minimal Desktop Bar mode)
        self.playlist_widget = QListWidget()
        self.playlist_widget.itemDoubleClicked.connect(self._on_playlist_double_click)
        main_layout.addWidget(self.playlist_widget, 1)

    def _on_skin_combo_changed(self, idx: int):
        data = self.skin_combo.itemData(idx)
        if isinstance(data, tuple):
            self.v4.skin_manager.set_skin(data[0], data[1])
        else:
            self.v4.skin_manager.set_skin(data)

    def _sync_toolbar_controls(self, skin_id: str, dock: str, thememotion: bool, color_mode: str):
        target_data = (skin_id, dock) if skin_id == "minimal-bar" else skin_id
        self.skin_combo.blockSignals(True)
        for i in range(self.skin_combo.count()):
            if self.skin_combo.itemData(i) == target_data:
                self.skin_combo.setCurrentIndex(i)
                break
        self.skin_combo.blockSignals(False)

        self.mode_btn.setText("☀️ Light Mode" if color_mode == "light" else "🌙 Dark Mode")

        self.motion_chk.blockSignals(True)
        self.motion_chk.setChecked(thememotion)
        self.motion_chk.blockSignals(False)

    def _on_skin_changed(self, skin_id: str, dock: str, thememotion: bool, color_mode: str):
        is_bar = skin_id == "minimal-bar"
        self.playlist_widget.setVisible(not is_bar)
        self.seek_slider.setVisible(not is_bar)
        if not self.v4.visualizer_container.is_detached:
            self.v4.visualizer_container.setVisible(not is_bar)
        self._sync_toolbar_controls(skin_id, dock, thememotion, color_mode)

    def add_files(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, "Select Audio Files", "", "Audio Files (*.mp3 *.flac *.wav *.ogg *.m4a *.aac *.opus *.wma)"
        )
        for f in files:
            self._append_track(f)
        if self.current_index == -1 and self.playlist:
            self.play_index(0)

    def add_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Music Folder")
        if not folder:
            return
        for root_dir, _, fnames in os.walk(folder):
            for fn in sorted(fnames):
                if fn.lower().endswith(SUPPORTED_EXTS):
                    self._append_track(os.path.join(root_dir, fn))
        if self.current_index == -1 and self.playlist:
            self.play_index(0)

    def _append_track(self, path: str):
        self.playlist.append(path)
        title, artist = read_track_metadata(path)
        self.playlist_widget.addItem(f"{title} — {artist}")

    def play_index(self, idx: int):
        if not (0 <= idx < len(self.playlist)):
            return
        self.current_index = idx
        self.playlist_widget.setCurrentRow(idx)
        path = self.playlist[idx]
        title, artist = read_track_metadata(path)
        self.track_label.setText(f"{title} — {artist}")
        self.engine.load_and_play(path)
        self.v4.notify_track_changed(title, artist)

    def _on_playlist_double_click(self):
        self.play_index(self.playlist_widget.currentRow())

    def on_play_pause(self):
        if not self.engine.is_playing and self.playlist:
            self.play_index(max(0, self.current_index))
        else:
            self.engine.toggle_pause()

    def on_stop(self):
        self.engine.stop(emit_state=True)
        self.seek_slider.setValue(0)
        self.time_label.setText("00:00 / 00:00")

    def on_next(self):
        if not self.playlist:
            return
        self.play_index((self.current_index + 1) % len(self.playlist))

    def on_prev(self):
        if not self.playlist:
            return
        self.play_index((self.current_index - 1) % len(self.playlist))

    def on_mute(self):
        muted = self.engine.toggle_mute()
        self.btn_mute.setText("🔇 Muted" if muted else "🔊 Mute")

    def _on_position_updated(self, elapsed: float, duration: float):
        if not self.seek_slider.isSliderDown() and duration > 0:
            self.seek_slider.setValue(int((elapsed / duration) * 1000))
        self.time_label.setText(f"{format_time(elapsed)} / {format_time(duration)}")

    def _on_seek_released(self):
        if self.engine.current_path and self.engine.duration > 0:
            target_sec = (self.seek_slider.value() / 1000.0) * self.engine.duration
            self.engine.load_and_play(self.engine.current_path, start_sec=target_sec)

    def _on_track_finished_threadsafe(self):
        QTimer.singleShot(50, self.on_next)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("VibeBeat")
    app.setApplicationVersion("4.0.0")
    app.setQuitOnLastWindowClosed(False)

    win = VibeBeatMainWindow()
    win.show()

    if len(sys.argv) > 1:
        for arg in sys.argv[1:]:
            if os.path.isfile(arg):
                win._append_track(arg)
        if win.playlist:
            win.play_index(0)

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
