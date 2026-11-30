"""
VibeBeat v4.0.0 — Smooth & Fading Bar Graph Visualizer (PySide6 + NumPy)
Uses an offscreen QPixmap persistence buffer so bars fade smoothly with a
fluorescent-green motion trail rather than snapping abruptly.
"""
import numpy as np

try:
    from PySide6.QtCore import Qt, QTimer, QRectF
    from PySide6.QtGui import QPainter, QColor, QLinearGradient, QPixmap
    from PySide6.QtWidgets import QWidget
except ImportError:
    from PyQt6.QtCore import Qt, QTimer, QRectF
    from PyQt6.QtGui import QPainter, QColor, QLinearGradient, QPixmap
    from PyQt6.QtWidgets import QWidget


class SmoothBarVisualizerWidget(QWidget):
    def __init__(self, parent=None, bar_count: int = 36):
        super().__init__(parent)
        self.bar_count = bar_count
        self.levels = np.zeros(bar_count, dtype=np.float32)
        self.peaks = np.zeros(bar_count, dtype=np.float32)
        self.peak_vel = np.zeros(bar_count, dtype=np.float32)
        self.targets = np.zeros(bar_count, dtype=np.float32)

        self.attack = 0.38
        self.decay = 0.13
        self.gravity = 0.0045
        self._buffer = None

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update)
        self.timer.start(16)  # ~60 FPS

    def push_pcm_samples(self, samples, sample_rate: int = 44100):
        """Accepts raw PCM float/int16 samples (e.g. from miniaudio) and computes smooth FFT bars."""
        arr = np.asarray(samples, dtype=np.float32)
        if arr.ndim > 1:
            arr = arr.mean(axis=1)
        if arr.size < 64:
            return
        window = np.hanning(arr.size)
        spec = np.abs(np.fft.rfft(arr * window))
        spec = np.log1p(spec)
        peak = float(spec.max()) or 1.0
        norm = np.clip(spec / peak, 0.0, 1.0)
        self.set_spectrum(norm)

    def set_spectrum(self, magnitudes):
        """Accepts normalized [0.0 .. 1.0] frequency magnitudes."""
        arr = np.asarray(magnitudes, dtype=np.float32)
        if arr.size == 0:
            return
        usable = max(1, int(arr.size * 0.72))
        indices = np.minimum(usable - 1, ((np.arange(self.bar_count) / self.bar_count) ** 1.3 * usable).astype(int))
        self.targets = np.clip(arr[indices], 0.0, 1.0)

    def paintEvent(self, _event):
        w, h = self.width(), self.height()
        if w <= 0 or h <= 0:
            return

        if self._buffer is None or self._buffer.size() != self.size():
            self._buffer = QPixmap(self.size())
            self._buffer.fill(QColor(6, 12, 9))

        bp = QPainter(self._buffer)
        bp.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Motion-trail persistence fade veil
        bp.fillRect(0, 0, w, h, QColor(6, 12, 9, 62))

        gap = max(2, int(w / (self.bar_count * 4.5)))
        bar_w = max(2.0, (w - gap * (self.bar_count - 1)) / self.bar_count)

        grad = QLinearGradient(0, h, 0, 0)
        grad.setColorAt(0.0, QColor(18, 120, 10, 220))
        grad.setColorAt(0.55, QColor(57, 255, 20, 245))
        grad.setColorAt(1.0, QColor(185, 255, 165, 255))

        for i in range(self.bar_count):
            t = float(self.targets[i])
            cur = float(self.levels[i])
            factor = self.attack if t > cur else self.decay
            cur = cur + (t - cur) * factor
            self.levels[i] = cur

            if cur >= self.peaks[i]:
                self.peaks[i] = cur
                self.peak_vel[i] = 0.0
            else:
                self.peak_vel[i] += self.gravity
                self.peaks[i] = max(0.0, float(self.peaks[i]) - float(self.peak_vel[i]))

            x = i * (bar_w + gap)
            bar_h = max(2.0, cur * (h - 6))
            y = h - bar_h

            bp.setPen(Qt.PenStyle.NoPen)
            bp.setBrush(grad)
            bp.drawRoundedRect(QRectF(x, y, bar_w, bar_h), 2.5, 2.5)

            peak_y = h - max(3.0, float(self.peaks[i]) * (h - 6)) - 2
            bp.setBrush(QColor(195, 255, 180, 235))
            bp.drawRect(QRectF(x, peak_y, bar_w, 2.0))

        bp.end()

        p = QPainter(self)
        p.drawPixmap(0, 0, self._buffer)
        p.end()
