import AddIcon from '@mui/icons-material/Add';
import { Button, Tab, Tabs, Typography } from '@mui/material';
import { useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router';
import { licencesApi } from '../../api/services';
import { type Column, DataTable } from '../../components/DataTable';
import { FilterBar, SearchBox, SelectFilter } from '../../components/FilterBar';
import { PageHeader } from '../../components/PageHeader';
import { ErrorState } from '../../components/States';
import { StatusChip } from '../../components/StatusChip';
import { useAuth } from '../../contexts/AuthContext';
import { useMasters } from '../../contexts/MastersContext';
import { useContractorOptions } from '../../hooks/useContractorOptions';
import { usePagedList } from '../../hooks/usePagedList';
import type { Licence, Renewal } from '../../types';
import { daysLeftLabel, fmtDate, fmtDateTime } from '../../utils/format';
import { LicenceDialog } from './LicenceDialogs';

export default function LicenceListPage() {
  const [params, setParams] = useSearchParams();
  const tab = params.get('tab') === 'renewals' ? 1 : 0;
  return (
    <>
      <PageHeader title="Licences" subtitle="Contract labour licences, validity and renewals" crumbs={[{ label: 'Licences' }]} />
      <Tabs value={tab} onChange={(_, v) => setParams(v ? { tab: 'renewals' } : {})} sx={{ mb: 2, borderBottom: 1, borderColor: 'divider' }}>
        <Tab label="Licences" />
        <Tab label="Renewal applications" />
      </Tabs>
      {tab === 0 ? <Licences /> : <Renewals />}
    </>
  );
}

function Licences() {
  const navigate = useNavigate();
  const { can, isContractor, user } = useAuth();
  const { options, allUnits } = useMasters();
  const contractors = useContractorOptions();
  const [create, setCreate] = useState(false);
  const list = usePagedList(licencesApi.list, { approval_status: '', validity: '', licence_type: '', unit_id: '', contractor_id: '' }, { sort: 'expiry_date', order: 'asc' });
  const columns: Column<Licence>[] = [
    { key: 'licence_number', label: 'Licence no.', sortable: true, render: (r) => <><Typography sx={{ fontWeight: 600, fontSize: 14 }}>{r.licence_number}</Typography><Typography variant="caption" color="text.secondary">{r.licence_type_label ?? r.licence_type}</Typography></> },
    { key: 'contractor_name', label: 'Contractor', hide: isContractor },
    { key: 'unit_name', label: 'Unit' },
    { key: 'approved_manpower', label: 'Manpower', align: 'right', render: (r) => `${r.deployed_count ?? 0} / ${r.approved_manpower}` },
    { key: 'expiry_date', label: 'Valid till', sortable: true, render: (r) => <><div>{fmtDate(r.expiry_date)}</div><Typography variant="caption" color={r.validity === 'EXPIRED' ? 'error' : r.validity === 'EXPIRING' ? 'warning.main' : 'text.secondary'}>{daysLeftLabel(r.days_to_expiry)}</Typography></> },
    { key: 'validity', label: 'Validity', render: (r) => <StatusChip status={r.validity} /> },
    { key: 'approval_status', label: 'Approval', sortable: true, render: (r) => <StatusChip status={r.approval_status} /> },
    { key: 'renewal', label: 'Renewal', render: (r) => r.open_renewal_status ? <StatusChip status={r.open_renewal_status} /> : '—' },
  ];
  const canCreate = isContractor && can('licence:create') && user?.contractor_status === 'ACTIVE';
  return (
    <>
      <FilterBar onReset={list.resetFilters}>
        <SearchBox value={list.state.search} onChange={list.setSearch} placeholder="Licence number…" />
        {!isContractor && <SelectFilter label="Contractor" value={list.state.filters.contractor_id} onChange={(v) => list.setFilter('contractor_id', v)} options={contractors} width={220} />}
        <SelectFilter label="Type" value={list.state.filters.licence_type} onChange={(v) => list.setFilter('licence_type', v)} options={options('LICENCE_TYPE').map((o) => ({ value: o.code, label: o.label }))} />
        <SelectFilter label="Unit" value={list.state.filters.unit_id} onChange={(v) => list.setFilter('unit_id', v)} options={allUnits.map((u) => ({ value: u.id, label: u.name }))} />
        <SelectFilter label="Validity" value={list.state.filters.validity} onChange={(v) => list.setFilter('validity', v)} options={['VALID', 'EXPIRING', 'EXPIRED', 'NOT_STARTED']} width={150} />
        <SelectFilter label="Approval" value={list.state.filters.approval_status} onChange={(v) => list.setFilter('approval_status', v)} options={['DRAFT', 'SUBMITTED', 'APPROVED', 'REJECTED']} width={150} />
        <span style={{ flex: 1 }} />
        {canCreate && <Button variant="contained" startIcon={<AddIcon />} onClick={() => setCreate(true)}>Add licence</Button>}
      </FilterBar>
      <ErrorState error={list.error} onRetry={list.reload} />
      <DataTable columns={columns} rows={list.rows} loading={list.loading} total={list.total} page={list.state.page}
        pageSize={list.state.pageSize} onPageChange={list.setPage} onPageSizeChange={list.setPageSize} sort={list.state.sort}
        order={list.state.order} onSort={list.setSort} rowKey={(r) => r.id} onRowClick={(r) => navigate(`/licences/${r.id}`)} />
      <LicenceDialog open={create} onClose={() => setCreate(false)} onSaved={(l) => navigate(`/licences/${l.id}`)} />
    </>
  );
}

function Renewals() {
  const navigate = useNavigate();
  const { isContractor } = useAuth();
  const list = usePagedList(licencesApi.renewals, { status: isContractor ? '' : 'SUBMITTED' }, { sort: 'submitted_at' });
  const columns: Column<Renewal>[] = [
    { key: 'previous_licence_number', label: 'Licence', render: (r) => <><Typography sx={{ fontWeight: 600, fontSize: 14 }}>{r.previous_licence_number}</Typography><Typography variant="caption" color="text.secondary">{r.licence_type} · {r.unit_name}</Typography></> },
    { key: 'contractor_name', label: 'Contractor', hide: isContractor },
    { key: 'current', label: 'Current validity', render: (r) => `${fmtDate(r.previous_issue_date)} → ${fmtDate(r.previous_expiry_date)}` },
    { key: 'new', label: 'Proposed', render: (r) => <><div>{r.new_licence_number}</div><Typography variant="caption" color="text.secondary">{fmtDate(r.new_issue_date)} → {fmtDate(r.new_expiry_date)} · {r.new_approved_manpower} workers</Typography></> },
    { key: 'status', label: 'Status', render: (r) => <StatusChip status={r.status} /> },
    { key: 'submitted_at', label: 'Submitted', sortable: true, render: (r) => fmtDateTime(r.submitted_at) },
  ];
  return (
    <>
      <FilterBar onReset={list.resetFilters}>
        <SelectFilter label="Status" value={list.state.filters.status} onChange={(v) => list.setFilter('status', v)} options={['DRAFT', 'SUBMITTED', 'APPROVED', 'REJECTED']} />
      </FilterBar>
      <ErrorState error={list.error} onRetry={list.reload} />
      <DataTable columns={columns} rows={list.rows} loading={list.loading} total={list.total} page={list.state.page}
        pageSize={list.state.pageSize} onPageChange={list.setPage} onPageSizeChange={list.setPageSize} sort={list.state.sort}
        order={list.state.order} onSort={list.setSort} rowKey={(r) => r.id} onRowClick={(r) => navigate(`/licences/${r.licence_id}`)} />
    </>
  );
}
