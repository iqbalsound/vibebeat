/**
 * VibeBeat v4.0.0 — Smooth & Fading Bar Graph Visualizer
 * Features:
 *  - Exponential attack/decay smoothing (prevents jitter)
 *  - Motion-trail persistence fade (silky fluorescent-green afterglow)
 *  - Floating peak-hold caps with gravity decay
 *  - Adapts automatically to Default, Minimal Desktop Bar, and JetAudio skins
 */
export class SmoothBarVisualizer {
  constructor(canvas, analyserNode = null, options = {}) {
    this.canvas = canvas;
    this.ctx = canvas.getContext('2d');
    this.analyser = analyserNode;

    this.barCount = options.barCount || 36;
    this.attack = options.attack || 0.38;      // Fast smooth rise
    this.decay = options.decay || 0.13;        // Silky gradual fall
    this.trailAlpha = options.trailAlpha || 0.24; // Persistence fade veil
    this.gravity = options.gravity || 0.0045;

    this.levels = new Float32Array(this.barCount);
    this.peaks = new Float32Array(this.barCount);
    this.peakVel = new Float32Array(this.barCount);
    this.freqData = this.analyser
      ? new Uint8Array(this.analyser.frequencyBinCount)
      : new Uint8Array(128);

    this._rafId = null;
    this._running = false;
  }

  setAnalyser(analyserNode) {
    this.analyser = analyserNode;
    if (this.analyser) {
      this.freqData = new Uint8Array(this.analyser.frequencyBinCount);
    }
  }

  start() {
    if (this._running) return;
    this._running = true;
    const render = () => {
      if (!this._running) return;
      this.drawFrame();
      this._rafId = requestAnimationFrame(render);
    };
    this._rafId = requestAnimationFrame(render);
  }

  stop() {
    this._running = false;
    if (this._rafId) cancelAnimationFrame(this._rafId);
  }

  drawFrame() {
    const { width, height } = this.canvas;
    const ctx = this.ctx;

    // 1. Motion-trail persistence fade instead of harsh clearRect
    ctx.fillStyle = `rgba(6, 12, 9, ${this.trailAlpha})`;
    ctx.fillRect(0, 0, width, height);

    if (this.analyser) {
      this.analyser.getByteFrequencyData(this.freqData);
    } else {
      // Gentle idle breathing wave when stopped/paused
      const t = performance.now() * 0.002;
      for (let i = 0; i < this.freqData.length; i++) {
        this.freqData[i] = Math.max(0, Math.sin(t + i * 0.25) * 14 + 14);
      }
    }

    const gap = Math.max(2, Math.floor(width / (this.barCount * 4.5)));
    const totalGap = gap * (this.barCount - 1);
    const barW = Math.max(2, (width - totalGap) / this.barCount);
    const usableBins = Math.floor(this.freqData.length * 0.72);

    // Fluorescent green vertical gradient
    const grad = ctx.createLinearGradient(0, height, 0, 0);
    grad.addColorStop(0.0, 'rgba(18, 120, 10, 0.85)');
    grad.addColorStop(0.55, 'rgba(57, 255, 20, 0.95)');
    grad.addColorStop(1.0, 'rgba(185, 255, 165, 1.0)');

    ctx.shadowColor = 'rgba(57, 255, 20, 0.55)';
    ctx.shadowBlur = 8;

    for (let i = 0; i < this.barCount; i++) {
      // Logarithmic frequency bin mapping for musical balance
      const ratio = i / this.barCount;
      const binIdx = Math.min(
        usableBins - 1,
        Math.floor(Math.pow(ratio, 1.35) * usableBins)
      );
      const target = this.freqData[binIdx] / 255;

      // Exponential smoothing (fast attack, smooth fading decay)
      const current = this.levels[i];
      const factor = target > current ? this.attack : this.decay;
      const smoothed = current + (target - current) * factor;
      this.levels[i] = smoothed;

      // Peak-hold cap with gravity
      if (smoothed >= this.peaks[i]) {
        this.peaks[i] = smoothed;
        this.peakVel[i] = 0;
      } else {
        this.peakVel[i] += this.gravity;
        this.peaks[i] = Math.max(0, this.peaks[i] - this.peakVel[i]);
      }

      const x = i * (barW + gap);
      const barH = Math.max(2, smoothed * (height - 6));
      const y = height - barH;

      // Draw rounded fluorescent green bar
      ctx.fillStyle = grad;
      ctx.beginPath();
      const r = Math.min(barW / 2, 3);
      ctx.roundRect(x, y, barW, barH, [r, r, 0, 0]);
      ctx.fill();

      // Draw fading peak cap
      const peakY = height - Math.max(3, this.peaks[i] * (height - 6)) - 2;
      ctx.fillStyle = 'rgba(190, 255, 175, 0.92)';
      ctx.fillRect(x, peakY, barW, 2);
    }

    ctx.shadowBlur = 0;
  }
}
