/**
 * VibeBeat v4.0.0 — Electron System Tray, Taskbar Icon State & Track Popup Manager
 * Guarantees:
 *  - Fluorescent green icon pinned on taskbar & system tray across all playback states
 *  - Drop-to-tray on close/minimize while continuing playback
 *  - Full playback & skin controls directly from the tray menu
 *  - Custom fluorescent-green floating toast popup whenever a new track starts
 */
const path = require('path');
const { app, BrowserWindow, Tray, Menu, nativeImage, screen, ipcMain, Notification } = require('electron');

class VibeBeatTrayAndPopupManager {
  constructor({ mainWindow, iconsDir, onCommand }) {
    this.mainWindow = mainWindow;
    this.iconsDir = iconsDir; // Points to /icons folder from this kit
    this.onCommand = onCommand; // Callback(cmd, payload) -> triggers player actions

    this.state = 'default'; // 'default' | 'playing' | 'paused' | 'stopped' | 'muted'
    this.currentTrack = { title: 'No Track Loaded', artist: 'VibeBeat', duration: '00:00' };
    this.currentSkin = 'default';
    this.dockPosition = 'top';
    this.isQuitting = false;

    this.tray = null;
    this.popupWindow = null;
    this.popupTimer = null;

    this._initTray();
    this._initWindowCloseBehavior();
    this._initPopupWindow();
    this._initIpc();
    this.setPlaybackState('default');
  }

  _getIconPath(state, ext = 'png') {
    if (process.platform === 'win32' && ext === 'ico') {
      return path.join(this.iconsDir, 'ico', `vibebeat-${state}.ico`);
    }
    const size = process.platform === 'win32' ? '32x32' : '48x48';
    return path.join(this.iconsDir, 'png', size, `vibebeat-${state}.png`);
  }

  _getTaskbarIconPath(state) {
    if (process.platform === 'win32') {
      return path.join(this.iconsDir, 'ico', `vibebeat-${state}.ico`);
    }
    return path.join(this.iconsDir, 'png', '256x256', `vibebeat-${state}.png`);
  }

  _initTray() {
    const icon = nativeImage.createFromPath(this._getIconPath('default'));
    this.tray = new Tray(icon);
    this.tray.setToolTip('VibeBeat — Ready');

    // Left-click toggles main window visibility; playback continues uninterrupted
    this.tray.on('click', () => {
      if (this.mainWindow.isVisible()) {
        this.mainWindow.hide();
      } else {
        this.showMainWindow();
      }
    });

    this._rebuildTrayMenu();
  }

  _initWindowCloseBehavior() {
    // Drop into system tray on close instead of quitting, keeping playback alive
    this.mainWindow.on('close', (event) => {
      if (!this.isQuitting) {
        event.preventDefault();
        this.mainWindow.hide();
      }
    });

    app.on('before-quit', () => {
      this.isQuitting = true;
    });
  }

  _initPopupWindow() {
    this.popupWindow = new BrowserWindow({
      width: 360,
      height: 112,
      show: false,
      frame: false,
      transparent: true,
      resizable: false,
      skipTaskbar: true,
      alwaysOnTop: true,
      focusable: false,
      webPreferences: {
        nodeIntegration: true,
        contextIsolation: false
      }
    });

    this.popupWindow.loadFile(path.join(__dirname, 'track-popup.html'));
  }

  _initIpc() {
    ipcMain.on('vibebeat:popup-control', (_event, action) => {
      if (typeof this.onCommand === 'function') {
        this.onCommand(action);
      }
    });

    ipcMain.on('vibebeat:popup-hover', (_event, isHovering) => {
      if (isHovering && this.popupTimer) {
        clearTimeout(this.popupTimer);
      } else if (!isHovering) {
        this._schedulePopupHide(2500);
      }
    });
  }

  showMainWindow() {
    if (this.mainWindow.isMinimized()) this.mainWindow.restore();
    this.mainWindow.show();
    this.mainWindow.focus();
  }

  /**
   * Updates Taskbar Icon, Overlay Badge, System Tray Icon & Tooltip for every state
   */
  setPlaybackState(newState) {
    const valid = ['default', 'playing', 'paused', 'stopped', 'muted', 'buffering'];
    this.state = valid.includes(newState) ? newState : 'default';

    // 1. Update System Tray Icon
    const trayImg = nativeImage.createFromPath(this._getIconPath(this.state));
    this.tray.setImage(trayImg);
    this.tray.setToolTip(`VibeBeat [${this.state.toUpperCase()}] — ${this.currentTrack.title}`);

    // 2. Update Main Window / Taskbar Pinned Icon
    const taskbarImg = nativeImage.createFromPath(this._getTaskbarIconPath(this.state));
    this.mainWindow.setIcon(taskbarImg);

    if (process.platform === 'win32' && this.state !== 'default') {
      const badgeImg = nativeImage.createFromPath(
        path.join(this.iconsDir, 'png', '32x32', `vibebeat-${this.state}.png`)
      );
      this.mainWindow.setOverlayIcon(badgeImg, `VibeBeat: ${this.state}`);
    } else if (process.platform === 'win32') {
      this.mainWindow.setOverlayIcon(null, '');
    }

    this._rebuildTrayMenu();
  }

  /**
   * Displays custom fluorescent green popup whenever a new track starts (works in tray!)
   */
  notifyNewTrack(track) {
    this.currentTrack = {
      title: track.title || 'Unknown Track',
      artist: track.artist || 'Unknown Artist',
      album: track.album || '',
      duration: track.duration || ''
    };
    this._rebuildTrayMenu();

    // Position popup in bottom-right corner of primary display workArea
    const display = screen.getPrimaryDisplay();
    const { x, y, width, height } = display.workArea;
    const popupW = 360;
    const popupH = 112;
    this.popupWindow.setBounds({
      x: x + width - popupW - 16,
      y: y + height - popupH - 16,
      width: popupW,
      height: popupH
    });

    this.popupWindow.webContents.send('vibebeat:track-update', {
      ...this.currentTrack,
      state: this.state
    });

    if (!this.popupWindow.isVisible()) {
      this.popupWindow.showInactive();
    }
    this._schedulePopupHide(4500);
  }

  _schedulePopupHide(delayMs) {
    if (this.popupTimer) clearTimeout(this.popupTimer);
    this.popupTimer = setTimeout(() => {
      if (this.popupWindow && !this.popupWindow.isDestroyed()) {
        this.popupWindow.hide();
      }
    }, delayMs);
  }

  _rebuildTrayMenu() {
    const isPlaying = this.state === 'playing';
    const template = [
      { label: `♪ ${this.currentTrack.title}`, enabled: false },
      { label: `   ${this.currentTrack.artist}`, enabled: false },
      { type: 'separator' },
      {
        label: isPlaying ? 'Pause' : 'Play',
        click: () => this.onCommand?.('toggle-play')
      },
      {
        label: 'Previous Track',
        click: () => this.onCommand?.('prev-track')
      },
      {
        label: 'Next Track',
        click: () => this.onCommand?.('next-track')
      },
      {
        label: 'Stop',
        click: () => this.onCommand?.('stop')
      },
      {
        label: this.state === 'muted' ? 'Unmute' : 'Mute',
        click: () => this.onCommand?.('toggle-mute')
      },
      { type: 'separator' },
      {
        label: 'Skin',
        submenu: [
          {
            label: 'Default',
            type: 'radio',
            checked: this.currentSkin === 'default',
            click: () => {
              this.currentSkin = 'default';
              this.onCommand?.('set-skin', 'default');
            }
          },
          {
            label: 'Minimal Desktop Bar (Top)',
            type: 'radio',
            checked: this.currentSkin === 'minimal-bar' && this.dockPosition === 'top',
            click: () => {
              this.currentSkin = 'minimal-bar';
              this.dockPosition = 'top';
              this.onCommand?.('set-skin', { skin: 'minimal-bar', dock: 'top' });
            }
          },
          {
            label: 'Minimal Desktop Bar (Bottom)',
            type: 'radio',
            checked: this.currentSkin === 'minimal-bar' && this.dockPosition === 'bottom',
            click: () => {
              this.currentSkin = 'minimal-bar';
              this.dockPosition = 'bottom';
              this.onCommand?.('set-skin', { skin: 'minimal-bar', dock: 'bottom' });
            }
          },
          {
            label: 'JetAudio Classic',
            type: 'radio',
            checked: this.currentSkin === 'jetaudio',
            click: () => {
              this.currentSkin = 'jetaudio';
              this.onCommand?.('set-skin', 'jetaudio');
            }
          }
        ]
      },
      { type: 'separator' },
      {
        label: 'Show VibeBeat',
        click: () => this.showMainWindow()
      },
      {
        label: 'Quit VibeBeat',
        click: () => {
          this.isQuitting = true;
          app.quit();
        }
      }
    ];

    this.tray.setContextMenu(Menu.buildFromTemplate(template));
  }
}

module.exports = { VibeBeatTrayAndPopupManager };
