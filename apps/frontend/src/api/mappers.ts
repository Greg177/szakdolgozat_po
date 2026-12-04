import { ApiError } from '@/api/client';
import { NETWORK_ERROR_STATUS } from '@/constants/api';
import { IDLE_VOICE_STATE, VOICE_STATES } from '@/types/voice';

import type { ChatError, ChatMessage, ChatRole, ChatSession } from '@/types/chat';
import type { MessageDto, SessionDetailDto, SessionDto } from '@/api/types';
import type { VoiceState } from '@/types/voice';

const ASSISTANT_ROLE: ChatRole = 'assistant';
const USER_ROLE: ChatRole = 'user';
const NETWORK_ERROR: ChatError = 'NETWORK_ERROR';
const UNKNOWN_ERROR: ChatError = 'UNKNOWN_ERROR';

function toChatRole(role: string): ChatRole {
    return role === ASSISTANT_ROLE ? ASSISTANT_ROLE : USER_ROLE;
}

function toTimeStamp(value: string): number {
    return Date.parse(value);
}

export function toChatMessage(dto: MessageDto): ChatMessage {
    return {
        id: dto.id,
        role: toChatRole(dto.role),
        content: dto.content,
        createdAt: toTimeStamp(dto.created_at),
    };
}

export function toChatSession(dto: SessionDto): ChatSession {
    return {
        id: dto.id,
        title: dto.title,
        messages: null,
        createdAt: toTimeStamp(dto.created_at),
        updatedAt: toTimeStamp(dto.updated_at),
        isDraft: false,
    };
}

export function toChatSessionDetail(dto: SessionDetailDto): ChatSession {
    return {
        ...toChatSession(dto),
        messages: dto.messages.map(toChatMessage),
    };
}

export function toVoiceState(value: string): VoiceState {
    const known: readonly string[] = VOICE_STATES;
    return known.includes(value) ? (value as VoiceState) : IDLE_VOICE_STATE;
}

export function toChatError(error: unknown): ChatError {
    if (!(error instanceof ApiError)) {
        return UNKNOWN_ERROR;
    }
    if (error.status === NETWORK_ERROR_STATUS) {
        return NETWORK_ERROR;
    }
    return error.code ?? UNKNOWN_ERROR;
}