import type { ErrorCode } from '@/api/types';

export type ChatRole = 'user' | 'assistant';

export interface ChatMessage {
    id: string;
    role: ChatRole;
    content: string;
    createdAt: number;
}

export type ChatMessages = ChatMessage[] | null;

export interface ChatSession {
    id: string;
    title: string;
    messages: ChatMessages;
    createdAt: number;
    updatedAt: number;
    isDraft: boolean;
}

export interface SentMessage {
    reply: string;
    sessionId: string;
}

export type ChatError = ErrorCode | 'NETWORK_ERROR' | 'UNKNOWN_ERROR';