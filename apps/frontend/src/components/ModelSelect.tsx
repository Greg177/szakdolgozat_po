import { toChatError } from "@/api/mappers";
import { fetchModels, selectModel, selectMoldelsFolder } from "@/api/models";
import { InstallModelDto, ModelsDto } from "@/api/types";
import { ChatError } from "@/types/chat";
import { ChangeEvent, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import ErrorBanner from "@/components/ErrorBanner";
import FolderIcon from "@/components/icons/FolderIcon";


const BYTES_PER_GB = 1_000_000_000;

const ModelSelect = () => {
    const { t: translate, i18n } = useTranslation();
    const [catalog, setCatalog] = useState<ModelsDto | null>(null);
    const [error, setError] = useState<ChatError | null>(null);
    const [folderInvalid, setFolderInvalid] = useState(false);

    useEffect(() => {
        fetchModels()
            .then(setCatalog)
            .catch(() => setCatalog(null));
    }, []);

    if (catalog == null) {
        return null;
    }

    const selectedName = catalog.models.find((model) => model.name === catalog.current)?.name ?? '';

    const sizeFormat = new Intl.NumberFormat(i18n.language, {
        minimumFractionDigits: 1,
        maximumFractionDigits: 1,
    });

    const optionLabel = (model: InstallModelDto) =>
        translate(model.fits_in_vram ? 'MODEL.OPTION' : 'MODEL.OPTION_SLOW', {
            name: model.name,
            size: sizeFormat.format(model.size_bytes / BYTES_PER_GB),
        });

    const handleChange = async (event: ChangeEvent<HTMLSelectElement>) => {
        const name = event.target.value;

        try {
            await selectModel(name);
            setCatalog((previous) => previous && { ...previous, current: name });
            setError(null);
        } catch (selectError) {
            setError(toChatError(selectError));
        }
    };

    const handleFolderClick = async () => {
        const path = await window.electronAPI.chooseFolder();

        if (path === null) {
            return;
        }

        try {
            await selectMoldelsFolder(path);
            setCatalog(await fetchModels());
            setFolderInvalid(false);
            setError(null);
        } catch (folderError) {
            const chatError = toChatError(folderError);
            setFolderInvalid(chatError === 'VALIDATION_ERROR')
            setError(chatError === 'VALIDATION_ERROR' ? null : chatError);
        }
    };

    let content;

    if (catalog.models_dir === null) {
        content = <p className="text-sm text-ink-muted">{translate('MODEL.FOLDER_FIRST')}</p>;
    } else if (catalog.models.length === 0) {
        content = <p className="text-sm text-ink-muted">{translate('MODEL.NONE')}</p>;
    } else {
        content = (
            <select
                value={selectedName}
                onChange={(event) => void handleChange(event)}
                aria-label={translate('MODEL.LABEL')}
                className="min-w-0 flex-1 rounded-lg border border-edge bg-panel px-3 py-2 text-ink"
            >
                {selectedName === '' && (
                    <option value="" disabled>
                        {translate('MODEL.PLACEHOLDER')}
                    </option>
                )}
                {catalog.models.map((model) => (
                    <option key={model.name} value={model.name}>
                        {optionLabel(model)}
                    </option>
                ))}
            </select>
        );
    }

    return (
        <div className="flex shrink-0 flex-col gap-2">
            <span className="text-sm text-ink-muted">{translate('MODEL.LABEL')}</span>
            <div className="flex items-center gap-2">
                <button
                    type="button"
                    onClick={() => void handleFolderClick()}
                    aria-label={translate('MODEL.FOLDER')}
                    title={translate('MODEL.FOLDER')}
                    className="shrink-0 rounded-lg border border-edge bg-panel p-2 text-ink hover:bg-panel-hover"
                >
                    <FolderIcon className="h-5 w-5"/>
                </button>
                {content}
            </div>
            {folderInvalid && <p className="text-sm text-red-300">{translate('MODEL.FOLDER_INVALID')}</p>}
            {error !== null && <ErrorBanner error={error} onDismiss={() => setError(null)} />}
        </div>
    );
};

export default ModelSelect;