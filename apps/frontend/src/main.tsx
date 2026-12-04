import React from 'react'
import ReactDOM from 'react-dom/client'
import App from '@/App'
import { ChatProvider } from '@/store/ChatContext'
import { VoiceStateProvider } from '@/store/VoiceStateContext'
import '@/i18n'
import '@/index.css'

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <ChatProvider>
      <VoiceStateProvider>
        <App />
      </VoiceStateProvider>
    </ChatProvider>
  </React.StrictMode>,
)