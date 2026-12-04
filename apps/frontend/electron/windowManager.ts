import { BrowserWindow, dialog, ipcMain, screen } from 'electron';
import type { Bounds } from '@main/types/window';
import path from 'node:path';

import { BUBBLE_SIZE_PX, BUBBLE_STAGE_PX } from '@/constants/ui';

const VITE_DEV_SERVER_URL = process.env.VITE_DEV_SERVER_URL;
const ALWAYS_ON_TOP_LEVEL = 'screen-saver';

export const SIDEBAR_WIDTH = 420;
export const BUBBLE_SIZE = BUBBLE_SIZE_PX;
export const BUBBLE_STAGE = BUBBLE_STAGE_PX;

let mainWindow: BrowserWindow | null = null;

export function getMainWindow(): BrowserWindow | null {
    return mainWindow;
}

export function getSidebarBounds(): Bounds {
    const { x, y, width, height } = screen.getPrimaryDisplay().workArea;
    return {
        x: x + width - SIDEBAR_WIDTH,
        y,
        width: SIDEBAR_WIDTH,
        height,
    };
}

export function getBubbleBounds(): Bounds {
    const { x, y, width, height } = screen.getPrimaryDisplay().workArea;
    return {
        x: x + width - BUBBLE_STAGE,
        y: y + Math.round((height - BUBBLE_STAGE) / 2),
        width: BUBBLE_STAGE,
        height: BUBBLE_STAGE,
    };
}

export function createMainWindow(): BrowserWindow {
    const bounds = getSidebarBounds();

    mainWindow = new BrowserWindow({
        ...bounds,
        title: 'Project One',
        frame: false,
        transparent: true,
        backgroundColor: '#00000000',
        resizable: false,
        alwaysOnTop: true,
        skipTaskbar: true,
        show: false,
        webPreferences: {
            preload: path.join(__dirname, 'preload.js'),
            contextIsolation: true,
            nodeIntegration: false,
        },
    });

    mainWindow.setAlwaysOnTop(true, ALWAYS_ON_TOP_LEVEL);

    mainWindow.once('ready-to-show', () => {
        mainWindow?.show();
    });

    if (VITE_DEV_SERVER_URL) {
        mainWindow.loadURL(VITE_DEV_SERVER_URL);
    } else {
        mainWindow.loadFile(path.join(__dirname, '../dist/index.html'));
    }

    mainWindow.on('closed', () => {
        mainWindow = null;
    });

    return mainWindow;
}

export function registerWindowControls(): void {
    ipcMain.on('window:minimize', () => {
        mainWindow?.setBounds(getBubbleBounds());
    });

    ipcMain.on('window:restore', () => {
        mainWindow?.setBounds(getSidebarBounds());
        mainWindow?.focus();
    });

    ipcMain.on('window:close', (event) => {
        BrowserWindow.fromWebContents(event.sender)?.close();
    });

    ipcMain.handle('dialog:chooseFolder', async() => {
        if (mainWindow === null) {
            return null;
        }

        const result= await dialog.showOpenDialog(mainWindow, { properties: ['openDirectory'] });
        return result.canceled ? null : result.filePaths[0];
    })
}