import type { ChatError, ChatSession } from '@/types/chat';
import type { ChatAction, OperationKind } from '@/store/chatActions';
import { CHAT_TITLE_MAX_LENGTH } from '@/constants/ui';

export interface ChatState {
    sessions: ChatSession[];
    activeSessionId: string | null;
    isLoading: boolean;
    isSending: boolean;
    error: ChatError | null;
}

export const initialChatState: ChatState = {
    sessions: [],
    activeSessionId: null,
    isLoading: false,
    isSending: false,
    error: null,
}

function withOperationFlag(state: ChatState, kind: OperationKind, value: boolean): ChatState {
    if (kind === 'send') {
        return { ...state, isSending: value };
    }
    return { ...state, isLoading: value };
}

function createTitle(content: string): string {
    const trimmed = content.trim();

    if (trimmed.length <= CHAT_TITLE_MAX_LENGTH) {
        return trimmed;
    }
    return `${trimmed.slice(0, CHAT_TITLE_MAX_LENGTH)}...`;
}

export function chatReducer(state: ChatState, action: ChatAction): ChatState {
    switch (action.type) {
        case 'NEW_CHAT': {
            const session: ChatSession = {
                id: action.payload.id,
                title: '',
                messages: [],
                createdAt: action.payload.createdAt,
                updatedAt: action.payload.createdAt,
                isDraft: true,
            }
            return {
                ...state,
                sessions: [session, ...state.sessions],
                activeSessionId: session.id,
            };
        }
        case 'SELECT_CHAT':
            return { ...state, activeSessionId: action.payload.sessionId };
        case 'OPEN_CHAT_LIST':
            return { ...state, activeSessionId: null };
        case 'SEND_MESSAGE': {
            const { sessionId, message } = action.payload;
            const sessions = state.sessions.map((session) => {
                if (session.id !== sessionId) {
                    return session;
                }
                return {
                    ...session,
                    title: session.title || createTitle(message.content),
                    messages: [...(session.messages ?? []), message],
                    updatedAt: message.createdAt,
                }
            })
            return { ...state, sessions };
        }
        case 'RECEIVE_REPLY': {
            const { sessionId, serverSessionId, message } = action.payload;
            const sessions = state.sessions.map((session) => {
                if (session.id !== sessionId) {
                    return session;
                }
                return {
                    ...session,
                    id: serverSessionId,
                    messages: [...(session.messages ?? []), message],
                    updatedAt: message.createdAt,
                    isDraft: false,
                };
            });
            const activeSessionId = state.activeSessionId === sessionId ? serverSessionId : state.activeSessionId;
            return { ...state, sessions, activeSessionId };
        }
        case 'RENAME_CHAT': {
            const { sessionId, title, updatedAt } = action.payload;
            const sessions = state.sessions.map((session) => {
                if (session.id !== sessionId) {
                    return session;
                }
                return { ...session, title, updatedAt };
            });
            return { ...state, sessions };
        }
        case 'DELETE_CHAT': {
            const { sessionId } = action.payload;
            const sessions = state.sessions.filter((session) => session.id !== sessionId);
            const activeSessionId =
                state.activeSessionId === sessionId ? null : state.activeSessionId;
            return { ...state, sessions, activeSessionId };
        }
        case 'OPERATION_START': {
            const started = withOperationFlag(state, action.payload.kind, true);
            return { ...started, error: null };
        }
        case 'OPERATION_END': {
            return withOperationFlag(state, action.payload.kind, false);
        }
        case 'OPERATION_FAILURE': {
            const finished = withOperationFlag(state, action.payload.kind, false);
            return { ...finished, error: action.payload.error };
        }
        case 'DISMISS_ERROR': {
            return { ...state, error: null };
        }
        case 'SESSIONS_LOADED': {
            const drafts = state.sessions.filter((session) => session.isDraft);
            return { ...state, sessions: [...drafts, ...action.payload.sessions] };
        }
        case 'SESSION_LOADED': {
            const loaded = action.payload.session;
            const sessions = state.sessions.map((session) => {
                if (session.id !== loaded.id) {
                    return session;
                }
                return loaded;
            });
            return { ...state, sessions };
        }
        default:
            return state;
    }
}