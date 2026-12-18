import { Box, Chip, Dialog, DialogContent, DialogTitle, Tab, Tabs, Typography } from '@mui/material';
import { useState } from 'react';
import { adminApi } from '../../api/services';
import { type Column, DataTable } from '../../components/DataTable';
import { DateFilter, FilterBar, SearchBox, SelectFilter } from '../../components/FilterBar';
import { PageHeader } from '../../components/PageHeader';
import { ErrorState } from '../../components/States';
import { usePagedList } from '../../hooks/usePagedList';
import type { AuditLog, LoginHistory } from '../../types';
import { fmtDateTime, titleCase } from '../../utils/format';

const ENTITIES = ['contractor', 'licence', 'licence_renewal', 'work_order', 'employee', 'document', 'user', 'system_setting', 'report'];

export default function AuditPage() {
  const [tab, setTab] = useState(0);
  return (
    <>
      <PageHeader title="Audit logs" subtitle="Who changed what, and sign-in history" crumbs={[{ label: 'Audit logs' }]} />
      <Tabs value={tab} onChange={(_, v) => setTab(v)} sx={{ mb: 2, borderBottom: 1, borderColor: 'divider' }}>
        <Tab label="Activity" /><Tab label="Login history" />
      </Tabs>
      {tab === 0 ? <Activity /> : <Logins />}
    </>
  );
}

function Activity() {
  const [detail, setDetail] = useState<AuditLog | null>(null);
  const list = usePagedList(adminApi.auditLogs, { entity_type: '', date_from: '', date_to: '' }, { sort: 'created_at', pageSize: 50 });
  const columns: Column<AuditLog>[] = [
    { key: 'created_at', label: 'When', sortable: true, render: (a) => fmtDateTime(a.created_at) },
    { key: 'username', label: 'User', render: (a) => a.username ?? 'system' },
    { key: 'action', label: 'Action', sortable: true, render: (a) => <Chip size="small" variant="outlined" label={titleCase(a.action)} /> },
    { key: 'entity_type', label: 'Record', render: (a) => `${titleCase(a.entity_type)}${a.entity_id ? ` #${a.entity_id}` : ''}` },
    { key: 'summary', label: 'Summary' },
    { key: 'ip_address', label: 'IP' },
  ];
  return (
    <>
      <FilterBar onReset={list.resetFilters}>
        <SearchBox value={list.state.search} onChange={list.setSearch} placeholder="Summary or username…" />
        <SelectFilter label="Record type" value={list.state.filters.entity_type} onChange={(v) => list.setFilter('entity_type', v)} options={ENTITIES} />
        <DateFilter label="From" value={list.state.filters.date_from} onChange={(v) => list.setFilter('date_from', v)} />
        <DateFilter label="To" value={list.state.filters.date_to} onChange={(v) => list.setFilter('date_to', v)} />
      </FilterBar>
      <ErrorState error={list.error} onRetry={list.reload} />
      <DataTable dense columns={columns} rows={list.rows} loading={list.loading} total={list.total} page={list.state.page}
        pageSize={list.state.pageSize} onPageChange={list.setPage} onPageSizeChange={list.setPageSize} sort={list.state.sort}
        order={list.state.order} onSort={list.setSort} rowKey={(a) => a.id} onRowClick={(a) => a.changes && setDetail(a)} />
      <Dialog open={!!detail} onClose={() => setDetail(null)} maxWidth="md" fullWidth>
        <DialogTitle>Change details</DialogTitle>
        <DialogContent>
          <Typography variant="body2" sx={{ mb: 1 }}>{detail?.summary}</Typography>
          <Box component="pre" sx={{ bgcolor: 'background.default', p: 2, borderRadius: 1, fontSize: 12, overflowX: 'auto' }}>{JSON.stringify(detail?.changes, null, 2)}</Box>
          <Typography variant="caption" color="text.secondary">Sensitive values are masked in the audit trail.</Typography>
        </DialogContent>
      </Dialog>
    </>
  );
}

function Logins() {
  const list = usePagedList(adminApi.loginHistory, { success: '' }, { sort: 'created_at', pageSize: 50 });
  const columns: Column<LoginHistory>[] = [
    { key: 'created_at', label: 'When', render: (l) => fmtDateTime(l.created_at) },
    { key: 'username', label: 'Username' },
    { key: 'event', label: 'Event', render: (l) => titleCase(l.event) },
    { key: 'success', label: 'Result', render: (l) => <Chip size="small" color={l.success ? 'success' : 'error'} label={l.success ? 'Success' : 'Failed'} /> },
    { key: 'reason', label: 'Reason', render: (l) => l.reason ?? '—' },
    { key: 'ip_address', label: 'IP' },
    { key: 'user_agent', label: 'Client', render: (l) => <Typography variant="caption" sx={{ display: 'block', maxWidth: 260 }} noWrap title={l.user_agent ?? ''}>{l.user_agent}</Typography> },
  ];
  return (
    <>
      <FilterBar onReset={list.resetFilters}>
        <SelectFilter label="Result" value={list.state.filters.success} onChange={(v) => list.setFilter('success', v)} options={[{ value: 'true', label: 'Success' }, { value: 'false', label: 'Failed' }]} />
      </FilterBar>
      <ErrorState error={list.error} onRetry={list.reload} />
      <DataTable dense columns={columns} rows={list.rows} loading={list.loading} total={list.total} page={list.state.page}
        pageSize={list.state.pageSize} onPageChange={list.setPage} onPageSizeChange={list.setPageSize} rowKey={(l) => l.id} />
    </>
  );
}
