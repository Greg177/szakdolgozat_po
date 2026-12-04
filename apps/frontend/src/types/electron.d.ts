export interface ElectronAPI {
  getVersions: () => {
    node: string
    chrome: string
    electron: string
  }
  minimizeWindow: () => void
  restoreWindow: () => void
  closeWindow: () => void
  chooseFolder: () => Promise<string | null>
}

declare global {
  interface Window {
    electronAPI: ElectronAPI
  }
}