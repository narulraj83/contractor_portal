import { Alert, Button, Grid, MenuItem, Stack, TextField, Typography } from '@mui/material';
import { useState } from 'react';
import { useNavigate, useParams } from 'react-router';
import { employeesApi, workOrdersApi } from '../../api/services';
import { ActionDialog } from '../../components/ActionDialog';
import { type Column, DataTable } from '../../components/DataTable';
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
import { useContractorOptions } from '../../hooks/useContractorOptions';
import type { Employee, WorkOrder } from '../../types';
import { daysLeftLabel, fmtDate, fmtMoney } from '../../utils/format';
import { ExtendDialog, WorkOrderDialog } from './WorkOrderDialogs';

type Kind = 'ack' | 'activate' | 'complete' | 'close' | 'delete' | 'assign';

export default function WorkOrderDetailPage() {
  const id = Number(useParams().id);
  const navigate = useNavigate();
  const { can, isContractor } = useAuth();
  const { label } = useMasters();
  const toast = useToast();
  const [kind, setKind] = useState<Kind | null>(null);
  const [edit, setEdit] = useState(false);
  const [extend, setExtend] = useState(false);
  const [assignTo, setAssignTo] = useState<number | ''>('');
  const contractors = useContractorOptions('ACTIVE');
  const res = useAsync(() => workOrdersApi.get(id), [id]);
  const w = res.data;
  const emps = useAsync(() => employeesApi.list({ work_order_id: id, status: 'ACTIVE', page_size: 100 }), [id, w?.deployed_count], can('employee:view'));
  if (res.loading && !w) return <LoadingState />;
  if (res.error) return <ErrorState error={res.error} onRetry={res.reload} />;
  if (!w) return null;

  const set = (x: WorkOrder, msg: string) => { res.setData(x); toast.success(msg); };
  const live = ['ASSIGNED', 'ACKNOWLEDGED', 'ACTIVE'].includes(w.status);
  const clms = !isContractor;
  const ACTS: Record<Kind, { title: string; label: string; color: 'primary' | 'success' | 'error' | 'warning'; remarks: 'none' | 'optional' | 'required'; message?: string; go: (r: string) => Promise<void> }> = {
    ack: { title: 'Acknowledge work order', label: 'Acknowledge', color: 'success', remarks: 'optional', message: 'By acknowledging you accept the scope, period and approved manpower of this work order.', go: async (r) => set(await workOrdersApi.acknowledge(id, r || null), 'Work order acknowledged') },
    activate: { title: 'Activate work order', label: 'Activate', color: 'success', remarks: 'none', go: async () => set(await workOrdersApi.activate(id), 'Work order activated') },
    complete: { title: 'Mark work order completed', label: 'Complete', color: 'primary', remarks: 'optional', message: 'All employees must be exited or transferred first.', go: async (r) => set(await workOrdersApi.complete(id, r || null), 'Work order completed') },
    close: { title: 'Close work order', label: 'Close', color: 'warning', remarks: 'optional', message: 'Closed work orders become historical records.', go: async (r) => set(await workOrdersApi.close(id, r || null), 'Work order closed') },
    delete: { title: 'Delete work order', label: 'Delete', color: 'error', remarks: 'none', go: async () => { await workOrdersApi.remove(id); toast.success('Work order deleted'); navigate('/work-orders'); } },
    assign: { title: w.contractor_id ? 'Reassign work order' : 'Assign work order', label: 'Assign', color: 'primary', remarks: 'none', go: async () => { if (!assignTo) throw new Error('Select a contractor'); set(await workOrdersApi.assign(id, Number(assignTo)), 'Work order assigned'); } },
  };
  const a = kind ? ACTS[kind] : null;
  const empCols: Column<Employee>[] = [
    { key: 'employee_code', label: 'Code' },
    { key: 'name', label: 'Name' },
    { key: 'designation', label: 'Designation', render: (e) => label('DESIGNATION', e.designation) },
    { key: 'date_of_joining', label: 'Joined', render: (e) => fmtDate(e.date_of_joining) },
  ];

  return (
    <>
      <PageHeader
        title={`Work order ${w.work_order_number}`}
        subtitle={<Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}><StatusChip status={w.status} />{w.validity && live && <StatusChip status={w.validity} />}<span>{w.unit_name}</span></Stack>}
        crumbs={[{ label: 'Work orders', to: '/work-orders' }, { label: w.work_order_number }]}
        actions={<>
          {isContractor && w.status === 'ASSIGNED' && can('work_order:acknowledge') && <Button variant="contained" color="success" onClick={() => setKind('ack')}>Acknowledge</Button>}
          {clms && ['CREATED', 'ASSIGNED'].includes(w.status) && can('work_order:edit') && <Button variant="outlined" onClick={() => setEdit(true)}>Edit</Button>}
          {clms && ['CREATED', 'ASSIGNED'].includes(w.status) && can('work_order:create') && <Button variant="outlined" onClick={() => { setAssignTo(''); setKind('assign'); }}>{w.contractor_id ? 'Reassign' : 'Assign'}</Button>}
          {clms && w.status === 'ACKNOWLEDGED' && can('work_order:edit') && <Button variant="contained" color="success" onClick={() => setKind('activate')}>Activate</Button>}
          {clms && live && can('work_order:edit') && <Button variant="outlined" onClick={() => setExtend(true)}>Extend</Button>}
          {clms && live && can('work_order:edit') && <Button onClick={() => setKind('complete')}>Complete</Button>}
          {clms && (live || w.status === 'COMPLETED') && can('work_order:edit') && <Button color="warning" onClick={() => setKind('close')}>Close</Button>}
          {clms && w.status === 'CREATED' && can('work_order:delete') && <Button color="error" onClick={() => setKind('delete')}>Delete</Button>}
        </>}
      />
      {isContractor && w.status === 'ASSIGNED' && <Alert severity="warning" sx={{ mb: 2 }}>This work order is awaiting your acknowledgement. Employees can be deployed once it is active.</Alert>}
      {w.validity === 'EXPIRED' && live && <Alert severity="error" sx={{ mb: 2 }}>This work order has passed its end date — new deployments are blocked. Request an extension or close it.</Alert>}
      <Grid container spacing={2.5}>
        <Grid size={{ xs: 12, lg: 8 }}>
          <Section title="Work order details">
            <DetailGrid items={[
              { label: 'Work order number', value: w.work_order_number },
              { label: 'Contractor', value: w.contractor_name ?? 'Unassigned' },
              { label: 'Type', value: label('WORK_ORDER_TYPE', w.work_order_type) },
              { label: 'Client', value: w.client_name },
              { label: 'Legal entity', value: w.legal_entity_name },
              { label: 'Unit', value: w.unit_name },
              { label: 'Department', value: label('DEPARTMENT', w.department) },
              { label: 'Start date', value: fmtDate(w.start_date) },
              { label: 'End date', value: <>{fmtDate(w.end_date)}{w.extension_count > 0 && <Typography variant="caption" color="text.secondary"> (originally {fmtDate(w.original_end_date)})</Typography>}{live && <Typography variant="caption" sx={{ display: 'block' }} color="text.secondary">{daysLeftLabel(w.days_to_expiry)}</Typography>}</> },
              { label: 'Approved manpower', value: w.approved_manpower },
              { label: 'Deployed', value: w.deployed_count },
              { label: 'Available positions', value: w.available_positions },
              { label: 'Contract value', value: fmtMoney(w.contract_value) },
              { label: 'Description', value: w.work_description, span: 3 },
              { label: 'Remarks', value: w.remarks, span: 3 },
            ]} />
          </Section>
          <Section title="Work order documents">
            <DocumentPanel entityType="WORK_ORDER" entityId={w.id} canUpload={clms && can('work_order:edit') && w.status !== 'CLOSED'} />
          </Section>
          {can('employee:view') && (
            <Section title={`Deployed employees (${w.deployed_count})`} noPadding
              actions={isContractor && w.status === 'ACTIVE' && can('employee:create') && <Button size="small" onClick={() => navigate(`/employees/new?work_order_id=${w.id}`)}>Add employee</Button>}>
              <DataTable dense columns={empCols} rows={emps.data?.items ?? []} loading={emps.loading} rowKey={(e) => e.id} onRowClick={(e) => navigate(`/employees/${e.id}`)} />
            </Section>
          )}
        </Grid>
        <Grid size={{ xs: 12, lg: 4 }}>
          <Section title="Assignment history">
            <HistoryTimeline items={(w.assignments ?? []).map((x) => ({
              id: x.id, when: x.acknowledged_at ?? x.assigned_at,
              title: x.acknowledged_at ? 'Acknowledged' : `Assigned${x.is_current ? '' : ' (superseded)'}`,
              subtitle: x.acknowledgement_remarks,
              color: x.acknowledged_at ? 'success.main' : undefined,
            }))} emptyText="Not yet assigned" />
          </Section>
          <Section title="Extensions">
            <HistoryTimeline items={(w.extensions ?? []).map((x) => ({
              id: x.id, when: x.extended_at, title: `${fmtDate(x.previous_end_date)} → ${fmtDate(x.new_end_date)}`,
              subtitle: `${x.previous_manpower} → ${x.new_manpower} workers${x.reason ? `\n${x.reason}` : ''}`,
            }))} emptyText="No extensions" />
          </Section>
        </Grid>
      </Grid>
      <WorkOrderDialog open={edit} wo={w} onClose={() => setEdit(false)} onSaved={(x) => set(x, 'Work order saved')} />
      <ExtendDialog open={extend} wo={w} onClose={() => setExtend(false)} onSaved={(x) => set(x, 'Work order extended')} />
      <ActionDialog open={!!a} title={a?.title ?? ''} confirmLabel={a?.label} confirmColor={a?.color} remarks={a?.remarks} message={a?.message}
        onClose={() => setKind(null)} onConfirm={(r) => a?.go(r)}>
        {kind === 'assign' && (
          <TextField select label="Contractor *" value={assignTo} onChange={(e) => setAssignTo(Number(e.target.value))} helperText="Only active contractors mapped to this unit can be assigned">
            {contractors.map((c) => <MenuItem key={c.value} value={c.value}>{c.label}</MenuItem>)}
          </TextField>
        )}
      </ActionDialog>
    </>
  );
}
