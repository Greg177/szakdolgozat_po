import { useEffect, useRef } from 'react';

interface ConfirmDialogProps {
    message: string;
    confirmLabel: string;
    cancelLabel: string;
    onConfirm: () => void;
    onCancel: () => void;
}

function ConfirmDialog({
    message,
    confirmLabel,
    cancelLabel,
    onConfirm,
    onCancel,
}: ConfirmDialogProps) {
    const dialogRef = useRef<HTMLDialogElement>(null);

    useEffect(() => {
        dialogRef.current?.showModal();
    }, []);

    return (
        <dialog
            ref={dialogRef}
            onCancel={onCancel}
            className="fixed inset-0 m-auto rounded-lg bg-panel p-6 shadow-lg backdrop:bg-black/50"
        >
            <div className="flex flex-col gap-4">
                <p className="text-ink">{message}</p>
                <div className="flex justify-center gap-2">
                    <button
                        onClick={onCancel}
                        className="rounded-lg bg-panel-hover px-4 py-2 text-ink hover:bg-panel"
                    >
                        {cancelLabel}
                    </button>
                    <button
                        onClick={onConfirm}
                        className="rounded-lg bg-accent px-4 py-2 font-semibold text-ink hover:bg-accent-hover"
                    >
                        {confirmLabel}
                    </button>
                </div>
            </div>
        </dialog>
    )
}

export default ConfirmDialog