'use strict';
/* What the screens are allowed to call. Nothing else is exposed. */
const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('rook', {
  call: (cmd, payload) => ipcRenderer.invoke('core:call', cmd, payload || {}),
  version: () => ipcRenderer.invoke('app:version'),
  status: () => ipcRenderer.invoke('app:status'),
  openData: () => ipcRenderer.invoke('app:open-data'),
  logTail: (n) => ipcRenderer.invoke('app:log-tail', n || 40),
  relaunch: () => ipcRenderer.invoke('app:relaunch'),
  update: {
    check: () => ipcRenderer.invoke('update:check'),
    fetch: (info) => ipcRenderer.invoke('update:fetch', info || {}),
    apply: (payload) => ipcRenderer.invoke('update:apply', payload || {}),
    status: () => ipcRenderer.invoke('update:status'),
    setFolder: (folder) => ipcRenderer.invoke('update:set-folder', folder)
  }
});
