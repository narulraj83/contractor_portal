import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { ActionDialog } from '../components/ActionDialog';
import { type Column, DataTable } from '../components/DataTable';
import { checkFile } from '../components/DocumentDialogs';
import { StatusChip } from '../components/StatusChip';
import { daysLeftLabel, fmtDate } from '../utils/format';

type Row = { id: number; name: string; status: string };
const cols: Column<Row>[] = [
  { key: 'name', label: 'Name', sortable: true },
  { key: 'status', label: 'Status', render: (r) => <StatusChip status={r.status} /> },
];

describe('DataTable', () => {
  it('renders rows, sorts and paginates', async () => {
    const onSort = vi.fn();
    const onPage = vi.fn();
    render(<DataTable columns={cols} rows={[{ id: 1, name: 'Ravi', status: 'UNDER_REVIEW' }]} total={45} page={1} pageSize={20} onSort={onSort} onPageChange={onPage} rowKey={(r) => r.id} />);
    expect(screen.getByText('Ravi')).toBeInTheDocument();
    expect(screen.getByText('Under Review')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Name' }));
    expect(onSort).toHaveBeenCalledWith('name');
    await userEvent.click(screen.getByRole('button', { name: /next page/i }));
    expect(onPage).toHaveBeenCalledWith(2);
  });
  it('shows the empty state', () => {
    render(<DataTable columns={cols} rows={[]} />);
    expect(screen.getByText('No records found')).toBeInTheDocument();
  });
});

describe('ActionDialog', () => {
  it('requires remarks before rejecting and passes them on', async () => {
    const onConfirm = vi.fn().mockResolvedValue(undefined);
    const onClose = vi.fn();
    render(<ActionDialog open title="Reject licence" confirmLabel="Reject" remarks="required" onClose={onClose} onConfirm={onConfirm} />);
    const button = screen.getByRole('button', { name: 'Reject' });
    expect(button).toBeDisabled();
    await userEvent.type(screen.getByLabelText(/Remarks/), 'Licence copy is unreadable');
    expect(button).toBeEnabled();
    await userEvent.click(button);
    expect(onConfirm).toHaveBeenCalledWith('Licence copy is unreadable');
    await waitFor(() => expect(onClose).toHaveBeenCalled());
  });
  it('shows the server error and stays open when the action fails', async () => {
    const onClose = vi.fn();
    render(<ActionDialog open title="Approve" confirmLabel="Approve" onClose={onClose} onConfirm={() => Promise.reject(new Error('Mandatory documents missing'))} />);
    await userEvent.click(screen.getByRole('button', { name: 'Approve' }));
    expect(await screen.findByText('Mandatory documents missing')).toBeInTheDocument();
    expect(onClose).not.toHaveBeenCalled();
  });
});

describe('upload checks and formatting', () => {
  it('rejects disallowed, empty and oversized files', () => {
    expect(checkFile(new File(['x'], 'run.exe'), null)).toMatch(/not allowed/);
    expect(checkFile(new File([], 'a.pdf'), null)).toBe('The file is empty');
    expect(checkFile(new File(['x'.repeat(2 * 1024 * 1024)], 'a.pdf'), null, 1)).toMatch(/larger than 1 MB/);
    expect(checkFile(new File(['x'], 'photo.png'), ['jpg', 'png'])).toBeNull();
    expect(checkFile(new File(['x'], 'scan.pdf'), ['jpg', 'png'])).toMatch(/Allowed: jpg, png/);
  });
  it('formats dates and expiry labels', () => {
    expect(fmtDate('2026-03-05')).toBe('05-Mar-2026');
    expect(daysLeftLabel(-3)).toBe('Expired 3 days ago');
    expect(daysLeftLabel(0)).toBe('Expires today');
    expect(daysLeftLabel(1)).toBe('1 day left');
  });
});
