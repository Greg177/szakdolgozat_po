import { app, BrowserWindow, Menu } from 'electron';
import { createMainWindow, registerWindowControls } from '@main/windowManager';

Menu.setApplicationMenu(null);

app.whenReady().then(() => {
    registerWindowControls();
    createMainWindow();

    app.on('activate', () => {
        if (BrowserWindow.getAllWindows().length === 0) createMainWindow();
    });
});

app.on('window-all-closed', () => {
    if (process.platform !== 'darwin') app.quit();
});