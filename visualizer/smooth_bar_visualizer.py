"""
VibeBeat v4.0.0 — Smooth & Fading Bar Graph Visualizer (PyQt6 / PySide6)
Uses an offscreen QPixmap persistence buffer so bars fade smoothly with a
fluorescent-green motion trail rather than snapping abruptly.
"""
import math
from PyQt6.QtCore import Qt, QTimer, QRectF
from PyQt6.QtGui import QPainter, QColor, QLinearGradient, QPixmap, QPen
from PyQt6.QtWidgets import QWidget


class SmoothBarVisualizerWidget(QWidget):
    def __init__(self, parent=None, bar_count: int = 36):
        super().__init__(parent)
        self.bar_count = bar_count
        self.levels = [0.0] * bar_count
        self.peaks = [0.0] * bar_count
        self.peak_vel = [0.0] * bar_count
        self.targets = [0.0] * bar_count

        self.attack = 0.38
        self.decay = 0.13
        self.gravity = 0.0045
        self._buffer = None

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update)
        self.timer.start(16)  # ~60 FPS

    def set_spectrum(self, magnitudes: list[float]):
        """Pass normalized [0.0 .. 1.0] frequency magnitudes from your audio engine."""
        if not magnitudes:
            return
        for i in range(self.bar_count):
            idx = min(len(magnitudes) - 1, int((i / self.bar_count) ** 1.3 * len(magnitudes)))
            self.targets[i] = max(0.0, min(1.0, float(magnitudes[idx])))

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
            t = self.targets[i]
            cur = self.levels[i]
            factor = self.attack if t > cur else self.decay
            cur = cur + (t - cur) * factor
            self.levels[i] = cur

            if cur >= self.peaks[i]:
                self.peaks[i] = cur
                self.peak_vel[i] = 0.0
            else:
                self.peak_vel[i] += self.gravity
                self.peaks[i] = max(0.0, self.peaks[i] - self.peak_vel[i])

            x = i * (bar_w + gap)
            bar_h = max(2.0, cur * (h - 6))
            y = h - bar_h

            bp.setPen(Qt.PenStyle.NoPen)
            bp.setBrush(grad)
            bp.drawRoundedRect(QRectF(x, y, bar_w, bar_h), 2.5, 2.5)

            peak_y = h - max(3.0, self.peaks[i] * (h - 6)) - 2
            bp.setBrush(QColor(195, 255, 180, 235))
            bp.drawRect(QRectF(x, peak_y, bar_w, 2.0))

        bp.end()

        p = QPainter(self)
        p.drawPixmap(0, 0, self._buffer)
        p.end()
