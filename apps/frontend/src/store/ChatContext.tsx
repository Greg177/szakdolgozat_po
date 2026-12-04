import { createContext, useCallback, useContext, useEffect, useReducer } from 'react';
import type { ReactNode } from 'react';
import { chatReducer, initialChatState } from '@/store/chatReducer';
import type { ChatState } from '@/store/chatReducer';
import type { OperationKind } from '@/store/chatActions';
import { toChatError } from '@/api/mappers';
import { httpChatPersistence } from '@/persistence/httpChatPersistence';
import type { ChatPersistence } from '@/persistence/chatPersistence';
import type { ChatMessage, ChatSession } from '@/types/chat';

interface ChatContextValue {
    state: ChatState;
    activeSession: ChatSession | null;
    newChat: () => void;
    selectChat: (sessionId: string) => void;
    deleteChat: (sessionId: string) => void;
    openChatList: () => void;
    sendMessage: (content: string) => void;
    renameChat: (sessionId: string, title: string) => void;
    refreshSessions: (openRunning: boolean) => void
    dismissError: () => void;
}

const ChatContext = createContext<ChatContextValue | null>(null);

interface ChatProviderProps {
    children: ReactNode;
    persistence?: ChatPersistence;
}

export const ChatProvider = ({ children, persistence = httpChatPersistence }: ChatProviderProps) => {
    const [state, dispatch] = useReducer(chatReducer, initialChatState);

    const runOperation = useCallback(
        async (
            kind: OperationKind,
            operation: () => Promise<void>,
        ): Promise<void> => {
            dispatch({ type: 'OPERATION_START', payload: { kind } });
            try {
                await operation();
                dispatch({ type: 'OPERATION_END', payload: { kind } });
            } catch (error) {
                dispatch({ type: 'OPERATION_FAILURE', payload: { kind, error: toChatError(error) } });
            }
        }, 
        [],
    );

    const loadSessionDetail = useCallback(
        async (sessionId: string): Promise<void> => {
            const detail = await persistence.getSession(sessionId);
            dispatch({ type: 'SESSION_LOADED', payload: { session: detail } });
        },
        [persistence],
    );

    const refreshSessions = useCallback(
        (openRunning: boolean): void => {
            void runOperation('load', async() => {
                const sessions = await persistence.listSessions();
                dispatch({ type: 'SESSIONS_LOADED', payload: {sessions} });

                if (!openRunning) {
                    return
                }

                const runningId = await persistence.getActiveSessionId();

                if (runningId === null || !sessions.some((session) => session.id === runningId)) {
                    return;
                }

                dispatch({ type: 'SELECT_CHAT', payload: {sessionId: runningId} });
                await loadSessionDetail(runningId)
            });
        },
        [persistence, runOperation, loadSessionDetail],
    );

    useEffect(() => {
        refreshSessions(false);
    }, [refreshSessions]);

    const newChat = () => {
        dispatch({
            type: 'NEW_CHAT',
            payload: { id: crypto.randomUUID(), createdAt: Date.now() },
        });
    };

    const selectChat = (sessionId: string) => {
        dispatch({ type: 'SELECT_CHAT', payload: { sessionId } });

        const session = state.sessions.find((item) => item.id === sessionId);

        if (session === undefined || session.isDraft || session.messages !== null) {
            return;
        }

        void runOperation('load', () => loadSessionDetail(sessionId));
    };

    const deleteChat = (sessionId: string) => {
        const session = state.sessions.find((item) => item.id === sessionId);

        if (session === undefined || session.isDraft) {
            dispatch({ type: 'DELETE_CHAT', payload: { sessionId } });
            return;
        }

        void runOperation('load', async () => {
            await persistence.deleteSession(sessionId);
            dispatch({ type: 'DELETE_CHAT', payload: { sessionId } })
        });
    };

    const renameChat = (sessionId: string, title: string) => {
        const session = state.sessions.find((item) => item.id === sessionId);

        if (session === undefined || session.isDraft) {
            dispatch({ type: 'RENAME_CHAT', payload: { sessionId, title, updatedAt: Date.now() } });
            return;
        }

        void runOperation('load', async () => {
            const renamed = await persistence.renameSession(sessionId, title);
            dispatch({ type: 'RENAME_CHAT', payload: { sessionId, title: renamed.title, updatedAt: renamed.updatedAt } });
        });
    };

    const openChatList = () => {
        dispatch({ type: 'OPEN_CHAT_LIST' });
    };

    const dismissError = () => {
        dispatch({ type: 'DISMISS_ERROR' });
    };

    const sendMessage = (content: string) => {
        const createdAt = Date.now();
        const sessionId = state.activeSessionId ?? crypto.randomUUID();
        const session = state.sessions.find((item) => item.id === sessionId);
        const serverSessionId = session === undefined || session.isDraft ? null : session.id;

        if (state.activeSessionId === null) {
            dispatch({ type: 'NEW_CHAT', payload: { id: sessionId, createdAt } });
        }

        const message: ChatMessage = {
            id: crypto.randomUUID(),
            role: 'user',
            content,
            createdAt,
        };

        dispatch({ type: 'SEND_MESSAGE', payload: { sessionId, message } });

        void runOperation('send', async () => {
            const sent = await persistence.sendMessage(serverSessionId, content);
            dispatch({
                type: 'RECEIVE_REPLY',
                payload: {
                    sessionId,
                    serverSessionId: sent.sessionId,
                    message: {
                        id: crypto.randomUUID(),
                        role: 'assistant',
                        content: sent.reply,
                        createdAt: Date.now(),
                    },
                },
            });

            if (serverSessionId === null) {
                await loadSessionDetail(sent.sessionId)
            }
        });
    };

    const activeSession =
        state.sessions.find((session) => session.id === state.activeSessionId) ?? null;

    const value: ChatContextValue = {
        state,
        activeSession,
        selectChat,
        deleteChat,
        renameChat,
        newChat,
        openChatList,
        sendMessage,
        refreshSessions,
        dismissError,
    };

    return <ChatContext.Provider value={value}>{children}</ChatContext.Provider>;
}

export function useChat(): ChatContextValue {
    const context = useContext(ChatContext);
    if (context === null) {
        throw new Error('useChat must be used within a ChatProvider');
    }
    return context;
}