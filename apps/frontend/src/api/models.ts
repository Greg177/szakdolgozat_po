import { fetchJson, fetchNoContent } from '@/api/client'
import type { ModelsDto } from '@/api/types'

const MODELS_PATH = "/api/models"
const CURRENT_MODEL_PATH = "/api/models/current"
const MODELS_FOLDER_PATH= "/api/models/folder"

export async function fetchModels(): Promise<ModelsDto> {
    return fetchJson<ModelsDto>(MODELS_PATH);
}

export async function selectModel(name: string) {
    await fetchNoContent(CURRENT_MODEL_PATH, 'POST', { name });
}

export async function selectMoldelsFolder(path: string) {
    await fetchNoContent(MODELS_FOLDER_PATH, 'POST', { path });
}