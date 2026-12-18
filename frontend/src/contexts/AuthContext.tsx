import { createContext, type ReactNode, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { refreshAccessToken, setAccessToken, setSessionExpiredHandler } from '../api/client';
import { authApi } from '../api/services';
import type { Me } from '../types';

interface AuthState {
  user: Me | null;
  initialising: boolean;
  isContractor: boolean;
  can: (perm: string) => boolean;
  canAny: (...perms: string[]) => boolean;
  login: (username: string, password: string) => Promise<Me>;
  logout: () => Promise<void>;
  refreshMe: () => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);

// The refresh cookie is httpOnly, so the page can't see it. This flag (no token, no user data) only says
// "a session may exist", so a fresh visitor doesn't trigger a pointless 401 from /auth/refresh.
const SESSION_HINT = 'cssp.session';
const hint = {
  get: () => { try { return localStorage.getItem(SESSION_HINT) === '1'; } catch { return false; } },
  set: (on: boolean) => { try { if (on) localStorage.setItem(SESSION_HINT, '1'); else localStorage.removeItem(SESSION_HINT); } catch { /* storage unavailable */ } },
};

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<Me | null>(null);
  const [initialising, setInitialising] = useState(true);

  useEffect(() => {
    setSessionExpiredHandler(() => {
      setAccessToken(null);
      hint.set(false);
      setUser(null);
    });
    // Restore the session from the refresh cookie after a page reload.
    void (async () => {
      try {
        if (hint.get()) {
          if (await refreshAccessToken()) setUser(await authApi.me());
          else hint.set(false);
        }
      } catch {
        setUser(null);
      } finally {
        setInitialising(false);
      }
    })();
    return () => setSessionExpiredHandler(null);
  }, []);

  const login = useCallback(async (username: string, password: string) => {
    const tok = await authApi.login(username, password);
    setAccessToken(tok.access_token);
    hint.set(true);
    const me = await authApi.me();
    setUser(me);
    return me;
  }, []);

  const logout = useCallback(async () => {
    try {
      await authApi.logout();
    } finally {
      setAccessToken(null);
      hint.set(false);
      setUser(null);
    }
  }, []);

  const refreshMe = useCallback(async () => {
    setUser(await authApi.me());
  }, []);

  const value = useMemo<AuthState>(() => {
    const perms = new Set(user?.permissions ?? []);
    return {
      user, initialising, login, logout, refreshMe,
      isContractor: user?.user_type === 'CONTRACTOR',
      can: (p) => perms.has(p),
      canAny: (...ps) => ps.some((p) => perms.has(p)),
    };
  }, [user, initialising, login, logout, refreshMe]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
