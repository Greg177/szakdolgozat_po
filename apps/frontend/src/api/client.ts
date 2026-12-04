import { API_BASE_URL, NETWORK_ERROR_STATUS } from '@/constants/api';
import type { ErrorCode, ErrorResponseDto, HttpMethod } from '@/api/types';

const NETWORK_ERROR_MESSAGE = 'Network request failed';
const JSON_CONTENT_TYPE = 'application/json';

export class ApiError extends Error {
    readonly status: number;
    readonly code: ErrorCode | null;

    constructor(message: string, status: number, code: ErrorCode | null) {
        super(message);
        this.name = 'ApiError';
        this.status = status;
        this.code = code;
    }
}

async function toApiError(response: Response): Promise<ApiError> {
    try {
        const body = (await response.json()) as ErrorResponseDto;
        return new ApiError(body.error.message, response.status, body.error.code);
    } catch {
        return new ApiError(response.statusText, response.status, null);
    }
}

async function sendRequest(
    path: string,
    method: HttpMethod,
    body?: unknown,
): Promise<Response> {
    let response: Response;

    try {
        response = await fetch(`${API_BASE_URL}${path}`, {
            method,
            headers: body === undefined ? undefined : { 'Content-Type': JSON_CONTENT_TYPE },
            body: body === undefined ? undefined : JSON.stringify(body),
        });
    } catch {
        throw new ApiError(NETWORK_ERROR_MESSAGE, NETWORK_ERROR_STATUS, null);
    }

    if (!response.ok) {
        throw await toApiError(response);
    }

    return response;
}

export async function fetchJson<T>(
    path: string,
    method: HttpMethod = 'GET',
    body?: unknown,
): Promise<T> {
    const response = await sendRequest(path, method, body);
    return (await response.json()) as T;
}

export async function fetchNoContent(path: string, method: HttpMethod, body?: unknown): Promise<void> {
    await sendRequest(path, method, body);
}