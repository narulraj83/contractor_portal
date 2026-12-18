import { Alert, Button, Grid, MenuItem, Stack, TextField } from '@mui/material';
import { useState } from 'react';
import { useNavigate, useParams } from 'react-router';
import { employeesApi } from '../../api/services';
import { ActionDialog } from '../../components/ActionDialog';
import { DetailGrid } from '../../components/DetailGrid';
import { DocumentPanel } from '../../components/DocumentPanel';
import { HistoryTimeline } from '../../components/HistoryTimeline';
import { PageHeader } from '../../components/PageHeader';
import { Section } from '../../components/Section';
import { ErrorState, LoadingState } from '../../components/States';
import { StatusChip } from '../../components/StatusChip';
import { useAuth } from '../../contexts/AuthContext';
import { useMasters } from '../../contexts/MastersContext';
import { useToast } from '../../contexts/ToastContext';
import { useAsync } from '../../hooks/useAsync';
import type { Employee } from '../../types';
import { fmtDate, titleCase, todayISO } from '../../utils/format';
import { useWorkOrderOptions } from './useWorkOrderOptions';

type Kind = 'transfer' | 'exit' | 'activate' | 'deactivate' | 'delete';

export default function EmployeeDetailPage() {
  const id = Number(useParams().id);
  const navigate = useNavigate();
  const { can, isContractor } = useAuth();
  const { label } = useMasters();
  const toast = useToast();
  const [kind, setKind] = useState<Kind | null>(null);
  const [extra, setExtra] = useState({ work_order_id: 0, date: todayISO() });
  const res = useAsync(() => employeesApi.get(id), [id]);
  const e = res.data;
  const history = useAsync(() => employeesApi.history(id), [id, e?.updated_at]);
  const workOrders = useWorkOrderOptions(isContractor);
  if (res.loading && !e) return <LoadingState />;
  if (res.error) return <ErrorState error={res.error} onRetry={res.reload} />;
  if (!e) return null;
  const set = (x: Employee, msg: string) => { res.setData(x); x.warnings.forEach((w) => toast.notify(w, 'warning')); toast.success(msg); };
  const manage = isContractor && can('employee:edit');
  const ACTS: Record<Kind, { title: string; label: string; color: 'primary' | 'success' | 'error' | 'warning'; remarks: 'none' | 'optional' | 'required'; remarksLabel?: string; message?: string; go: (r: string) => Promise<void> }> = {
    transfer: { title: 'Transfer to another work order', label: 'Transfer', color: 'primary', remarks: 'optional', go: async (r) => {
      if (!extra.work_order_id) throw new Error('Select the target work order');
      set(await employeesApi.transfer(id, { work_order_id: extra.work_order_id, from_date: extra.date, remarks: r || null }), 'Employee transferred');
    } },
    exit: { title: 'Exit employee', label: 'Exit', color: 'warning', remarks: 'required', remarksLabel: 'Exit reason', message: 'The deployment ends on the exit date and the position becomes available.', go: async (r) => set(await employeesApi.exit(id, { exit_date: extra.date, reason: r }), 'Employee exited') },
    activate: { title: 'Activate employee', label: 'Activate', color: 'success', remarks: 'optional', go: async (r) => set(await employeesApi.activate(id, r || null), 'Employee activated') },
    deactivate: { title: 'Deactivate employee', label: 'Deactivate', color: 'warning', remarks: 'optional', go: async (r) => set(await employeesApi.deactivate(id, r || null), 'Employee deactivated') },
    delete: { title: 'Delete employee', label: 'Delete', color: 'error', remarks: 'none', message: 'Use delete only for records created by mistake. Exited employees should be kept for history.', go: async () => { await employeesApi.remove(id); toast.success('Employee deleted'); navigate('/employees'); } },
  };
  const a = kind ? ACTS[kind] : null;
  return (
    <>
      <PageHeader
        title={e.name}
        subtitle={<Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}><span>{e.employee_code}</span><StatusChip status={e.status} />{!isContractor && <span>· {e.contractor_name}</span>}</Stack>}
        crumbs={[{ label: 'Employees', to: '/employees' }, { label: e.employee_code }]}
        actions={manage && <>
          {e.status !== 'EXITED' && <Button variant="outlined" onClick={() => navigate(`/employees/${id}/edit`)}>Edit</Button>}
          {e.status === 'ACTIVE' && <Button variant="outlined" onClick={() => { setExtra({ work_order_id: 0, date: todayISO() }); setKind('transfer'); }}>Transfer</Button>}
          {e.status !== 'EXITED' && <Button color="warning" onClick={() => { setExtra({ work_order_id: 0, date: todayISO() }); setKind('exit'); }}>Exit</Button>}
          {e.status === 'ACTIVE' && <Button onClick={() => setKind('deactivate')}>Deactivate</Button>}
          {e.status === 'INACTIVE' && <Button color="success" onClick={() => setKind('activate')}>Activate</Button>}
          {can('employee:delete') && <Button color="error" onClick={() => setKind('delete')}>Delete</Button>}
        </>}
      />
      {!e.documents_complete && e.status === 'ACTIVE' && <Alert severity="warning" sx={{ mb: 2 }}>Mandatory documents missing: {e.missing_documents.join(', ')}</Alert>}
      {e.status === 'EXITED' && <Alert severity="info" sx={{ mb: 2 }}>Exited on {fmtDate(e.exit_date)} — {e.exit_reason}</Alert>}
      <Grid container spacing={2.5}>
        <Grid size={{ xs: 12, lg: 8 }}>
          <Section title="Employee details">
            <DetailGrid items={[
              { label: 'Employee code', value: e.employee_code },
              { label: 'Date of birth', value: fmtDate(e.date_of_birth) },
              { label: 'Gender', value: e.gender },
              { label: 'Father / spouse', value: e.father_spouse_name },
              { label: 'Mobile', value: e.mobile },
              { label: 'Email', value: e.email },
              { label: 'Address', value: e.address, span: 3 },
              { label: 'Emergency contact', value: [e.emergency_contact_name, e.emergency_contact_number].filter(Boolean).join(' · ') },
            ]} />
          </Section>
          <Section title="Employment">
            <DetailGrid items={[
              { label: 'Date of joining', value: fmtDate(e.date_of_joining) },
              { label: 'Work order', value: e.work_order_number },
              { label: 'Unit', value: e.unit_name },
              { label: 'Client', value: e.client_name },
              { label: 'Department', value: label('DEPARTMENT', e.department) },
              { label: 'Designation', value: label('DESIGNATION', e.designation) },
              { label: 'Category', value: label('EMPLOYEE_CATEGORY', e.category) },
              { label: 'Shift', value: label('SHIFT', e.shift) },
            ]} />
          </Section>
          <Section title="Statutory & identity" subtitle="Masked unless your role allows viewing sensitive data">
            <DetailGrid items={[
              { label: 'UAN', value: e.uan },
              { label: 'ESI number', value: e.esi_number },
              { label: 'ID proof', value: e.id_proof_type ? `${titleCase(e.id_proof_type)} · ${e.id_proof_number ?? ''}` : null },
            ]} />
          </Section>
          <Section title="Employee documents">
            <DocumentPanel entityType="EMPLOYEE" entityId={e.id} canUpload={isContractor && can('document:create') && e.status !== 'EXITED'} onChange={res.reload} />
          </Section>
        </Grid>
        <Grid size={{ xs: 12, lg: 4 }}>
          <Section title="Deployment history">
            <HistoryTimeline items={(history.data?.deployments ?? []).map((d) => ({
              id: d.id, when: d.from_date, title: `${d.work_order_number ?? 'Work order'}${d.is_current ? ' (current)' : ''}`,
              subtitle: `${fmtDate(d.from_date)} → ${d.to_date ? fmtDate(d.to_date) : 'present'}${d.end_reason ? ` · ${titleCase(d.end_reason)}` : ''}`,
              color: d.is_current ? 'success.main' : 'grey.400',
            }))} emptyText="Not deployed" />
          </Section>
          <Section title="Activity">
            <HistoryTimeline items={(history.data?.events ?? []).map((x) => ({ id: x.id, when: x.created_at, title: titleCase(x.action), subtitle: x.summary, who: x.username }))} />
          </Section>
        </Grid>
      </Grid>
      <ActionDialog open={!!a} title={a?.title ?? ''} confirmLabel={a?.label} confirmColor={a?.color} remarks={a?.remarks} remarksLabel={a?.remarksLabel}
        message={a?.message} onClose={() => setKind(null)} onConfirm={(r) => a?.go(r)}>
        {kind === 'transfer' && (
          <TextField select label="Target work order *" value={extra.work_order_id || ''} onChange={(ev) => setExtra({ ...extra, work_order_id: Number(ev.target.value) })} sx={{ mb: 2 }}>
            {workOrders.filter((w) => w.value !== e.current_work_order_id).map((w) => <MenuItem key={w.value} value={w.value}>{w.label}</MenuItem>)}
          </TextField>
        )}
        {(kind === 'transfer' || kind === 'exit') && (
          <TextField type="date" label={kind === 'exit' ? 'Exit date *' : 'Effective from *'} value={extra.date}
            onChange={(ev) => setExtra({ ...extra, date: ev.target.value })} slotProps={{ inputLabel: { shrink: true } }} />
        )}
      </ActionDialog>
    </>
  );
}
