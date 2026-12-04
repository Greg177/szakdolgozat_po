import type { ChatSession, SentMessage } from '@/types/chat'

export interface ChatPersistence {
    listSessions(): Promise<ChatSession[]>;
    getActiveSessionId(): Promise<string | null>;
    getSession(sessionId: string): Promise<ChatSession>;
    sendMessage(sessionId: string | null, content: string): Promise<SentMessage>;
    renameSession(sessionId: string, title: string): Promise<ChatSession>;
    deleteSession(sessionId: string): Promise<void>;
}