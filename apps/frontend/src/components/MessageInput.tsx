import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { cancelDictation, requestDictation } from '@/api/voice';
import { useChat } from '@/store/ChatContext';
import { useVoiceState } from '@/store/VoiceStateContext';
import MicIcon from '@/components/icons/MicIcon'
import SendIcon from '@/components/icons/SendIcon'

import type { ChangeEvent, KeyboardEvent } from 'react';
import type { VoiceState } from '@/types/voice';

const MIC_STATE_CLASSES: Record<VoiceState, string> = {
    idle: 'bg-panel text-ink-muted',
    listening: 'bg-panel text-ink',
    recording: 'bg-accent text-ink animate-pulse',
    processing: 'bg-panel text-ink animate-pulse',
    speaking: 'bg-panel text-ink'
};

const MIC_LABEL_KEYS: Record<VoiceState, string> = {
    idle: 'VOICE.IDLE',
    listening: 'VOICE.LISTENING',
    recording: 'VOICE.RECORDING',
    processing: 'VOICE.PROCESSING',
    speaking: 'VOICE.ANSWERING',
};

const MessageInput = () => {
    const { t: translate } = useTranslation();
    const { state, sendMessage } = useChat();
    const [value, setValue] = useState('');
    const voiceState = useVoiceState();
    const [isDictating, setIsDictating] = useState(false);

    const submit = () => {
        const content = value.trim();

        if (state.isSending) {
            return;
        }

        if (content === '') {
            return;
        }
        sendMessage(content);
        setValue('');
    };

    const handleChange = (event: ChangeEvent<HTMLTextAreaElement>) => {
        setValue(event.target.value);
    };

    const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
        if (event.key === 'Enter' && !event.shiftKey) {
            event.preventDefault();
            submit();
        }
    };

    const startDictation = () => {
        if (isDictating) {
            return;
        }

        setIsDictating(true);

        void (async () => {
            try {
                const dictated = (await requestDictation()).trim();

                if (dictated !== '') {
                    setValue((previous) => (previous === '' ? dictated : `${previous} ${dictated}`));
                }
            } finally {
                setIsDictating(false);
            }
        })();
    };

    const handleMicClick = () => {
        if (isDictating) {
            void cancelDictation().catch(() => undefined);
            return;
        }

        startDictation();
    };

    const isSendingDisabled = state.isSending || value.trim() === '';

    const isMicDisabled = !isDictating && voiceState !== 'listening';

    const micLabel = isDictating
        ? translate('CHAT.VOICE_INPUT_STOP')
        : voiceState === 'listening'
            ? translate('CHAT.VOICE_INPUT')
            : translate(MIC_LABEL_KEYS[voiceState]);

    const micStateClasses = MIC_STATE_CLASSES[voiceState];

    return (
        <div className="flex items-end gap-2 border-t border-edge p-3">
            <textarea
                value={value}
                onChange={handleChange}
                onKeyDown={handleKeyDown}
                placeholder={translate('CHAT.INPUT_PLACEHOLDER')}
                rows={1}
                className="max-h-25 min-h-0 flex-1 resize-none field-sizing-content overflow-y-auto rounded-lg bg-panel px-3 py-2 text-sm text-ink outline-none"
            />
            <button
                type="button"
                onClick={handleMicClick}
                disabled={isMicDisabled}
                aria-label={micLabel}
                title={micLabel}
                className={`flex items-center justify-center rounded-lg p-2 transition ${micStateClasses}`}
            >
                <MicIcon className="h-5 w-5" muted={voiceState === 'idle'} />
            </button>
            <button
                type="button"
                onClick={submit}
                disabled={isSendingDisabled}
                aria-label={translate('CHAT.SEND')}
                title={translate('CHAT.SEND')}
                className="flex items-center justify-center rounded-lg bg-accent p-2 text-ink hover:bg-accent-hover"
            >
                <SendIcon className="h-5 w-5" />
            </button>
        </div>
    );
};

export default MessageInput;