import { zodResolver } from '@hookform/resolvers/zod';
import SaveOutlinedIcon from '@mui/icons-material/SaveOutlined';
import SendOutlinedIcon from '@mui/icons-material/SendOutlined';
import { Alert, Box, Button, Grid, Tab, Tabs } from '@mui/material';
import { useEffect, useState } from 'react';
import { useForm } from 'react-hook-form';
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
import { applyServerErrors } from '../../utils/validation';
import { ContractorFormFields } from './ContractorForm';
import { ContractorView } from './ContractorView';
import { ApprovalHistory, CompletenessList, StatusStepper } from './RegistrationStatus';
import { type ContractorForm, contractorSchema, toForm, toPayload } from './schema';

export default function RegistrationPage() {
  const { can, refreshMe } = useAuth();
  const toast = useToast();
  const [tab, setTab] = useState(0);
  const [confirm, setConfirm] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const contractor = useAsync(() => contractorsApi.me(), []);
  const c = contractor.data;
  const completeness = useAsync(() => contractorsApi.completeness(c!.id), [c?.id, c?.updated_at], !!c);
  const history = useAsync(() => contractorsApi.history(c!.id), [c?.id, c?.status], !!c);
  const form = useForm<ContractorForm>({ resolver: zodResolver(contractorSchema) });

  useEffect(() => {
    if (c) form.reset(toForm(c));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [c?.id, c?.updated_at]);

  if (contractor.loading && !c) return <LoadingState />;
  if (contractor.error) return <ErrorState error={contractor.error} onRetry={contractor.reload} />;
  if (!c) return null;
  const editable = c.editable && can('contractor:edit');

  const save = async (values: ContractorForm) => {
    setFormError(null);
    try {
      const updated = await contractorsApi.update(c.id, toPayload(values));
      contractor.setData(updated);
      toast.success('Draft saved');
      return true;
    } catch (e) {
      setFormError(applyServerErrors(e, form.setError));
      return false;
    }
  };
  const onInvalid = () => setFormError('Please correct the highlighted fields.');

  return (
    <>
      <PageHeader
        title="Company registration"
        subtitle={<>{c.reference_no} · <StatusChip status={c.status} /></>}
        crumbs={[{ label: 'Registration' }]}
        actions={editable && (
          <>
            <Button variant="outlined" startIcon={<SaveOutlinedIcon />} onClick={form.handleSubmit(save, onInvalid)} disabled={form.formState.isSubmitting}>Save draft</Button>
            {can('contractor:submit') && <Button variant="contained" startIcon={<SendOutlinedIcon />} onClick={() => setConfirm(true)}>Submit for approval</Button>}
          </>
        )}
      />
      <StatusStepper status={c.status} />
      {c.status === 'REJECTED' && c.last_remarks && (
        <Alert severity="error" sx={{ mb: 2 }}><b>Registration rejected:</b> {c.last_remarks}. Please correct the details and resubmit.</Alert>
      )}
      {(c.status === 'SUBMITTED' || c.status === 'UNDER_REVIEW') && (
        <Alert severity="info" sx={{ mb: 2 }}>Your registration is with the CLMS team for review. You'll be notified once a decision is made.</Alert>
      )}
      {formError && <Alert severity="error" sx={{ mb: 2 }}>{formError}</Alert>}
      <Tabs value={tab} onChange={(_, v) => setTab(v)} sx={{ mb: 2, borderBottom: 1, borderColor: 'divider' }}>
        <Tab label="Company profile" />
        <Tab label="Registration documents" />
        <Tab label="Status & history" />
      </Tabs>
      {tab === 0 && (editable ? (
        <Box component="form" onSubmit={form.handleSubmit(save, onInvalid)} noValidate>
          <ContractorFormFields form={form} maskedAccount={c.account_number} />
        </Box>
      ) : <ContractorView c={c} />)}
      {tab === 1 && (
        <Section title="Registration documents" subtitle="PDF, JPG or PNG · max 10 MB each">
          <DocumentPanel entityType="CONTRACTOR" entityId={c.id} canUpload={editable && can('document:create')} onChange={completeness.reload} />
        </Section>
      )}
      {tab === 2 && (
        <Grid container spacing={2.5}>
          <Grid size={{ xs: 12, md: 5 }}>
            <Section title="Submission checklist">{completeness.data && <CompletenessList items={completeness.data.items} />}</Section>
          </Grid>
          <Grid size={{ xs: 12, md: 7 }}><ApprovalHistory events={history.data ?? []} /></Grid>
        </Grid>
      )}
      <ActionDialog
        open={confirm}
        title="Submit registration"
        message="Your saved details and documents will be sent to the CLMS team for review. You can't edit them while the review is in progress."
        confirmLabel="Save & submit"
        onClose={() => setConfirm(false)}
        onConfirm={async () => {
          let ok = true;
          if (form.formState.isDirty) {
            await form.handleSubmit(async (v) => { ok = await save(v); }, () => { ok = false; onInvalid(); })();
          }
          if (!ok) throw new Error('Please fix the form errors before submitting.');
          const updated = await contractorsApi.submit(c.id);
          contractor.setData(updated);
          await refreshMe();
          toast.success('Registration submitted for approval');
        }}
      />
    </>
  );
}
