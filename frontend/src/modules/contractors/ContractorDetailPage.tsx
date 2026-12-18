import { Alert, Button, FormControlLabel, Grid, Switch, Tab, Tabs } from '@mui/material';
import { useState } from 'react';
import { useParams, useNavigate } from 'react-router';
import { contractorsApi } from '../../api/services';
import { ActionDialog } from '../../components/ActionDialog';
import { DocumentPanel } from '../../components/DocumentPanel';
import { PageHeader } from '../../components/PageHeader';
import { Section } from '../../components/Section';
import { ErrorState, LoadingState } from '../../components/States';
import { StatusChip } from '../../components/StatusChip';
import { useAuth } from '../../contexts/AuthContext';
import { useToast } from '../../contexts/ToastContext';
import { useAsync } from '../../hooks/useAsync';
import { fmtDateTime } from '../../utils/format';
import { ComplianceAssistant } from '../dashboard/ComplianceAssistant';
import { ContractorView } from './ContractorView';
import { ApprovalHistory, CompletenessList, StatusStepper } from './RegistrationStatus';

type Action = 'review' | 'approve' | 'reject' | 'activate' | 'deactivate' | null;

export default function ContractorDetailPage() {
  const id = Number(useParams().id);
  const navigate = useNavigate();
  const { can } = useAuth();
  const toast = useToast();
  const [tab, setTab] = useState(0);
  const [action, setAction] = useState<Action>(null);
  const [activate, setActivate] = useState(true);
  const contractor = useAsync(() => contractorsApi.get(id), [id]);
  const c = contractor.data;
  const completeness = useAsync(() => contractorsApi.completeness(id), [id, c?.status]);
  const history = useAsync(() => contractorsApi.history(id), [id, c?.status]);
  if (contractor.loading && !c) return <LoadingState />;
  if (contractor.error) return <ErrorState error={contractor.error} onRetry={contractor.reload} />;
  if (!c) return null;

  const run = async (fn: () => Promise<unknown>, msg: string) => {
    const updated = (await fn()) as typeof c;
    contractor.setData(updated);
    toast.success(msg);
  };
  const s = c.status;
  const dialog: Record<Exclude<Action, null>, { title: string; label: string; color: 'primary' | 'success' | 'error' | 'warning'; remarks: 'none' | 'optional' | 'required'; go: (r: string) => Promise<void> }> = {
    review: { title: 'Start review', label: 'Start review', color: 'primary', remarks: 'none', go: () => run(() => contractorsApi.startReview(id), 'Review started') },
    approve: { title: 'Approve registration', label: 'Approve', color: 'success', remarks: 'optional', go: (r) => run(() => contractorsApi.approve(id, r || null, activate), 'Registration approved') },
    reject: { title: 'Reject registration', label: 'Reject', color: 'error', remarks: 'required', go: (r) => run(() => contractorsApi.reject(id, r), 'Registration rejected') },
    activate: { title: 'Activate contractor', label: 'Activate', color: 'success', remarks: 'optional', go: (r) => run(() => contractorsApi.activate(id, r || null), 'Contractor activated') },
    deactivate: { title: 'Deactivate contractor', label: 'Deactivate', color: 'warning', remarks: 'required', go: (r) => run(() => contractorsApi.deactivate(id, r), 'Contractor deactivated') },
  };
  const d = action ? dialog[action] : null;
  return (
    <>
      <PageHeader
        title={c.name}
        subtitle={<>{c.reference_no} · <StatusChip status={s} /> {c.submitted_at && `· Submitted ${fmtDateTime(c.submitted_at)}`}</>}
        crumbs={[{ label: 'Contractors', to: '/admin/contractors' }, { label: c.reference_no }]}
        actions={
          <>
            {s === 'SUBMITTED' && can('contractor:approve') && <Button variant="outlined" onClick={() => setAction('review')}>Start review</Button>}
            {(s === 'SUBMITTED' || s === 'UNDER_REVIEW') && can('contractor:approve') && <Button variant="contained" color="success" onClick={() => setAction('approve')}>Approve</Button>}
            {(s === 'SUBMITTED' || s === 'UNDER_REVIEW') && can('contractor:reject') && <Button variant="contained" color="error" onClick={() => setAction('reject')}>Reject</Button>}
            {(s === 'APPROVED' || s === 'INACTIVE') && can('contractor:activate') && <Button variant="contained" color="success" onClick={() => setAction('activate')}>Activate</Button>}
            {s === 'ACTIVE' && can('contractor:activate') && <Button variant="outlined" color="warning" onClick={() => setAction('deactivate')}>Deactivate</Button>}
            <Button onClick={() => navigate(`/licences?contractor_id=${id}`)}>Licences</Button>
            <Button onClick={() => navigate(`/employees?contractor_id=${id}`)}>Employees</Button>
          </>
        }
      />
      <StatusStepper status={s} />
      {c.last_remarks && <Alert severity={s === 'REJECTED' || s === 'INACTIVE' ? 'error' : 'info'} sx={{ mb: 2 }}><b>Last remarks:</b> {c.last_remarks}</Alert>}
      <Tabs value={tab} onChange={(_, v) => setTab(v)} sx={{ mb: 2, borderBottom: 1, borderColor: 'divider' }}>
        <Tab label="Profile" />
        <Tab label="Registration documents" />
        <Tab label="Checklist & history" />
        <Tab label="Compliance" />
      </Tabs>
      {tab === 0 && <ContractorView c={c} />}
      {tab === 1 && <Section title="Registration documents"><DocumentPanel entityType="CONTRACTOR" entityId={c.id} canUpload={false} /></Section>}
      {tab === 2 && (
        <Grid container spacing={2.5}>
          <Grid size={{ xs: 12, md: 5 }}><Section title="Submission checklist">{completeness.data && <CompletenessList items={completeness.data.items} />}</Section></Grid>
          <Grid size={{ xs: 12, md: 7 }}><ApprovalHistory events={history.data ?? []} /></Grid>
        </Grid>
      )}
      {tab === 3 && <ComplianceAssistant contractorId={c.id} />}
      <ActionDialog
        open={!!d}
        title={d?.title ?? ''}
        confirmLabel={d?.label}
        confirmColor={d?.color}
        remarks={d?.remarks}
        message={action === 'approve' ? 'Pending registration documents will be approved together with the registration.' : undefined}
        onClose={() => setAction(null)}
        onConfirm={(r) => d?.go(r)}
      >
        {action === 'approve' && <FormControlLabel control={<Switch checked={activate} onChange={(e) => setActivate(e.target.checked)} />} label="Activate immediately" />}
      </ActionDialog>
    </>
  );
}
