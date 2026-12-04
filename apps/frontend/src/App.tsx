import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { MORPH_DURATION_MS, BUBBLE_SIZE_PX, BUBBLE_STAGE_PX, WAKE_WORD_RENEW_MS } from '@/constants/ui'
import { setWakeWordPaused } from '@/api/voice'
import ChatSurface from '@/components/ChatSurface'
import WaveBubble from '@/components/WaveBubble'
import { useMicLevel } from '@/hooks/useMicLevel'
import { useChat } from '@/store/ChatContext'
import { useVoiceState } from '@/store/VoiceStateContext'
import CloseIcon from '@/components/icons/CloseIcon'
import MinusIcon from '@/components/icons/MinusIcon'

import type { View } from '@/types/view'

function App() {
  const { t: translate } = useTranslation()
  const { refreshSessions } = useChat()
  const voiceState = useVoiceState()
  const [ view, setView ] = useState<View>('sidebar')

  const isBubble = view === 'bubble'
  const orbRef = useRef<HTMLDivElement>(null);
  useMicLevel(orbRef);

  useEffect(() => {
    const isPanelOpen = view === 'sidebar'
    const report = () => void setWakeWordPaused(isPanelOpen).catch(() => undefined)

    report()

    if (!isPanelOpen) {
      return
    }

    const timer = window.setInterval(report, WAKE_WORD_RENEW_MS)
    return () => window.clearInterval(timer)
  }, [view])

  const snapToBubble = () => {
    window.electronAPI.minimizeWindow()
  }

  const showSidebar = () => {
    setView('sidebar')
  }

  const handleMinimize = () => {
    setView('bubble')
    window.setTimeout(snapToBubble, MORPH_DURATION_MS)
  }

  const handleRestore = () => {
    window.electronAPI.restoreWindow()
    window.requestAnimationFrame(showSidebar)

    refreshSessions(true)
  }

  const handleClose = () => {
    window.electronAPI.closeWindow()
  }

  return (
    <div className="relative h-screen w-screen overflow-hidden">
      <div
        className="absolute inset-0 flex origin-right flex-col rounded-l-2xl bg-surface text-ink transition ease-out"
        style={{
          transitionDuration: `${MORPH_DURATION_MS}ms`,
          opacity: isBubble ? 0 : 1,
          transform: isBubble ? 'scale(0.2)' : 'scale(1)',
          pointerEvents: isBubble ? 'none' : 'auto',
        }}
      >
        <header className="flex shrink-0 items-center justify-between border-b border-edge px-4 py-2">
          <h1 className="text-lg font-bold">{translate('APP.TITLE')}</h1>
          <div className="flex gap-2">
            <button
              onClick={handleMinimize}
              aria-label={translate('APP.MINIMIZE')}
              className="flex items-center justify-center rounded bg-panel px-2 py-1 hover:bg-panel-hover"
            >
              <MinusIcon className="h-4 w-4"/>
            </button>
            <button
              onClick={handleClose}
              aria-label={translate('APP.CLOSE')}
              className="flex items-center rounded bg-red-800 px-1 py-1 hover:bg-red-700"
            >
              <CloseIcon className="h-6 w-6"/>
            </button>
          </div>
        </header>

        <div className="min-h-0 flex-1">
          <ChatSurface />
        </div>
      </div>

      <div
        className="absolute right-0 top-1/2 flex -translate-y-1/2 items-center justify-center"
        style={{
          width: BUBBLE_STAGE_PX,
          height: BUBBLE_STAGE_PX,
          pointerEvents: isBubble ? 'auto' : 'none',
        }}
      >
        <button
          onClick={handleRestore}
          className="transition ease-out"
          style={{
            width: BUBBLE_SIZE_PX,
            height: BUBBLE_SIZE_PX,
            transitionDuration: `${MORPH_DURATION_MS}ms`,
            opacity: isBubble ? 1 : 0,
            transform: isBubble ? 'scale(1)' : 'scale(0.5)',
          }}
        >
          <WaveBubble ref={orbRef} state={voiceState} />
        </button>
      </div>
    </div>
  )
}

export default App