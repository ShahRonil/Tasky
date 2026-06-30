const { app, BrowserWindow, globalShortcut, Tray, Menu, nativeImage, ipcMain } = require("electron");
const path = require("path");

const APP_URL = process.env.TASKY_URL || "http://localhost:3000";
const HOTKEY = "CommandOrControl+Shift+K";

let mainWindow = null;
let tray = null;
let isQuitting = false;

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1280,
    height: 860,
    minWidth: 900,
    minHeight: 600,
    show: false,
    title: "Tasky",
    backgroundColor: "#faf6f0",
    webPreferences: {
      preload: path.join(__dirname, "preload.js"),
      contextIsolation: true,
      nodeIntegration: false,
    },
  });

  mainWindow.loadURL(APP_URL);

  mainWindow.once("ready-to-show", () => {
    mainWindow.show();
  });

  mainWindow.on("close", (e) => {
    if (!isQuitting) {
      e.preventDefault();
      mainWindow.hide();
    }
  });
}

function openVoiceCapture() {
  if (!mainWindow) {
    createWindow();
  } else {
    if (!mainWindow.isVisible()) mainWindow.show();
    if (mainWindow.isMinimized()) mainWindow.restore();
    mainWindow.focus();
  }
  mainWindow?.webContents.send("tasky:open-voice");
}

function registerHotkey() {
  globalShortcut.unregisterAll();
  const ok = globalShortcut.register(HOTKEY, openVoiceCapture);
  if (!ok) {
    console.error(`Failed to register global shortcut ${HOTKEY}`);
  }
}

function createTray() {
  const icon = nativeImage.createFromDataURL(
    "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAABAAAAAQCAYAAAAf8/9hAAAAMElEQVQ4T2NkYGD4z0ABYBw1gGE0DBhGwwAYRsMAGEbDABhGwwAYRsMAGEbDABhGwwAAABYAAf9l6nQAAAAASUVORK5CYII="
  );
  tray = new Tray(icon);
  tray.setToolTip("Tasky — Ctrl+Shift+K to capture");
  tray.setContextMenu(
    Menu.buildFromTemplate([
      { label: "Open Tasky", click: () => mainWindow?.show() },
      { label: "Record task (Ctrl+Shift+K)", click: openVoiceCapture },
      { type: "separator" },
      {
        label: "Quit",
        click: () => {
          isQuitting = true;
          app.quit();
        },
      },
    ])
  );
  tray.on("double-click", openVoiceCapture);
}

app.whenReady().then(() => {
  createWindow();
  createTray();
  registerHotkey();

  app.on("activate", () => {
    if (BrowserWindow.getAllWindows().length === 0) createWindow();
    else mainWindow?.show();
  });
});

app.on("will-quit", () => {
  globalShortcut.unregisterAll();
});

app.on("window-all-closed", (e) => {
  e.preventDefault();
});

ipcMain.on("tasky:minimize-to-tray", () => {
  mainWindow?.hide();
});

const gotLock = app.requestSingleInstanceLock();
if (!gotLock) {
  app.quit();
} else {
  app.on("second-instance", openVoiceCapture);
}
