import { Navigate, Outlet, useLocation } from 'react-router';
import { LoadingState } from '../components/States';
import { useAuth } from '../contexts/AuthContext';
import { ForbiddenPage } from '../pages/ErrorPages';

/** Requires a signed-in user; otherwise redirects to /login keeping the target. */
export function RequireAuth() {
  const { user, initialising } = useAuth();
  const location = useLocation();
  if (initialising) return <LoadingState label="Restoring session…" minHeight={400} />;
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  return <Outlet />;
}

/** Page-level permission + user-type guard (the API enforces the same rules server-side). */
export function Guard({ perms = [], userType, children }: { perms?: string[]; userType?: 'CONTRACTOR' | 'CLMS'; children: React.ReactNode }) {
  const { user, canAny } = useAuth();
  if (!user) return null;
  if (userType && user.user_type !== userType) return <ForbiddenPage />;
  if (perms.length && !canAny(...perms)) return <ForbiddenPage />;
  return <>{children}</>;
}
