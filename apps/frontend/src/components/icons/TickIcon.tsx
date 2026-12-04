import type { SVGProps } from 'react';

const TickIcon = (props: SVGProps<SVGSVGElement>) => {
    return (
        <svg viewBox="0 -0.5 25 25" fill="none" aria-hidden="true" {...props}>
            <path d="M5.5 12.5L10.167 17L19.5 8" stroke="currentColor" strokeWidth={1.5} strokeLinecap="round" strokeLinejoin="round" />
        </svg>
    );
};

export default TickIcon;