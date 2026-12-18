import { zodResolver } from '@hookform/resolvers/zod';
import { Alert, Button, Dialog, DialogActions, DialogContent, DialogTitle, Grid } from '@mui/material';
import { useEffect, useState } from 'react';
import { Controller, useForm } from 'react-hook-form';
import { z } from 'zod';
import { workOrdersApi } from '../../api/services';
import { RHFSelect, RHFText } from '../../components/FormFields';
import { OrgSelect } from '../../components/OrgSelect';
import { useMasters } from '../../contexts/MastersContext';
import { useContractorOptions } from '../../hooks/useContractorOptions';
import type { WorkOrder } from '../../types';
import { applyServerErrors, v } from '../../utils/validation';

export const workOrderSchema = z
  .object({
    work_order_number: v.requiredText('Work order number', 2).max(50),
    client_id: v.requiredId('Client'),
    legal_entity_id: v.requiredId('Legal entity'),
    unit_id: v.requiredId('Unit'),
    contractor_id: z.number().int().positive().nullable().optional(),
    department: z.string().max(100).nullable().optional(),
    work_description: v.requiredText('Work description', 3).max(4000),
    work_order_type: z.string().nullable().optional(),
    start_date: v.requiredDate('Start date'),
    end_date: v.requiredDate('End date'),
    contract_value: z.number().min(0).nullable().optional(),
    approved_manpower: z.number({ error: 'Approved manpower is required' }).int().min(1, 'At least 1').max(100000),
    remarks: z.string().max(2000).nullable().optional(),
  })
  .refine((d) => !d.start_date || !d.end_date || d.end_date >= d.start_date, { path: ['end_date'], message: 'End date must be on or after the start date' });
type Form = z.infer<typeof workOrderSchema>;

export function WorkOrderDialog({ open, wo, onClose, onSaved }: { open: boolean; wo?: WorkOrder | null; onClose: () => void; onSaved: (w: WorkOrder) => void }) {
  const { options } = useMasters();
  const contractors = useContractorOptions('ACTIVE');
  const [error, setError] = useState<string | null>(null);
  const form = useForm<Form>({ resolver: zodResolver(workOrderSchema) });
  useEffect(() => {
    if (!open) return;
    setError(null);
    form.reset(wo ? {
      work_order_number: wo.work_order_number, client_id: wo.client_id, legal_entity_id: wo.legal_entity_id, unit_id: wo.unit_id,
      contractor_id: wo.contractor_id, department: wo.department, work_description: wo.work_description, work_order_type: wo.work_order_type,
      start_date: wo.start_date, end_date: wo.end_date, contract_value: wo.contract_value === null ? null : Number(wo.contract_value),
      approved_manpower: wo.approved_manpower, remarks: wo.remarks,
    } : { work_order_number: '', client_id: 0, legal_entity_id: 0, unit_id: 0, contractor_id: null, work_description: '', start_date: '', end_date: '', approved_manpower: 1 });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, wo]);
  const submit = form.handleSubmit(async (values) => {
    setError(null);
    try {
      onSaved(wo ? await workOrdersApi.update(wo.id, values) : await workOrdersApi.create(values));
      onClose();
    } catch (e) {
      setError(applyServerErrors(e, form.setError));
    }
  });
  const { control } = form;
  return (
    <Dialog open={open} onClose={onClose} maxWidth="md" fullWidth>
      <DialogTitle>{wo ? `Edit work order ${wo.work_order_number}` : 'Create work order'}</DialogTitle>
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
          <Grid size={{ xs: 12, md: 6 }}><RHFText name="work_order_number" control={control} label="Work order number" required /></Grid>
          <Grid size={{ xs: 12, md: 6 }}><RHFSelect name="contractor_id" control={control} label="Assign to contractor" options={contractors} helperText="Optional — must be active and mapped to the unit" /></Grid>
          <Grid size={12}><RHFText name="work_description" control={control} label="Work description" required multiline minRows={2} /></Grid>
          <Grid size={{ xs: 12, md: 4 }}><RHFSelect name="work_order_type" control={control} label="Type" options={options('WORK_ORDER_TYPE').map((o) => ({ value: o.code, label: o.label }))} /></Grid>
          <Grid size={{ xs: 12, md: 4 }}><RHFSelect name="department" control={control} label="Department" options={options('DEPARTMENT').map((o) => ({ value: o.code, label: o.label }))} /></Grid>
          <Grid size={{ xs: 12, md: 4 }}><RHFText name="approved_manpower" control={control} label="Approved manpower" type="number" required /></Grid>
          <Grid size={{ xs: 12, md: 4 }}><RHFText name="start_date" control={control} label="Start date" type="date" required /></Grid>
          <Grid size={{ xs: 12, md: 4 }}><RHFText name="end_date" control={control} label="End date" type="date" required /></Grid>
          <Grid size={{ xs: 12, md: 4 }}><RHFText name="contract_value" control={control} label="Contract value (₹)" type="number" /></Grid>
          <Grid size={12}><RHFText name="remarks" control={control} label="Remarks" multiline minRows={2} /></Grid>
        </Grid>
      </DialogContent>
      <DialogActions sx={{ px: 3, pb: 2 }}>
        <Button onClick={onClose} color="inherit">Cancel</Button>
        <Button variant="contained" onClick={submit} disabled={form.formState.isSubmitting}>Save</Button>
      </DialogActions>
    </Dialog>
  );
}

const extendSchema = z.object({
  new_end_date: v.requiredDate('New end date'),
  new_approved_manpower: z.number().int().min(1).max(100000).nullable().optional(),
  reason: v.requiredText('Reason', 3).max(2000),
});
type ExtendForm = z.infer<typeof extendSchema>;

export function ExtendDialog({ wo, open, onClose, onSaved }: { wo: WorkOrder; open: boolean; onClose: () => void; onSaved: (w: WorkOrder) => void }) {
  const [error, setError] = useState<string | null>(null);
  const form = useForm<ExtendForm>({ resolver: zodResolver(extendSchema) });
  useEffect(() => {
    if (open) {
      setError(null);
      form.reset({ new_end_date: '', new_approved_manpower: wo.approved_manpower, reason: '' });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);
  const submit = form.handleSubmit(async (values) => {
    if (values.new_end_date <= wo.end_date) {
      form.setError('new_end_date', { message: `Must be after the current end date (${wo.end_date})` });
      return;
    }
    try {
      onSaved(await workOrdersApi.extend(wo.id, values));
      onClose();
    } catch (e) {
      setError(applyServerErrors(e, form.setError));
    }
  });
  return (
    <Dialog open={open} onClose={onClose} maxWidth="sm" fullWidth>
      <DialogTitle>Extend work order</DialogTitle>
      <DialogContent>
        <Alert severity="info" sx={{ mb: 2 }}>Current end date {wo.end_date} · {wo.approved_manpower} approved · {wo.deployed_count} deployed</Alert>
        {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
        <Grid container spacing={2}>
          <Grid size={6}><RHFText name="new_end_date" control={form.control} label="New end date" type="date" required /></Grid>
          <Grid size={6}><RHFText name="new_approved_manpower" control={form.control} label="Approved manpower" type="number" /></Grid>
          <Grid size={12}><RHFText name="reason" control={form.control} label="Reason" required multiline minRows={2} /></Grid>
        </Grid>
      </DialogContent>
      <DialogActions sx={{ px: 3, pb: 2 }}>
        <Button onClick={onClose} color="inherit">Cancel</Button>
        <Button variant="contained" onClick={submit} disabled={form.formState.isSubmitting}>Extend</Button>
      </DialogActions>
    </Dialog>
  );
}
