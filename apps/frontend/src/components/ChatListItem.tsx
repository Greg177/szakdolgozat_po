import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import PencilIcon from '@/components/icons/PencilIcon'
import CloseIcon from '@/components/icons/CloseIcon'
import TickIcon from '@/components/icons/TickIcon'

import type { ChatSession } from '@/types/chat'

interface ChatListItemProps {
  session: ChatSession
  onSelect: (sessionId: string) => void
  onDelete: (sessionId: string) => void
  onRename: (sessionId: string, title: string) => void
}

function ChatListItem({ session, onSelect, onDelete, onRename }: ChatListItemProps) {
  const { t: translate } = useTranslation()

  const title = session.title || translate('CHAT.UNTITLED')

  const [isEditing, setIsEditing] = useState(false)
  const [draftTitle, setDraftTitle] = useState('')

  const handleSelect = () => {
    onSelect(session.id)
  }

  const handleDelete = () => {
    onDelete(session.id)
  }

  const handleEditStart = () => {
    setDraftTitle(session.title)
    setIsEditing(true)
  }

  const handleRenameAccept = () => {
    const trimmed = draftTitle.trim()
    if (trimmed.length > 0) {
      onRename(session.id, trimmed)
      setIsEditing(false)
    }
  }

  const handleDraftChange = (event: React.ChangeEvent<HTMLInputElement>) => {
    setDraftTitle(event.target.value)
  }

  const handleDraftKeyDown = (event: React.KeyboardEvent<HTMLInputElement>) => {
    if (event.key === 'Enter') {
      handleRenameAccept()
      return
    }
    if (event.key === 'Escape') {
      setIsEditing(false)
    }
  }

  return (
    <li className="flex items-stretch gap-1">
      {isEditing ? (
        <input
          value={draftTitle}
          onChange={handleDraftChange}
          onKeyDown={handleDraftKeyDown}
          autoFocus
          className="min-w-0 flex-1 rounded-lg bg-panel px-3 py-2 text-ink outline-none"
        />
      ) : (
        <button
          onClick={handleSelect}
          className="min-w-0 flex-1 truncate rounded-lg bg-panel px-3 py-2 text-left text-ink hover:bg-panel-hover"
        >
          {title}
        </button>
      )}
      {isEditing ? (
        <button
          onClick={handleRenameAccept}
          aria-label={translate('CHAT.ACCEPT')}
          className="flex items-center shrink-0 rounded-lg bg-panel px-3 text-ink-muted hover:bg-panel-hover hover:text-ink"
        >
          <TickIcon className="h-4 w-4" />
        </button>
      ) : (
        <button
          onClick={handleEditStart}
          aria-label={translate('CHAT.RENAME')}
          className="flex items-center shrink-0 rounded-lg bg-panel px-3 text-ink-muted hover:bg-panel-hover hover:text-ink"
        >
          <PencilIcon className="h-4 w-4" />
        </button>
      )}
      <button
        onClick={handleDelete}
        aria-label={translate('CHAT.DELETE')}
        className="flex items-center shrink-0 rounded-lg bg-panel px-3 text-ink-muted hover:bg-panel-hover hover:text-ink"
      >
        <CloseIcon className="h-4 w-4"/>
      </button>
    </li>
  )
}

export default ChatListItem