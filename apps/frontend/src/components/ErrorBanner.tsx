import { useTranslation } from 'react-i18next';
import CloseIcon from '@/components/icons/CloseIcon';
import type { ChatError } from '@/types/chat';

const ERROR_TRANSLATION_KEYS: Record<ChatError, string> = {
    SESSION_NOT_FOUND: 'ERROR.SESSION_NOT_FOUND',
    NOT_FOUND: 'ERROR.NOT_FOUND',
    VALIDATION_ERROR: 'ERROR.VALIDATION_ERROR',
    INTERNAL_ERROR: 'ERROR.INTERNAL_ERROR',
    HTTP_ERROR: 'ERROR.HTTP_ERROR',
    NETWORK_ERROR: 'ERROR.NETWORK_ERROR',
    UNKNOWN_ERROR: 'ERROR.UNKNOWN_ERROR',
};

interface ErrorBannerProps {
    error: ChatError;
    onDismiss: () => void;
}

const ErrorBanner = ({ error, onDismiss }: ErrorBannerProps) => {
    const { t: translate } = useTranslation();

    return (
        <div
            role="alert"
            className="flex shrink-0 items-center gap-2 border-b border-red-900 bg-red-950 px-3 py-2 text-sm text-red-200"
        >
            <span className="min-w-0 flex-1">{translate(ERROR_TRANSLATION_KEYS[error])}</span>
            <button
                type="button"
                onClick={onDismiss}
                aria-label={translate('ERROR.DISMISS')}
                className="flex shrink-0 items-center rounded p-1 hover:bg-red-900"
            >
                <CloseIcon className="h-4 w-4" />
            </button>
        </div>        
    );
};

export default ErrorBanner;