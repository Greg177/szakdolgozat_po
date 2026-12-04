import { useEffect, useRef } from 'react';
import { useTranslation } from 'react-i18next';
import { useChat } from '@/store/ChatContext';
import ChatBubble from '@/components/ChatBubble';
import ArrowLeftIcon from '@/components/icons/ArrowLeftIcon';

const ChatView = () => {
    const { t: translate } = useTranslation();
    const { state, activeSession, openChatList } = useChat();
    const messagesRef= useRef<HTMLDivElement>(null);
    const messages= activeSession?.messages;

    useEffect(() => {
        const list= messagesRef.current;

        if (list !== null) {
            list.scrollTop= list.scrollHeight;
        }
    }, [messages, state.isSending]);

    if (activeSession === null) {
        return null;
    }

    const title = activeSession.title || translate('CHAT.UNTITLED');

    return (
        <div className="flex h-full animate-slide-in-right flex-col">
            <div className="flex items-center gap-2 border-b border-edge p-3">
                <button
                    type="button"
                    onClick={openChatList}
                    aria-label={translate('CHAT.BACK')}
                    className="rounded px-2 py-1 text-ink-muted hover:bg-panel-hover"
                >
                    <ArrowLeftIcon className="h-5 w-5" />
                </button>
                <span className="truncate text-sm text-ink-muted">{title}</span>
            </div>

            <div ref={messagesRef} className="flex min-h-0 flex-1 flex-col gap-2 overflow-y-auto p-4 motion-safe:scroll-smooth">
                { activeSession.messages === null ? (
                    <p className="text-sm text-ink-muted">{translate('CHAT.LOADING')}</p>
                ) : (
                    activeSession.messages.map((message) => (
                        <ChatBubble key = { message.id } message = { message } />
                    ))
                )}

                {state.isSending && (
                    <div role="status" aria-label={translate('CHAT.TYPING')} className="flex gap-1 self-start rounded-2xl bg-panel px-4 py-3">
                        <span className="animate-typing-dot h-2 w-2 rounded-full bg-ink-muted"></span>
                        <span className="animate-typing-dot h-2 w-2 rounded-full bg-ink-muted"></span>
                        <span className="animate-typing-dot h-2 w-2 rounded-full bg-ink-muted"></span>
                    </div>
                )}
            </div>
        </div>
    );
};

export default ChatView;