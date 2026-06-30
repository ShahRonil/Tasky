const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("tasky", {
  isDesktop: true,
  onOpenVoice(callback) {
    const handler = () => callback();
    ipcRenderer.on("tasky:open-voice", handler);
    return () => ipcRenderer.removeListener("tasky:open-voice", handler);
  },
});
