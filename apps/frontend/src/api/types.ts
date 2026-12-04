export type HttpMethod = 'GET' | 'POST' | 'PATCH' | 'DELETE';

export type ErrorCode =
  | 'SESSION_NOT_FOUND'
  | 'NOT_FOUND'
  | 'VALIDATION_ERROR'
  | 'INTERNAL_ERROR'
  | 'HTTP_ERROR';

export interface ErrorDetailDto {
    code: ErrorCode;
    message: string;
}

export interface ErrorResponseDto {
    error: ErrorDetailDto;
}

export interface MessageDto {
    id: string;
    role: string;
    content: string;
    input_mode: string | null;
    created_at: string;
}

export interface SessionDto {
    id: string;
    title: string;
    source: string;
    created_at: string;
    updated_at: string;
}

export interface SessionDetailDto extends SessionDto {
    messages: MessageDto[];
}

export interface ChatRequestDto {
    message: string;
    session_id: string | null;
}

export interface ChatResponseDto {
    reply: string;
    session_id: string;
}

export interface SessionRenameDto {
    title: string;
}

export interface ActiveSessionDto {
    session_id: string | null;
}

export interface VoiceStatusDto {
    state: string;
    last_transcript: string | null;
    last_response: string | null;
    wake_word_paused: boolean;
}

export interface DictationDto {
    text: string;
}

export interface InstallModelDto {
    name: string;
    size_bytes: number;
    fits_in_vram: boolean;
}

export interface ModelsDto {
    current: string | null;
    models: InstallModelDto[];
    models_dir: string | null;
}