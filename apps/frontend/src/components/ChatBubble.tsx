import type { ChatMessage } from '@/types/chat';

interface ChatBubbleProps {
    message: ChatMessage;
}

const BUBBLE_BASE = 'max-w-[75%] whitespace-pre-wrap break-words rounded-2xl px-4 py-2 text-sm';
const BUBBLE_USER = 'self-end bg-accent text-ink';
const BUBBLE_ASSISTANT = 'self-start bg-panel text-ink';

const ChatBubble = ({ message }: ChatBubbleProps) => {
    const isUser = message.role === 'user';
    const roleClass = isUser ? BUBBLE_USER : BUBBLE_ASSISTANT;

    return <div className={`${BUBBLE_BASE} ${roleClass}`}>{message.content}</div>;
};

export default ChatBubble;