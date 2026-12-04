export enum VoiceState {
    Idle = 'idle',
    Listening = 'listening',
    Recording = 'recording',
    Processing = 'processing',
    Speaking = 'speaking',
}

export const IDLE_VOICE_STATE = VoiceState.Idle;
export const VOICE_STATES = Object.values(VoiceState) as readonly VoiceState[];