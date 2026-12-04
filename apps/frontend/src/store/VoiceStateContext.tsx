import { createContext, useContext, useEffect, useRef, useState } from 'react';
import { fetchVoiceState } from '@/api/voice';
import { VOICE_POLL_INTERVAL_MS } from '@/constants/ui';
import { IDLE_VOICE_STATE } from '@/types/voice';

import type { VoiceState } from '@/types/voice';
import type { ReactNode } from 'react';

const VoiceStateContext = createContext<VoiceState>(IDLE_VOICE_STATE);

interface VoiceStateProviderProps {
    children: ReactNode;
    poll?: () => Promise<VoiceState>;
    intervalMs?: number;
}

export const VoiceStateProvider = ({
    children,
    poll = fetchVoiceState,
    intervalMs = VOICE_POLL_INTERVAL_MS,
}: VoiceStateProviderProps) => {
    const [state, setState] = useState<VoiceState>(IDLE_VOICE_STATE);
    const inFlight = useRef(false);

    useEffect(() => {
        let cancelled = false;

        const tick = async (): Promise<void> => {
            if (inFlight.current) {
                return;
            }

            inFlight.current = true;

            try {
                const next = await poll();

                if (!cancelled) {
                    setState(next);
                }
            } catch {
                if (!cancelled) {
                    setState(IDLE_VOICE_STATE);
                }
            } finally {
                inFlight.current = false;
            }
        };

        void tick();
        const timer = window.setInterval(() => void tick(), intervalMs);

        return () => {
            cancelled = true;
            window.clearInterval(timer);
        };
    }, [poll, intervalMs]);

    return <VoiceStateContext.Provider value={state}>{children}</VoiceStateContext.Provider>;
}

export function useVoiceState(): VoiceState {
    return useContext(VoiceStateContext)
}