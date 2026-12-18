import { Typography } from '@mui/material';
import { useNavigate } from 'react-router';
import { contractorsApi } from '../../api/services';
import { type Column, DataTable } from '../../components/DataTable';
import { DateFilter, FilterBar, SearchBox, SelectFilter } from '../../components/FilterBar';
import { PageHeader } from '../../components/PageHeader';
import { ErrorState } from '../../components/States';
import { StatusChip } from '../../components/StatusChip';
import { useMasters } from '../../contexts/MastersContext';
import { usePagedList } from '../../hooks/usePagedList';
import type { ContractorListItem } from '../../types';
import { fmtDate } from '../../utils/format';

const STATUSES = ['DRAFT', 'SUBMITTED', 'UNDER_REVIEW', 'APPROVED', 'REJECTED', 'ACTIVE', 'INACTIVE'];

export default function ContractorListPage() {
  const navigate = useNavigate();
  const { allUnits } = useMasters();
  const list = usePagedList(contractorsApi.list, { status: '', unit_id: '', date_from: '', date_to: '' }, { sort: 'created_at' });
  const columns: Column<ContractorListItem>[] = [
    { key: 'reference_no', label: 'Reference', sortable: true, render: (r) => <Typography sx={{ fontSize: 14, fontWeight: 600 }}>{r.reference_no}</Typography> },
    { key: 'name', label: 'Contractor', sortable: true, render: (r) => <><div>{r.name}</div><Typography variant="caption" color="text.secondary">{r.pan ?? ''}</Typography></> },
    { key: 'contact_person', label: 'Contact', render: (r) => <><div>{r.contact_person ?? '—'}</div><Typography variant="caption" color="text.secondary">{r.contact_mobile ?? ''}</Typography></> },
    { key: 'units', label: 'Units', render: (r) => r.units.join(', ') || '—' },
    { key: 'status', label: 'Status', sortable: true, render: (r) => <StatusChip status={r.status} /> },
    { key: 'submitted_at', label: 'Submitted', sortable: true, render: (r) => fmtDate(r.submitted_at) },
    { key: 'created_at', label: 'Created', sortable: true, render: (r) => fmtDate(r.created_at) },
  ];
  return (
    <>
      <PageHeader title="Contractors" subtitle="Registrations, approvals and contractor master" crumbs={[{ label: 'Contractors' }]} />
      <FilterBar onReset={list.resetFilters}>
        <SearchBox value={list.state.search} onChange={list.setSearch} placeholder="Name, reference, PAN, GSTIN…" />
        <SelectFilter label="Status" value={list.state.filters.status} onChange={(v) => list.setFilter('status', v)} options={STATUSES} />
        <SelectFilter label="Unit" value={list.state.filters.unit_id} onChange={(v) => list.setFilter('unit_id', v)} options={allUnits.map((u) => ({ value: u.id, label: u.name }))} />
        <DateFilter label="Created from" value={list.state.filters.date_from} onChange={(v) => list.setFilter('date_from', v)} />
        <DateFilter label="Created to" value={list.state.filters.date_to} onChange={(v) => list.setFilter('date_to', v)} />
      </FilterBar>
      <ErrorState error={list.error} onRetry={list.reload} />
      <DataTable columns={columns} rows={list.rows} loading={list.loading} total={list.total} page={list.state.page}
        pageSize={list.state.pageSize} onPageChange={list.setPage} onPageSizeChange={list.setPageSize} sort={list.state.sort}
        order={list.state.order} onSort={list.setSort} rowKey={(r) => r.id} onRowClick={(r) => navigate(`/admin/contractors/${r.id}`)} />
    </>
  );
}
