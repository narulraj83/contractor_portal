import { zodResolver } from '@hookform/resolvers/zod';
import { Alert, Button, CircularProgress, Dialog, DialogActions, DialogContent, DialogTitle, Grid } from '@mui/material';
import { useEffect, useState } from 'react';
import { Controller, useForm } from 'react-hook-form';
import { z } from 'zod';
import { licencesApi } from '../../api/services';
import { RHFSelect, RHFText } from '../../components/FormFields';
import { OrgSelect } from '../../components/OrgSelect';
import { useMasters } from '../../contexts/MastersContext';
import type { Licence, Renewal } from '../../types';
import { applyServerErrors, v } from '../../utils/validation';

const dates = <T extends Record<string, unknown>>(issue: keyof T, expiry: keyof T) => (d: T) => !d[issue] || !d[expiry] || String(d[expiry]) > String(d[issue]);

export const licenceSchema = z
  .object({
    client_id: v.requiredId('Client'),
    legal_entity_id: v.requiredId('Legal entity'),
    unit_id: v.requiredId('Unit'),
    licence_number: v.requiredText('Licence number', 2).max(60),
    licence_type: v.requiredText('Licence type'),
    issuing_authority: z.string().max(200).nullable().optional(),
    issue_date: v.requiredDate('Issue date'),
    expiry_date: v.requiredDate('Expiry date'),
    approved_manpower: z.number({ error: 'Approved manpower is required' }).int().min(0).max(100000),
    work_location: z.string().max(300).nullable().optional(),
    remarks: z.string().max(2000).nullable().optional(),
  })
  .refine(dates('issue_date', 'expiry_date'), { path: ['expiry_date'], message: 'Expiry date must be after the issue date' });
export type LicenceForm = z.infer<typeof licenceSchema>;

export function LicenceDialog({ open, licence, onClose, onSaved }: { open: boolean; licence?: Licence | null; onClose: () => void; onSaved: (l: Licence) => void }) {
  const { options } = useMasters();
  const [error, setError] = useState<string | null>(null);
  const form = useForm<LicenceForm>({ resolver: zodResolver(licenceSchema) });
  useEffect(() => {
    if (!open) return;
    setError(null);
    form.reset(licence ? {
      client_id: licence.client_id, legal_entity_id: licence.legal_entity_id, unit_id: licence.unit_id,
      licence_number: licence.licence_number, licence_type: licence.licence_type, issuing_authority: licence.issuing_authority,
      issue_date: licence.issue_date, expiry_date: licence.expiry_date, approved_manpower: licence.approved_manpower,
      work_location: licence.work_location, remarks: licence.remarks,
    } : { client_id: 0, legal_entity_id: 0, unit_id: 0, licence_number: '', licence_type: '', issue_date: '', expiry_date: '', approved_manpower: 0 });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, licence]);
  const submit = form.handleSubmit(async (values) => {
    setError(null);
    try {
      onSaved(licence ? await licencesApi.update(licence.id, values) : await licencesApi.create(values));
      onClose();
    } catch (e) {
      setError(applyServerErrors(e, form.setError));
    }
  });
  const { control } = form;
  return (
    <Dialog open={open} onClose={onClose} maxWidth="md" fullWidth>
      <DialogTitle>{licence ? 'Edit licence' : 'Add licence'}</DialogTitle>
      <DialogContent>
        {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
        <Grid container spacing={2} sx={{ mt: 0.5 }}>
          <Controller control={control} name="unit_id" render={({ fieldState }) => (
            <OrgSelect required errors={{ unit_id: fieldState.error?.message }}
              value={{ client_id: form.watch('client_id') || null, legal_entity_id: form.watch('legal_entity_id') || null, unit_id: form.watch('unit_id') || null }}
              onChange={(o) => {
                form.setValue('client_id', o.client_id ?? 0);
                form.setValue('legal_entity_id', o.legal_entity_id ?? 0);
                form.setValue('unit_id', o.unit_id ?? 0, { shouldValidate: form.formState.isSubmitted });
              }} />
          )} />
          <Grid size={{ xs: 12, md: 6 }}><RHFSelect name="licence_type" control={control} label="Licence type" required options={options('LICENCE_TYPE').map((o) => ({ value: o.code, label: o.label }))} /></Grid>
          <Grid size={{ xs: 12, md: 6 }}><RHFText name="licence_number" control={control} label="Licence number" required /></Grid>
          <Grid size={{ xs: 12, md: 6 }}><RHFText name="issuing_authority" control={control} label="Issuing authority" /></Grid>
          <Grid size={{ xs: 12, md: 6 }}><RHFText name="approved_manpower" control={control} label="Approved manpower" type="number" required /></Grid>
          <Grid size={{ xs: 12, md: 6 }}><RHFText name="issue_date" control={control} label="Issue date" type="date" required /></Grid>
          <Grid size={{ xs: 12, md: 6 }}><RHFText name="expiry_date" control={control} label="Expiry date" type="date" required /></Grid>
          <Grid size={12}><RHFText name="work_location" control={control} label="Work location" /></Grid>
          <Grid size={12}><RHFText name="remarks" control={control} label="Remarks" multiline minRows={2} /></Grid>
        </Grid>
      </DialogContent>
      <DialogActions sx={{ px: 3, pb: 2 }}>
        <Button onClick={onClose} color="inherit">Cancel</Button>
        <Button variant="contained" onClick={submit} disabled={form.formState.isSubmitting}
          startIcon={form.formState.isSubmitting ? <CircularProgress size={16} color="inherit" /> : undefined}>Save as draft</Button>
      </DialogActions>
    </Dialog>
  );
}

export const renewalSchema = z
  .object({
    new_licence_number: v.requiredText('New licence number', 2).max(60),
    new_issue_date: v.requiredDate('New issue date'),
    new_expiry_date: v.requiredDate('New expiry date'),
    new_approved_manpower: z.number({ error: 'Required' }).int().min(0).max(100000),
    issuing_authority: z.string().max(200).nullable().optional(),
    work_location: z.string().max(300).nullable().optional(),
    application_remarks: z.string().max(2000).nullable().optional(),
  })
  .refine(dates('new_issue_date', 'new_expiry_date'), { path: ['new_expiry_date'], message: 'New expiry date must be after the new issue date' });
export type RenewalForm = z.infer<typeof renewalSchema>;

/** Create (prefilled from the licence) or edit a renewal application. */
export function RenewalDialog({ open, licence, renewal, onClose, onSaved }: {
  open: boolean; licence: Licence; renewal?: Renewal | null; onClose: () => void; onSaved: (r: Renewal) => void;
}) {
  const [error, setError] = useState<string | null>(null);
  const form = useForm<RenewalForm>({ resolver: zodResolver(renewalSchema) });
  useEffect(() => {
    if (!open) return;
    setError(null);
    if (renewal) {
      form.reset({
        new_licence_number: renewal.new_licence_number, new_issue_date: renewal.new_issue_date, new_expiry_date: renewal.new_expiry_date,
        new_approved_manpower: renewal.new_approved_manpower, issuing_authority: renewal.issuing_authority,
        work_location: renewal.work_location, application_remarks: renewal.application_remarks,
      });
    } else {
      licencesApi.renewalPrefill(licence.id).then((p) => form.reset(p.suggested as unknown as RenewalForm)).catch((e) => setError(applyServerErrors(e, form.setError)));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, renewal, licence.id]);
  const submit = form.handleSubmit(async (values) => {
    setError(null);
    try {
      onSaved(renewal ? await licencesApi.updateRenewal(renewal.id, values) : await licencesApi.renew(licence.id, values));
      onClose();
    } catch (e) {
      setError(applyServerErrors(e, form.setError));
    }
  });
  const { control } = form;
  return (
    <Dialog open={open} onClose={onClose} maxWidth="md" fullWidth>
      <DialogTitle>{renewal ? 'Edit renewal application' : `Renew licence ${licence.licence_number}`}</DialogTitle>
      <DialogContent>
        <Alert severity="info" sx={{ mb: 2 }}>
          Current: {licence.licence_number} · valid till {licence.expiry_date} · {licence.approved_manpower} workers. Details are prefilled — update them from the renewed licence.
        </Alert>
        {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
        <Grid container spacing={2}>
          <Grid size={{ xs: 12, md: 6 }}><RHFText name="new_licence_number" control={control} label="New licence number" required /></Grid>
          <Grid size={{ xs: 12, md: 6 }}><RHFText name="new_approved_manpower" control={control} label="Approved manpower" type="number" required /></Grid>
          <Grid size={{ xs: 12, md: 6 }}><RHFText name="new_issue_date" control={control} label="New issue date" type="date" required /></Grid>
          <Grid size={{ xs: 12, md: 6 }}><RHFText name="new_expiry_date" control={control} label="New expiry date" type="date" required /></Grid>
          <Grid size={{ xs: 12, md: 6 }}><RHFText name="issuing_authority" control={control} label="Issuing authority" /></Grid>
          <Grid size={{ xs: 12, md: 6 }}><RHFText name="work_location" control={control} label="Work location" /></Grid>
          <Grid size={12}><RHFText name="application_remarks" control={control} label="Remarks" multiline minRows={2} /></Grid>
        </Grid>
      </DialogContent>
      <DialogActions sx={{ px: 3, pb: 2 }}>
        <Button onClick={onClose} color="inherit">Cancel</Button>
        <Button variant="contained" onClick={submit} disabled={form.formState.isSubmitting}>Save draft</Button>
      </DialogActions>
    </Dialog>
  );
}
