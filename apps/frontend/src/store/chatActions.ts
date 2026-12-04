import type { ChatError, ChatMessage, ChatSession } from '@/types/chat'

export type OperationKind = 'load' | 'send';

export type ChatAction =
    | { type: 'NEW_CHAT'; payload: { id: string; createdAt: number } }
    | { type: 'SELECT_CHAT'; payload: { sessionId: string } }
    | { type: 'DELETE_CHAT'; payload: { sessionId: string } }
    | { type: 'OPEN_CHAT_LIST' }
    | { type: 'RENAME_CHAT'; payload: {sessionId: string; title: string; updatedAt: number } }
    | { type: 'SEND_MESSAGE'; payload: { sessionId: string; message: ChatMessage } }
    | { type: 'OPERATION_START'; payload: { kind: OperationKind } }
    | { type: 'OPERATION_END'; payload: { kind: OperationKind } }
    | { type: 'OPERATION_FAILURE'; payload: { kind: OperationKind; error: ChatError } }
    | { type: 'RECEIVE_REPLY'; payload: { sessionId: string; serverSessionId: string; message: ChatMessage } }
    | { type: 'SESSIONS_LOADED'; payload: { sessions: ChatSession[] } }
    | { type: 'SESSION_LOADED'; payload: { session: ChatSession } }
    | { type: 'DISMISS_ERROR' };