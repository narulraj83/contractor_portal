import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { describe, expect, it, vi } from 'vitest';
import { visibleNav } from '../routes/navigation';
import type { Me } from '../types';
import { clmsAdmin, clmsViewer, contractorAdmin, docCoordinator } from './fixtures';

const labels = (me: Me) => visibleNav(me.user_type, (p) => me.permissions.includes(p)).map((i) => i.label);

describe('role-based navigation', () => {
  it('contractor admin sees contractor menus only', () => {
    const l = labels(contractorAdmin);
    expect(l).toEqual(expect.arrayContaining(['Dashboard', 'Company Registration', 'Licences', 'Work Orders', 'Employees', 'Documents', 'Reports', 'Users']));
    expect(l).not.toContain('Contractors');
    expect(l).not.toContain('Settings');
    expect(l).not.toContain('Audit Logs');
  });
  it('document coordinator has no user management menu', () => {
    const l = labels(docCoordinator);
    expect(l).toEqual(expect.arrayContaining(['Documents', 'Licences', 'Employees']));
    expect(l).not.toContain('Users');
  });
  it('CLMS viewer gets the admin portal without administration menus', () => {
    const l = labels(clmsViewer);
    expect(l).toContain('Contractors');
    expect(l).not.toContain('Company Registration');
    expect(l).not.toContain('Users');
    expect(l).not.toContain('Settings');
  });
  it('CLMS admin sees administration menus', () => {
    expect(labels(clmsAdmin)).toEqual(expect.arrayContaining(['Users', 'Masters', 'Settings', 'Audit Logs']));
  });
});

describe('page guard', () => {
  it('blocks pages the role cannot use', async () => {
    vi.resetModules();
    vi.doMock('../contexts/AuthContext', () => ({
      useAuth: () => ({ user: docCoordinator, canAny: (...p: string[]) => p.some((x) => docCoordinator.permissions.includes(x)) }),
    }));
    const { Guard } = await import('../routes/guards');
    const { unmount } = render(<MemoryRouter><Guard perms={['user:manage']}><div>Employee list</div></Guard></MemoryRouter>);
    expect(screen.getByText('Access denied')).toBeInTheDocument();
    expect(screen.queryByText('Employee list')).not.toBeInTheDocument();
    unmount();
    render(<MemoryRouter><Guard perms={['document:view']}><div>Documents</div></Guard></MemoryRouter>);
    expect(screen.getByText('Documents')).toBeInTheDocument();
    render(<MemoryRouter><Guard userType="CLMS"><div>Admin only</div></Guard></MemoryRouter>);
    expect(screen.queryByText('Admin only')).not.toBeInTheDocument();
    vi.doUnmock('../contexts/AuthContext');
  });
});
