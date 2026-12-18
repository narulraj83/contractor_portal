/**
 * Axios client. The access token lives only in memory; the refresh token is an httpOnly
 * cookie scoped to /api/v1/auth. A 401 triggers one silent refresh and a retry.
 */
import axios, { AxiosError, type AxiosRequestConfig, type InternalAxiosRequestConfig } from 'axios';
import type { FieldError } from '../types';

export const API_BASE: string = import.meta.env.VITE_API_BASE ?? '/api/v1';

let accessToken: string | null = null;
let onSessionExpired: (() => void) | null = null;

export const setAccessToken = (token: string | null) => {
  accessToken = token;
};
export const getAccessToken = () => accessToken;
export const setSessionExpiredHandler = (fn: (() => void) | null) => {
  onSessionExpired = fn;
};

export class ApiError extends Error {
  status: number;
  code: string;
  details: unknown;

  constructor(status: number, code: string, message: string, details?: unknown) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }

  /** Field-level errors as a map, for showing next to form inputs. */
  get fieldErrors(): Record<string, string> {
    const out: Record<string, string> = {};
    if (Array.isArray(this.details)) {
      for (const d of this.details as FieldError[]) {
        if (d && typeof d === 'object' && 'field' in d && d.field) out[d.field] = d.message;
      }
    }
    return out;
  }
}

export function toApiError(error: unknown): ApiError {
  if (error instanceof ApiError) return error;
  if (axios.isAxiosError(error)) {
    const ax = error as AxiosError<{ error?: { code: string; message: string; details?: unknown } }>;
    const body = ax.response?.data?.error;
    if (body) return new ApiError(ax.response!.status, body.code, body.message, body.details);
    if (!ax.response) return new ApiError(0, 'network_error', 'Cannot reach the server. Check your connection.');
    return new ApiError(ax.response.status, 'http_error', ax.message);
  }
  return new ApiError(0, 'unknown', error instanceof Error ? error.message : 'Unexpected error');
}

export const api = axios.create({ baseURL: API_BASE, withCredentials: true, timeout: 60000 });

api.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  if (accessToken) config.headers.set('Authorization', `Bearer ${accessToken}`);
  return config;
});

let refreshing: Promise<string | null> | null = null;

export function refreshAccessToken(): Promise<string | null> {
  if (!refreshing) {
    refreshing = api
      .post<{ access_token: string }>('/auth/refresh', {})
      .then((r) => {
        setAccessToken(r.data.access_token);
        return r.data.access_token;
      })
      .catch(() => {
        setAccessToken(null);
        return null;
      })
      .finally(() => {
        refreshing = null;
      });
  }
  return refreshing;
}

api.interceptors.response.use(
  (r) => r,
  async (error: AxiosError) => {
    const original = error.config as (AxiosRequestConfig & { _retry?: boolean }) | undefined;
    const isAuthCall = original?.url?.includes('/auth/login') || original?.url?.includes('/auth/refresh');
    if (error.response?.status === 401 && original && !original._retry && !isAuthCall) {
      original._retry = true;
      const token = await refreshAccessToken();
      if (token) return api(original);
      onSessionExpired?.();
    }
    return Promise.reject(toApiError(error));
  },
);

/** Download a protected file through the authenticated client and save it. */
export async function downloadFile(url: string, fallbackName = 'download', params?: Record<string, unknown>) {
  const res = await api.get<Blob>(url, { responseType: 'blob', params });
  const cd = String(res.headers['content-disposition'] ?? '');
  const match = /filename\*=UTF-8''([^;]+)|filename="?([^";]+)"?/i.exec(cd);
  const name = decodeURIComponent(match?.[1] ?? match?.[2] ?? fallbackName);
  const href = URL.createObjectURL(res.data);
  const a = document.createElement('a');
  a.href = href;
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(href), 10000);
}

/** Fetch a protected file as an object URL (for inline preview). Caller must revoke it. */
export async function fetchObjectUrl(url: string, params?: Record<string, unknown>): Promise<string> {
  const res = await api.get<Blob>(url, { responseType: 'blob', params });
  return URL.createObjectURL(res.data);
}
