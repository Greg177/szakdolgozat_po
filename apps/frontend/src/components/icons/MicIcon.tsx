import type { SVGProps } from 'react';

interface MicIconProps extends SVGProps<SVGSVGElement> {
    muted?: boolean;
}

const MicIcon = ({ muted = false, ...props }: MicIconProps) => {
    return (
        <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth={2}
            strokeLinecap="round"
            strokeLinejoin="round"
            aria-hidden="true"
            {...props}
        >
            <path d="M12 2a3 3 0 0 0-3 3v6a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3z" />
            <path d="M19 10v1a7 7 0 0 1-14 0v-1" />
            <line x1="12" y1="19" x2="12" y2="22" />
            <line x1="8" y1="22" x2="16" y2="22" />
            {muted ? <line x1="3" y1="3" x2="21" y2="21" /> : null}
        </svg>
    );
};

export default MicIcon;