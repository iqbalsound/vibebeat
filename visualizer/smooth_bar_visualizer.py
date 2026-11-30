"""
VibeBeat v4.0.0 — Logarithmic dB Spectrum & Smooth Fading Bar Visualizer
Fixes high-band rolloff (bars 4..14 from right to left) using logarithmic
40 Hz – 16 kHz frequency spacing, dB scaling, and perceptual treble tilt,
combined with smooth persistence trails and falling peak-hold caps.
"""
import numpy as np

try:
    from PySide6.QtCore import Qt, QTimer, QRectF
    from PySide6.QtGui import QPainter, QColor, QPixmap
    from PySide6.QtWidgets import QWidget
except ImportError:
    from PyQt6.QtCore import Qt, QTimer, QRectF
    from PyQt6.QtGui import QPainter, QColor, QPixmap
    from PyQt6.QtWidgets import QWidget


def compute_log_spectrum(samples: np.ndarray, bands: int = 28, sample_rate: int = 44100) -> np.ndarray | None:
    """Compute perceptual dB levels across logarithmic frequency bands (40 Hz to 16 kHz)."""
    x = np.asarray(samples, dtype=np.float32)
    if x.ndim > 1:
        x = x.mean(axis=1)
    n = len(x)
    if n < 512:
        return None
    if np.abs(x).max() > 1.5:
        x = x / 32768.0

    mag = np.abs(np.fft.rfft(x * np.hanning(n))) / max(1.0, n / 4.0)
    freqs = np.fft.rfftfreq(n, 1.0 / float(sample_rate))
    nyquist_cap = min(16000.0, float(sample_rate) * 0.45)
    edges = np.logspace(np.log10(40.0), np.log10(nyquist_cap), bands + 1)

    out = np.zeros(bands, dtype=np.float32)
    for i in range(bands):
        sel = (freqs >= edges[i]) & (freqs < edges[i + 1])
        if sel.any():
            out[i] = float(mag[sel].max())
        else:
            idx = min(int(np.searchsorted(freqs, edges[i])), len(mag) - 1)
            out[i] = float(mag[idx])

    # Perceptual treble tilt (+0 dB at sub-bass up to +11 dB at upper treble)
    # so bars 4..14 from right to left remain active and proportional on real music
    tilt_db = np.linspace(0.0, 11.0, bands, dtype=np.float32)
    db = 20.0 * np.log10(out + 1e-6) + tilt_db
    return np.clip((db + 74.0) / 64.0, 0.0, 1.0)


class SmoothBarVisualizerWidget(QWidget):
    def __init__(self, parent=None, bands: int = 28):
        super().__init__(parent)
        self.bands = bands
        self.levels = np.zeros(bands, dtype=np.float32)
        self.peaks = np.zeros(bands, dtype=np.float32)
        self.peak_vel = np.zeros(bands, dtype=np.float32)
        self.color = QColor("#39FF14")
        self.segmented = False
        self.smooth_fade = True
        self.setMinimumHeight(90)
        self.setMinimumWidth(160)

    def push(self, lv):
        arr = np.asarray(lv, dtype=np.float32)
        if arr.size != self.bands:
            return
        # Smooth exponential attack & persistence decay
        rising = arr > self.levels
        self.levels = np.where(
            rising,
            self.levels + (arr - self.levels) * 0.68,
            np.maximum(arr, self.levels * 0.82),
        )
        above_peak = self.levels >= self.peaks
        self.peaks = np.where(above_peak, self.levels, self.peaks)
        self.peak_vel = np.where(above_peak, 0.0, self.peak_vel + 0.0035)
        self.peaks = np.maximum(0.0, self.peaks - self.peak_vel)
        self.update()

    def decay(self):
        self.levels *= 0.86
        self.peak_vel += 0.0035
        self.peaks = np.maximum(0.0, self.peaks - self.peak_vel)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(10, 10, 10, 235))
        p.drawRoundedRect(QRectF(self.rect()), 12, 12)

        m = 8
        w, h = self.width() - 2 * m, self.height() - 2 * m
        if w <= 0 or h <= 0:
            return
        n, gap = len(self.levels), 3
        bw = max(2.0, (w - gap * (n - 1)) / n)
        dim = QColor(self.color)
        dim.setAlpha(35)
        trail_col = QColor(self.color)
        trail_col.setAlpha(65)
        peak_col = QColor(self.color).lighter(135)

        seg, sgap = 7, 2
        rows = max(1, int((h + sgap) // (seg + sgap)))

        for i, v in enumerate(self.levels):
            x = m + i * (bw + gap)
            pk = float(self.peaks[i])
            if not self.segmented:
                if self.smooth_fade and pk > float(v):
                    th = max(2.0, pk * h)
                    p.setBrush(trail_col)
                    p.drawRoundedRect(QRectF(x, m + h - th, bw, th), min(3.0, bw / 2), min(3.0, bw / 2))
                bh = max(2.0, float(v) * h)
                r = min(3.0, bw / 2)
                p.setBrush(self.color)
                p.drawRoundedRect(QRectF(x, m + h - bh, bw, bh), r, r)
                if self.smooth_fade and pk > 0.02:
                    py = m + h - max(3.0, pk * h)
                    p.setBrush(peak_col)
                    p.drawRect(QRectF(x, py, bw, 2.0))
            else:
                lit = int(round(float(v) * rows))
                pk_row = min(rows - 1, int(round(pk * rows))) if pk > 0.02 else -1
                for r_ in range(rows):
                    y = m + h - (r_ + 1) * seg - r_ * sgap
                    if r_ < lit:
                        col = self.color
                    elif self.smooth_fade and r_ == pk_row:
                        col = peak_col
                    else:
                        col = dim
                    p.setBrush(col)
                    p.drawRoundedRect(QRectF(x, y, bw, seg), 1.5, 1.5)
