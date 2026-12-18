import type { AxiosAdapter, AxiosResponse, InternalAxiosRequestConfig } from 'axios';
import { api } from '../api/client';

export type Handler = (config: InternalAxiosRequestConfig) => { status: number; data?: unknown } | undefined;

/** Route table for the axios instance: "METHOD /path" → handler. Unmatched requests fail with 404. */
export function mockApi(routes: Record<string, Handler | { status: number; data?: unknown }>) {
  const calls: string[] = [];
  const adapter: AxiosAdapter = async (config) => {
    const path = (config.url ?? '').split('?')[0];
    const key = `${(config.method ?? 'get').toUpperCase()} ${path}`;
    calls.push(key);
    const route = routes[key];
    const res = typeof route === 'function' ? route(config) : route;
    const status = res?.status ?? 404;
    const response: AxiosResponse = {
      data: res?.data ?? (res ? {} : { error: { code: 'not_found', message: `No mock for ${key}` } }),
      status, statusText: String(status), headers: {}, config,
    };
    if (status >= 400) {
      const err = Object.assign(new Error(`Request failed with status code ${status}`), { isAxiosError: true, response, config, toJSON: () => ({}) });
      throw err;
    }
    return response;
  };
  api.defaults.adapter = adapter;
  return calls;
}
