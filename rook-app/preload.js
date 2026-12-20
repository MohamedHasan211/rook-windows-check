'use strict';
/* What the screens are allowed to call. Nothing else is exposed. */
const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('rook', {
  call: (cmd, payload) => ipcRenderer.invoke('core:call', cmd, payload || {}),
  version: () => ipcRenderer.invoke('app:version'),
  status: () => ipcRenderer.invoke('app:status'),
  openData: () => ipcRenderer.invoke('app:open-data'),
  logTail: (n) => ipcRenderer.invoke('app:log-tail', n || 40),
  pickFile: () => ipcRenderer.invoke('app:pick-file'),
  pickFolder: () => ipcRenderer.invoke('app:pick-folder'),
  saveReport: (text) => ipcRenderer.invoke('app:save-report', text),
  worker: {
    status: () => ipcRenderer.invoke('worker:status'),
    set: (payload) => ipcRenderer.invoke('worker:set', payload || {}),
    run: () => ipcRenderer.invoke('worker:run'),
    loginGet: () => ipcRenderer.invoke('login:get'),
    loginSet: (on) => ipcRenderer.invoke('login:set', !!on)
  },
  notify: {
    set: (time) => ipcRenderer.invoke('notify:set', { time: time }),
    status: () => ipcRenderer.invoke('notify:status')
  },
  reader: {
    open: (payload) => ipcRenderer.invoke('reader:open', payload || {}),
    navigate: (payload) => ipcRenderer.invoke('reader:navigate', payload || {}),
    read: (payload) => ipcRenderer.invoke('reader:read', payload || {}),
    signin: (payload) => ipcRenderer.invoke('reader:signin', payload || {})
  },
  vault: {
    status: () => ipcRenderer.invoke('vault:status'),
    list: () => ipcRenderer.invoke('vault:list'),
    put: (payload) => ipcRenderer.invoke('vault:put', payload || {}),
    remove: (platform) => ipcRenderer.invoke('vault:remove', { platform: platform })
  },
  sources: {
    readPage: (payload) => ipcRenderer.invoke('sources:read-page', payload || {})
  },
  connection: {
    list: () => ipcRenderer.invoke('connection:list'),
    save: (payload) => ipcRenderer.invoke('connection:save', payload || {}),
    remove: (name) => ipcRenderer.invoke('connection:remove', name),
    models: (name) => ipcRenderer.invoke('connection:models', name),
    check: (name) => ipcRenderer.invoke('connection:check', name)
  },
  chain: {
    run: (payload) => ipcRenderer.invoke('chain:run', payload || {}),
    lastRun: () => ipcRenderer.invoke('chain:last-run'),
    progress: () => ipcRenderer.invoke('chain:progress'),
    cancel: () => ipcRenderer.invoke('chain:cancel')
  },
  model: {
    run: (payload) => ipcRenderer.invoke('model:run', payload || {})
  },
  reminder: {
    get: () => ipcRenderer.invoke('reminder:get'),
    set: (payload) => ipcRenderer.invoke('reminder:set', payload || {}),
    now: () => ipcRenderer.invoke('reminder:now')
  },
  selfdev: {
    status: () => ipcRenderer.invoke('selfdev:status'),
    set: (mode) => ipcRenderer.invoke('selfdev:set', { mode: mode })
  },
  relaunch: () => ipcRenderer.invoke('app:relaunch'),
  update: {
    check: () => ipcRenderer.invoke('update:check'),
    run: () => ipcRenderer.invoke('update:run'),
    fetch: (info) => ipcRenderer.invoke('update:fetch', info || {}),
    apply: (payload) => ipcRenderer.invoke('update:apply', payload || {}),
    status: () => ipcRenderer.invoke('update:status'),
    clearStatus: () => ipcRenderer.invoke('update:clear-status'),
    setFolder: (folder) => ipcRenderer.invoke('update:set-folder', folder)
  }
});
