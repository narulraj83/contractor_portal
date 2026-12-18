import AddIcon from '@mui/icons-material/Add';
import { Button, LinearProgress, Typography } from '@mui/material';
import { useState } from 'react';
import { useNavigate } from 'react-router';
import { workOrdersApi } from '../../api/services';
import { type Column, DataTable } from '../../components/DataTable';
import { DateFilter, FilterBar, SearchBox, SelectFilter } from '../../components/FilterBar';
import { PageHeader } from '../../components/PageHeader';
import { ErrorState } from '../../components/States';
import { StatusChip } from '../../components/StatusChip';
import { useAuth } from '../../contexts/AuthContext';
import { useMasters } from '../../contexts/MastersContext';
import { useContractorOptions } from '../../hooks/useContractorOptions';
import { usePagedList } from '../../hooks/usePagedList';
import type { WorkOrder } from '../../types';
import { daysLeftLabel, fmtDate } from '../../utils/format';
import { WorkOrderDialog } from './WorkOrderDialogs';

export const WO_STATUSES = ['CREATED', 'ASSIGNED', 'ACKNOWLEDGED', 'ACTIVE', 'COMPLETED', 'CLOSED'];

export default function WorkOrderListPage() {
  const navigate = useNavigate();
  const { can, isContractor } = useAuth();
  const { allUnits } = useMasters();
  const contractors = useContractorOptions();
  const [create, setCreate] = useState(false);
  const list = usePagedList(workOrdersApi.list, { status: '', validity: '', unit_id: '', contractor_id: '', date_from: '', date_to: '' }, { sort: 'end_date', order: 'asc' });
  const columns: Column<WorkOrder>[] = [
    { key: 'work_order_number', label: 'Work order', sortable: true, render: (r) => <><Typography sx={{ fontWeight: 600, fontSize: 14 }}>{r.work_order_number}</Typography><Typography variant="caption" color="text.secondary" sx={{ display: 'block', maxWidth: 280 }} noWrap>{r.work_description}</Typography></> },
    { key: 'contractor_name', label: 'Contractor', hide: isContractor, render: (r) => r.contractor_name ?? '— Unassigned —' },
    { key: 'unit_name', label: 'Unit' },
    { key: 'period', label: 'Period', render: (r) => <><div>{fmtDate(r.start_date)} → {fmtDate(r.end_date)}</div>{r.days_to_expiry !== null && ['ACTIVE', 'ACKNOWLEDGED', 'ASSIGNED'].includes(r.status) && <Typography variant="caption" color={r.validity === 'EXPIRED' ? 'error' : r.validity === 'EXPIRING' ? 'warning.main' : 'text.secondary'}>{daysLeftLabel(r.days_to_expiry)}</Typography>}</> },
    { key: 'manpower', label: 'Deployed / approved', render: (r) => (
      <><Typography variant="body2">{r.deployed_count} / {r.approved_manpower}</Typography><LinearProgress variant="determinate" value={Math.min(100, (r.deployed_count / Math.max(1, r.approved_manpower)) * 100)} sx={{ height: 4, borderRadius: 2, width: 90 }} /></>
    ) },
    { key: 'status', label: 'Status', sortable: true, render: (r) => <StatusChip status={r.status} /> },
  ];
  return (
    <>
      <PageHeader title="Work orders" subtitle="Assignments, acknowledgement and manpower" crumbs={[{ label: 'Work orders' }]}
        actions={!isContractor && can('work_order:create') && <Button variant="contained" startIcon={<AddIcon />} onClick={() => setCreate(true)}>Create work order</Button>} />
      <FilterBar onReset={list.resetFilters}>
        <SearchBox value={list.state.search} onChange={list.setSearch} placeholder="Number or description…" />
        {!isContractor && <SelectFilter label="Contractor" value={list.state.filters.contractor_id} onChange={(v) => list.setFilter('contractor_id', v)} options={contractors} width={220} />}
        <SelectFilter label="Unit" value={list.state.filters.unit_id} onChange={(v) => list.setFilter('unit_id', v)} options={allUnits.map((u) => ({ value: u.id, label: u.name }))} />
        <SelectFilter label="Status" value={list.state.filters.status} onChange={(v) => list.setFilter('status', v)} options={isContractor ? WO_STATUSES.slice(1) : WO_STATUSES} width={160} />
        <SelectFilter label="Validity" value={list.state.filters.validity} onChange={(v) => list.setFilter('validity', v)} options={['CURRENT', 'EXPIRING', 'EXPIRED', 'HISTORICAL']} width={150} />
        <DateFilter label="Running from" value={list.state.filters.date_from} onChange={(v) => list.setFilter('date_from', v)} />
        <DateFilter label="Running to" value={list.state.filters.date_to} onChange={(v) => list.setFilter('date_to', v)} />
      </FilterBar>
      <ErrorState error={list.error} onRetry={list.reload} />
      <DataTable columns={columns} rows={list.rows} loading={list.loading} total={list.total} page={list.state.page}
        pageSize={list.state.pageSize} onPageChange={list.setPage} onPageSizeChange={list.setPageSize} sort={list.state.sort}
        order={list.state.order} onSort={list.setSort} rowKey={(r) => r.id} onRowClick={(r) => navigate(`/work-orders/${r.id}`)} />
      <WorkOrderDialog open={create} onClose={() => setCreate(false)} onSaved={(w) => navigate(`/work-orders/${w.id}`)} />
    </>
  );
}
