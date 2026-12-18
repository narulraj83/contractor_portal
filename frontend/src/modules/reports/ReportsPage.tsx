import DescriptionOutlinedIcon from '@mui/icons-material/DescriptionOutlined';
import PictureAsPdfOutlinedIcon from '@mui/icons-material/PictureAsPdfOutlined';
import PlayArrowIcon from '@mui/icons-material/PlayArrow';
import TableViewOutlinedIcon from '@mui/icons-material/TableViewOutlined';
import { Button, Grid, List, ListItemButton, ListItemIcon, ListItemText, Paper, Stack, TextField, Typography } from '@mui/material';
import { useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router';
import { downloadFile } from '../../api/client';
import { reportsApi, type Params } from '../../api/services';
import { type Column, DataTable } from '../../components/DataTable';
import { DateFilter, SearchBox, SelectFilter } from '../../components/FilterBar';
import { OrgSelect, type OrgValue } from '../../components/OrgSelect';
import { PageHeader } from '../../components/PageHeader';
import { Section } from '../../components/Section';
import { EmptyState, ErrorState, LoadingState } from '../../components/States';
import { useAuth } from '../../contexts/AuthContext';
import { useToast } from '../../contexts/ToastContext';
import { useAsync } from '../../hooks/useAsync';
import { useContractorOptions } from '../../hooks/useContractorOptions';
import type { ReportColumn, ReportDef } from '../../types';
import { fmtDate, fmtDateTime } from '../../utils/format';

const EMPTY_ORG: OrgValue = { client_id: null, legal_entity_id: null, unit_id: null };

function cell(c: ReportColumn, v: unknown) {
  if (v === null || v === undefined || v === '') return '—';
  if (c.type === 'date') return fmtDate(String(v));
  if (c.type === 'datetime') return fmtDateTime(String(v));
  return String(v);
}

export default function ReportsPage() {
  const [params, setParams] = useSearchParams();
  const catalogue = useAsync(() => reportsApi.catalogue(), []);
  const selected = catalogue.data?.find((r) => r.key === params.get('report')) ?? catalogue.data?.[0];
  return (
    <>
      <PageHeader title="Reports" subtitle="Search, filter and export to Excel or PDF" crumbs={[{ label: 'Reports' }]} />
      {catalogue.loading ? <LoadingState /> : catalogue.error ? <ErrorState error={catalogue.error} onRetry={catalogue.reload} /> : (
        <Grid container spacing={2.5}>
          <Grid size={{ xs: 12, md: 3 }}>
            <Paper variant="outlined">
              <List dense aria-label="Reports">
                {(catalogue.data ?? []).map((r) => (
                  <ListItemButton key={r.key} selected={r.key === selected?.key} onClick={() => setParams({ report: r.key })}>
                    <ListItemIcon sx={{ minWidth: 34 }}><DescriptionOutlinedIcon fontSize="small" /></ListItemIcon>
                    <ListItemText primary={r.title} />
                  </ListItemButton>
                ))}
              </List>
            </Paper>
          </Grid>
          <Grid size={{ xs: 12, md: 9 }}>{selected ? <ReportRunner key={selected.key} def={selected} /> : <EmptyState title="No reports available" />}</Grid>
        </Grid>
      )}
    </>
  );
}

function ReportRunner({ def }: { def: ReportDef }) {
  const { isContractor } = useAuth();
  const toast = useToast();
  const contractors = useContractorOptions();
  const has = (f: string) => def.filters.includes(f);
  const [org, setOrg] = useState<OrgValue>(EMPTY_ORG);
  const [f, setF] = useState({ contractor_id: '', status: '', date_from: '', date_to: '', days: has('days') ? '30' : '' });
  const [search, setSearch] = useState('');
  const [page, setPage] = useState({ page: 1, pageSize: 20 });
  const [sort, setSort] = useState<{ key?: string; order: 'asc' | 'desc' }>({ order: 'asc' });
  const [applied, setApplied] = useState(0);
  const filters: Params = useMemo(() => ({ ...org, ...f, search }), [org, f, search]);
  const res = useAsync(
    () => reportsApi.run(def.key, { ...filters, page: page.page, page_size: page.pageSize, sort: sort.key, order: sort.order }),
    [def.key, applied, page.page, page.pageSize, sort.key, sort.order, search],
  );
  useEffect(() => setPage((p) => ({ ...p, page: 1 })), [search]);
  const exportAs = async (format: 'xlsx' | 'pdf') => {
    try {
      await downloadFile(`/reports/${def.key}`, `${def.key}.${format}`, { ...Object.fromEntries(Object.entries(filters).filter(([, v]) => v !== '' && v !== null)), format, sort: sort.key, order: sort.order });
    } catch (e) {
      toast.error(e);
    }
  };
  const columns: Column<Record<string, unknown>>[] = def.columns.map((c) => ({
    key: c.key, label: c.label, sortable: true, align: c.type === 'number' ? 'right' : 'left', render: (row) => cell(c, row[c.key]),
  }));
  return (
    <>
      <Section title={def.title} subtitle={def.description}
        actions={<>
          <Button startIcon={<TableViewOutlinedIcon />} onClick={() => exportAs('xlsx')}>Excel</Button>
          <Button startIcon={<PictureAsPdfOutlinedIcon />} onClick={() => exportAs('pdf')}>PDF</Button>
        </>}>
        <Grid container spacing={1.5}>
          {has('unit_id') && has('client_id') && <OrgSelect value={org} onChange={setOrg} size={4} showAll />}
          <Grid size={12}>
            <Stack direction="row" spacing={1.5} useFlexGap sx={{ flexWrap: 'wrap', alignItems: 'center' }}>
              {has('contractor_id') && !isContractor && <SelectFilter label="Contractor" value={f.contractor_id} onChange={(v) => setF({ ...f, contractor_id: v })} options={contractors} width={240} />}
              {has('status') && <TextField label="Status" value={f.status} onChange={(e) => setF({ ...f, status: e.target.value.toUpperCase() })} sx={{ width: 160 }} helperText="e.g. ACTIVE, EXPIRED" />}
              {has('date_from') && <DateFilter label="From" value={f.date_from} onChange={(v) => setF({ ...f, date_from: v })} />}
              {has('date_to') && <DateFilter label="To" value={f.date_to} onChange={(v) => setF({ ...f, date_to: v })} />}
              {has('days') && <TextField type="number" label="Within days" value={f.days} onChange={(e) => setF({ ...f, days: e.target.value })} sx={{ width: 130 }} />}
              <Button variant="contained" startIcon={<PlayArrowIcon />} onClick={() => { setPage({ ...page, page: 1 }); setApplied((x) => x + 1); }}>Run</Button>
            </Stack>
          </Grid>
        </Grid>
      </Section>
      <Stack direction="row" sx={{ mb: 1.5, alignItems: 'center', justifyContent: 'space-between' }}>
        <SearchBox value={search} onChange={setSearch} placeholder="Search in results…" />
        <Typography variant="body2" color="text.secondary">{res.data ? `${res.data.total} row(s)` : ''}</Typography>
      </Stack>
      <ErrorState error={res.error} onRetry={res.reload} />
      <DataTable dense columns={columns} rows={res.data?.items ?? []} loading={res.loading} total={res.data?.total ?? 0}
        page={page.page} pageSize={page.pageSize} onPageChange={(p) => setPage({ ...page, page: p })}
        onPageSizeChange={(s) => setPage({ page: 1, pageSize: s })} sort={sort.key} order={sort.order}
        onSort={(k) => setSort((s) => ({ key: k, order: s.key === k && s.order === 'asc' ? 'desc' : 'asc' }))} />
    </>
  );
}
