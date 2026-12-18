import { Tab, Tabs, Typography } from '@mui/material';
import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router';
import { documentsApi } from '../../api/services';
import { type Column, DataTable } from '../../components/DataTable';
import { DocumentPanel, useDocumentActions } from '../../components/DocumentPanel';
import { FilterBar, SearchBox, SelectFilter } from '../../components/FilterBar';
import { PageHeader } from '../../components/PageHeader';
import { Section } from '../../components/Section';
import { ErrorState } from '../../components/States';
import { StatusChip } from '../../components/StatusChip';
import { useAuth } from '../../contexts/AuthContext';
import { useAsync } from '../../hooks/useAsync';
import { useContractorOptions } from '../../hooks/useContractorOptions';
import { usePagedList } from '../../hooks/usePagedList';
import type { DocumentRecord } from '../../types';
import { daysLeftLabel, fmtDate, fmtDateTime, titleCase } from '../../utils/format';

const GROUPS = ['CONTRACTOR', 'LICENCE', 'LICENCE_RENEWAL', 'WORK_ORDER', 'EMPLOYEE', 'STATUTORY'];

export default function DocumentsPage() {
  const { isContractor, can, user } = useAuth();
  const [params] = useSearchParams();
  const [tab, setTab] = useState(isContractor && !params.get('status') && !params.get('id') ? 0 : 1);
  return (
    <>
      <PageHeader title="Documents" subtitle={isContractor ? 'Statutory compliance documents and every uploaded file' : 'Review contractor submissions'} crumbs={[{ label: 'Documents' }]} />
      {isContractor && (
        <Tabs value={tab} onChange={(_, v) => setTab(v)} sx={{ mb: 2, borderBottom: 1, borderColor: 'divider' }}>
          <Tab label="Statutory documents" />
          <Tab label="All documents" />
        </Tabs>
      )}
      {isContractor && tab === 0 ? (
        <Section title="Statutory documents" subtitle="PF, ESI, insurance and statutory returns">
          <DocumentPanel entityType="STATUTORY" canUpload={can('document:create') && user?.contractor_status === 'ACTIVE'} />
        </Section>
      ) : <DocumentRegister />}
    </>
  );
}

function DocumentRegister() {
  const { isContractor } = useAuth();
  const [params] = useSearchParams();
  const contractors = useContractorOptions();
  const list = usePagedList(documentsApi.list, { status: isContractor ? '' : 'SUBMITTED', entity_type: '', contractor_id: '', expiring_within: '' }, { sort: 'created_at', order: isContractor ? 'desc' : 'asc' });
  const { dialogs, actions, setPreview } = useDocumentActions(list.reload);
  const focusId = Number(params.get('id')) || null;
  const focus = useAsync(() => documentsApi.get(focusId!), [focusId], !!focusId);
  useEffect(() => {
    if (focus.data) setPreview(focus.data);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [focus.data]);
  const columns: Column<DocumentRecord>[] = [
    { key: 'category_name', label: 'Document', render: (d) => <><Typography sx={{ fontWeight: 600, fontSize: 14 }}>{d.category_name}</Typography><Typography variant="caption" color="text.secondary">{titleCase(d.entity_type)} · v{d.version}{d.duplicate_of ? ' · possible duplicate' : ''}</Typography></> },
    { key: 'contractor_name', label: 'Contractor', hide: isContractor, render: (d) => d.contractor_name ?? '—' },
    { key: 'original_filename', label: 'File', sortable: true, render: (d) => <><div>{d.original_filename}</div>{d.document_number && <Typography variant="caption" color="text.secondary">No. {d.document_number}</Typography>}</> },
    { key: 'expiry_date', label: 'Expiry', sortable: true, render: (d) => d.expiry_date ? <><div>{fmtDate(d.expiry_date)}</div><Typography variant="caption" color={d.expiry_status === 'EXPIRED' ? 'error' : d.expiry_status === 'EXPIRING' ? 'warning.main' : 'text.secondary'}>{daysLeftLabel(d.days_to_expiry)}</Typography></> : '—' },
    { key: 'created_at', label: 'Uploaded', sortable: true, render: (d) => fmtDateTime(d.created_at) },
    { key: 'status', label: 'Status', sortable: true, render: (d) => <><StatusChip status={d.status} />{d.status === 'REJECTED' && d.review_remarks && <Typography variant="caption" color="error" sx={{ display: 'block', maxWidth: 200 }}>{d.review_remarks}</Typography>}</> },
    { key: 'actions', label: '', align: 'right', render: (d) => actions(d) },
  ];
  return (
    <>
      <FilterBar onReset={list.resetFilters}>
        <SearchBox value={list.state.search} onChange={list.setSearch} placeholder="File name, number, title…" />
        {!isContractor && <SelectFilter label="Contractor" value={list.state.filters.contractor_id} onChange={(v) => list.setFilter('contractor_id', v)} options={contractors} width={220} />}
        <SelectFilter label="Related to" value={list.state.filters.entity_type} onChange={(v) => list.setFilter('entity_type', v)} options={GROUPS} width={170} />
        <SelectFilter label="Status" value={list.state.filters.status} onChange={(v) => list.setFilter('status', v)} options={['SUBMITTED', 'APPROVED', 'REJECTED']} width={150} />
        <SelectFilter label="Expiring within" value={list.state.filters.expiring_within} onChange={(v) => list.setFilter('expiring_within', v)} options={[{ value: 7, label: '7 days' }, { value: 30, label: '30 days' }, { value: 90, label: '90 days' }]} width={150} />
      </FilterBar>
      <ErrorState error={list.error ?? focus.error} onRetry={list.reload} />
      <DataTable columns={columns} rows={list.rows} loading={list.loading} total={list.total} page={list.state.page}
        pageSize={list.state.pageSize} onPageChange={list.setPage} onPageSizeChange={list.setPageSize} sort={list.state.sort}
        order={list.state.order} onSort={list.setSort} rowKey={(d) => d.id} />
      {dialogs}
    </>
  );
}
