import { contextBridge, ipcRenderer } from 'electron';

contextBridge.exposeInMainWorld('electronAPI', {
    getVersions: () => ({
        node: process.versions.node,
        chrome: process.versions.chrome,
        electron: process.versions.electron,
    }),
    minimizeWindow: () => ipcRenderer.send('window:minimize'),
    restoreWindow: () => ipcRenderer.send('window:restore'),
    closeWindow: () => ipcRenderer.send('window:close'),
    chooseFolder: () => ipcRenderer.invoke('dialog:chooseFolder'),
})