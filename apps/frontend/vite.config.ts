import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import electron from 'vite-plugin-electron/simple'
import path from 'node:path'

const electronAlias = {
  '@main': path.resolve(__dirname, 'electron'),
  '@': path.resolve(__dirname, 'src')
}

export default defineConfig({
  plugins: [
    react(),
    tailwindcss(),
    electron({
      main: {
        entry: 'electron/main.ts',
        vite: {
          resolve: { alias: electronAlias },
        },
      },
      preload: {
        input: 'electron/preload.ts',
        vite: {
          resolve: { alias: electronAlias },
        },
      },
    }),
  ],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, 'src'),
    },
  },
})