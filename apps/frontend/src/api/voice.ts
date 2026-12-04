import { fetchJson, fetchNoContent } from '@/api/client';
import { toVoiceState } from '@/api/mappers'
import type { DictationDto, VoiceStatusDto } from '@/api/types';
import type { VoiceState } from '@/types/voice';

const VOICE_STATUS_PATH = '/api/voice-status'
const DICTATION_PATH = '/api/voice/dictate'
const DICTATION_CANCEL_PATH = '/api/voice/dictate/cancel'
const WAKE_WORD_PATH = '/api/voice/wake-word'

export async function fetchVoiceState(): Promise<VoiceState> {
    const dto = await fetchJson<VoiceStatusDto>(VOICE_STATUS_PATH);
    return toVoiceState(dto.state);
}

export async function requestDictation(): Promise<string> {
    const dto = await fetchJson<DictationDto>(DICTATION_PATH, 'POST');
    return dto.text;
}

export async function cancelDictation(): Promise<void> {
    await fetchNoContent(DICTATION_CANCEL_PATH, 'POST');
}

export async function setWakeWordPaused(paused: boolean): Promise<void> {
    await fetchNoContent(WAKE_WORD_PATH, 'POST', { paused });
}