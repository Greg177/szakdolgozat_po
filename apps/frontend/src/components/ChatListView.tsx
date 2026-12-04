import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useChat } from '@/store/ChatContext'
import ChatListItem from '@/components/ChatListItem'
import ConfirmDialog from '@/components/ConfirmDialog'
import ModelSelect from '@/components/ModelSelect'
import type { ChatSession } from '@/types/chat'

function byMostRecent(a: ChatSession, b: ChatSession){
  return b.updatedAt - a.updatedAt
}

function ChatListView() {
  const { t: translate } = useTranslation()
  const { state, newChat, selectChat, deleteChat, renameChat } = useChat()

  const hasSessions = state.sessions.length > 0

  const sortedSessions = [...state.sessions].sort(byMostRecent)

  const [pendingDeleteId, setPendingDeleteId] = useState<string | null>(null)

  const handleNewChat = () => {
    newChat()
  }

  const handleDeleteRequest = (sessionId: string) => {
    setPendingDeleteId(sessionId)
  }

  const handleDeleteConfirm = () => {
    if (pendingDeleteId !== null) {
      deleteChat(pendingDeleteId)
    }
    setPendingDeleteId(null)
  }

  const handleDeleteCancel = () => {
    setPendingDeleteId(null)
  }

  return (
    <div className="flex h-full w-full flex-col gap-3 p-4">
      <button
        onClick={handleNewChat}
        className="shrink-0 rounded-lg bg-accent px-4 py-2 font-semibold text-ink hover:bg-accent-hover"
      >
        {translate('CHAT.NEW_CHAT')}
      </button>

      <ModelSelect />

      {hasSessions ? (
        <ul className="flex flex-col gap-2 overflow-y-auto">
          {sortedSessions.map((session) => (
            <ChatListItem
              key={session.id}
              session={session}
              onSelect={selectChat}
              onDelete={handleDeleteRequest}
              onRename={renameChat}
            />
          ))}
        </ul>
      ) : (
        <p className="mt-8 text-center text-sm text-ink-muted">
          {translate(state.isLoading ? 'CHAT.LOADING' : 'CHAT.EMPTY')}
        </p>
      )}

      {pendingDeleteId !== null && (
        <ConfirmDialog
          message = {translate('CHAT.DELETE_CONFIRM')}
          confirmLabel = {translate('CHAT.YES')}
          cancelLabel = {translate('CHAT.NO')}
          onConfirm = {handleDeleteConfirm}
          onCancel = {handleDeleteCancel}
        />
      )}
    </div>
  )
}

export default ChatListView