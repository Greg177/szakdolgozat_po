import { VoiceState } from '@/types/voice';
import { IDLE_VOICE_STATE } from '@/types/voice';

import type { Ref } from 'react';

interface WaveBubbleProps {
    ref?: Ref<HTMLDivElement>;
    state?: VoiceState;
}

const WaveBubble = ({ ref, state = IDLE_VOICE_STATE }: WaveBubbleProps) => {
    return (
        <div ref={ref} className="orb" data-state={state}>
            <span className="orb__ripple" />
            <span className="orb__ripple" />
            <span className="orb__ripple" />
            <span className="orb__core" />
            <span className="orb__label">O</span>
        </div>
    );
};

export default WaveBubble;