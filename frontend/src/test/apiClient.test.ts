import { beforeEach, describe, expect, it, vi } from 'vitest';
import { getAccessToken, setAccessToken, setSessionExpiredHandler, toApiError } from '../api/client';
import { licencesApi, notificationsApi } from '../api/services';
import { mockApi } from './mockApi';

describe('API client', () => {
  beforeEach(() => {
    setAccessToken(null);
    setSessionExpiredHandler(null);
  });

  it('sends the bearer token and strips empty query params', async () => {
    setAccessToken('tok-1');
    let seen: { auth?: string; params?: unknown } = {};
    mockApi({ 'GET /licences': (c) => { seen = { auth: String(c.headers.Authorization), params: c.params }; return { status: 200, data: { items: [], total: 0, page: 1, page_size: 20 } }; } });
    await licencesApi.list({ validity: 'EXPIRING', unit_id: '', contractor_id: null });
    expect(seen.auth).toBe('Bearer tok-1');
    expect(seen.params).toEqual({ validity: 'EXPIRING' });
  });

  it('refreshes an expired access token once and retries the request', async () => {
    setAccessToken('expired');
    let attempts = 0;
    const calls = mockApi({
      'GET /notifications/unread-count': (c) => {
        attempts += 1;
        return String(c.headers.Authorization) === 'Bearer fresh' ? { status: 200, data: { count: 3 } } : { status: 401, data: { error: { code: 'unauthorized', message: 'Token expired' } } };
      },
      'POST /auth/refresh': { status: 200, data: { access_token: 'fresh', expires_in: 1800 } },
    });
    await expect(notificationsApi.unreadCount()).resolves.toEqual({ count: 3 });
    expect(attempts).toBe(2);
    expect(calls.filter((c) => c === 'POST /auth/refresh')).toHaveLength(1);
    expect(getAccessToken()).toBe('fresh');
  });

  it('signals session expiry when the refresh token is rejected', async () => {
    setAccessToken('expired');
    const expired = vi.fn();
    setSessionExpiredHandler(expired);
    mockApi({
      'GET /notifications/unread-count': { status: 401, data: { error: { code: 'unauthorized', message: 'Token expired' } } },
      'POST /auth/refresh': { status: 401, data: { error: { code: 'unauthorized', message: 'Session expired' } } },
    });
    await expect(notificationsApi.unreadCount()).rejects.toBeTruthy();
    expect(expired).toHaveBeenCalled();
  });

  it('maps the error envelope to ApiError with field errors', async () => {
    setAccessToken('tok');
    mockApi({
      'POST /licences': { status: 422, data: { error: { code: 'validation_failed', message: 'Please correct the highlighted fields.', details: [{ field: 'licence_number', message: 'Licence number already exists' }] } } },
    });
    const err = toApiError(await licencesApi.create({}).catch((e) => e));
    expect(err.status).toBe(422);
    expect(err.code).toBe('validation_failed');
    expect(err.fieldErrors).toEqual({ licence_number: 'Licence number already exists' });
  });
});
