import { CssBaseline, ThemeProvider } from '@mui/material';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { beforeEach, describe, expect, it } from 'vitest';
import { setAccessToken } from '../api/client';
import { AuthProvider } from '../contexts/AuthContext';
import { MastersProvider } from '../contexts/MastersContext';
import { ToastProvider } from '../contexts/ToastContext';
import { routes } from '../routes/AppRouter';
import { theme } from '../theme';
import { contractorAdmin, contractorDashboard } from './fixtures';
import { mockApi } from './mockApi';

function renderApp(path: string) {
  const router = createMemoryRouter(routes, { initialEntries: [path] });
  render(
    <ThemeProvider theme={theme}><CssBaseline />
      <ToastProvider><AuthProvider><MastersProvider><RouterProvider router={router} /></MastersProvider></AuthProvider></ToastProvider>
    </ThemeProvider>,
  );
  return router;
}

const common = {
  'GET /masters/org-tree': { status: 200, data: [] },
  'GET /masters/lookups': { status: 200, data: [] },
  'GET /notifications/unread-count': { status: 200, data: { count: 2 } },
};

describe('sign-in workflow', () => {
  beforeEach(() => {
    setAccessToken(null);
    localStorage.clear();
  });

  it('redirects to login, signs in and lands on the dynamic contractor dashboard', async () => {
    let loggedIn = false;
    const calls = mockApi({
      ...common,
      'POST /auth/refresh': () => (loggedIn ? { status: 200, data: { access_token: 't2' } } : { status: 401, data: { error: { code: 'unauthorized', message: 'No session' } } }),
      'POST /auth/login': (c) => {
        const body = JSON.parse(String(c.data));
        if (body.password !== 'Correct-pass-2026') return { status: 401, data: { error: { code: 'unauthorized', message: 'Invalid username or password.' } } };
        loggedIn = true;
        return { status: 200, data: { access_token: 't1', expires_in: 1800 } };
      },
      'GET /auth/me': { status: 200, data: contractorAdmin },
      'GET /dashboard/contractor': { status: 200, data: contractorDashboard },
    });
    const router = renderApp('/dashboard');
    expect(await screen.findByRole('heading', { name: 'Sign in' })).toBeInTheDocument();
    expect(router.state.location.pathname).toBe('/login');

    // client-side validation
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }));
    expect(await screen.findByText('Username is required')).toBeInTheDocument();

    // wrong password → server message
    await userEvent.type(screen.getByLabelText('Username'), 'lakshmi.admin');
    await userEvent.type(screen.getByLabelText('Password'), 'wrong-pass-1');
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }));
    expect(await screen.findByText('Invalid username or password.')).toBeInTheDocument();

    await userEvent.clear(screen.getByLabelText('Password'));
    await userEvent.type(screen.getByLabelText('Password'), 'Correct-pass-2026');
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }));

    expect(await screen.findByText('Welcome, Sri Lakshmi Facility Services', {}, { timeout: 4000 })).toBeInTheDocument();
    expect(router.state.location.pathname).toBe('/dashboard');
    // cards come from the API response, not hardcoded values
    expect(screen.getByTestId('stat-Active employees')).toHaveTextContent('13');
    expect(screen.getByTestId('stat-Pending documents')).toHaveTextContent('5');
    expect(screen.getByText('1 work order(s) awaiting your acknowledgement')).toBeInTheDocument();
    const nav = screen.getByRole('navigation', { name: 'Main navigation' });
    expect(within(nav).getByText('Company Registration')).toBeInTheDocument();
    expect(within(nav).queryByText('Contractors')).not.toBeInTheDocument();
    await waitFor(() => expect(screen.getByLabelText('Notifications (2 unread)')).toBeInTheDocument());
    expect(calls).toContain('GET /dashboard/contractor');
    // a first visit (no session hint) must not probe /auth/refresh
    expect(calls).not.toContain('POST /auth/refresh');
    expect(localStorage.getItem('cssp.session')).toBe('1');
  });

  it('restores the session from the refresh cookie and blocks CLMS-only pages for contractors', async () => {
    localStorage.setItem('cssp.session', '1');
    mockApi({
      ...common,
      'POST /auth/refresh': { status: 200, data: { access_token: 't3' } },
      'GET /auth/me': { status: 200, data: contractorAdmin },
    });
    renderApp('/admin/settings');
    expect(await screen.findByText('Access denied', {}, { timeout: 4000 })).toBeInTheDocument();
  });
});
