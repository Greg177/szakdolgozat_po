import { useChat } from '@/store/ChatContext';
import ChatListView from '@/components/ChatListView';
import ChatView from '@/components/ChatView';
import MessageInput from '@/components/MessageInput';
import ErrorBanner from '@/components/ErrorBanner';

const ChatSurface = () => {
    const { state, dismissError } = useChat();

    const isListView = state.activeSessionId === null;

    return (
        <div className="flex h-full flex-col">
            {state.error !== null && (
                <ErrorBanner error={state.error} onDismiss={dismissError} />
            )}
            <div className="min-h-0 flex-1">
                {isListView ? <ChatListView /> : <ChatView />}
            </div>
            <MessageInput />
        </div>
    );
};

export default ChatSurface;
