import { ApiError, fetchJson, fetchNoContent } from '@/api/client';
import { toChatSession, toChatSessionDetail } from '@/api/mappers';
import type {
    ActiveSessionDto,
    ChatRequestDto,
    ChatResponseDto,
    SessionDetailDto,
    SessionDto,
    SessionRenameDto,
} from '@/api/types';
import { HTTP_NOT_FOUND } from '@/constants/api';
import type { ChatPersistence } from '@/persistence/chatPersistence';
import type { ChatSession, SentMessage } from '@/types/chat';

const SESSIONS_PATH = '/api/sessions';
const ACTIVE_SESSION_PATH = '/api/sessions/active';
const CHAT_PATH = '/api/chat';

function sessionPath(sessionId: string): string {
    return `${SESSIONS_PATH}/${sessionId}`;
}

export const httpChatPersistence: ChatPersistence = {
    async listSessions(): Promise<ChatSession[]> {
        const dtos = await fetchJson<SessionDto[]>(SESSIONS_PATH);
        return dtos.map(toChatSession);
    },

    async getActiveSessionId(): Promise<string | null> {
        const dto = await fetchJson<ActiveSessionDto>(ACTIVE_SESSION_PATH);
        return dto.session_id;
    },

    async getSession(sessionId: string): Promise<ChatSession> {
        const dto = await fetchJson<SessionDetailDto>(sessionPath(sessionId));
        return toChatSessionDetail(dto);
    },

    async sendMessage(sessionId: string | null, content: string): Promise<SentMessage> {
        const request: ChatRequestDto = { message: content, session_id: sessionId };
        const dto = await fetchJson<ChatResponseDto>(CHAT_PATH, 'POST', request);
        return { reply: dto.reply, sessionId: dto.session_id };
    },

    async renameSession(sessionId: string, title: string): Promise<ChatSession> {
        const request: SessionRenameDto = { title };
        const dto = await fetchJson<SessionDto>(sessionPath(sessionId), 'PATCH', request);
        return toChatSession(dto);
    },

    async deleteSession(sessionId: string): Promise<void> {
        try {
            await fetchNoContent(sessionPath(sessionId), 'DELETE');
        } catch (error) {
            if (error instanceof ApiError && error.status === HTTP_NOT_FOUND) {
                return;
            }
            throw error;
        }
    },
};