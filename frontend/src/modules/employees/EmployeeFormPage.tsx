import { zodResolver } from '@hookform/resolvers/zod';
import { Alert, Box, Button, Grid, Stack, TextField } from '@mui/material';
import { useEffect, useState } from 'react';
import { useForm } from 'react-hook-form';
import { useNavigate, useParams, useSearchParams } from 'react-router';
import { employeesApi } from '../../api/services';
import { RHFSelect, RHFText } from '../../components/FormFields';
import { PageHeader } from '../../components/PageHeader';
import { Section } from '../../components/Section';
import { ErrorState, LoadingState } from '../../components/States';
import { useAuth } from '../../contexts/AuthContext';
import { useMasters } from '../../contexts/MastersContext';
import { useToast } from '../../contexts/ToastContext';
import { useAsync } from '../../hooks/useAsync';
import { titleCase } from '../../utils/format';
import { applyServerErrors } from '../../utils/validation';
import { type EmployeeForm, employeeSchema, ID_PROOF_TYPES, toForm } from './schema';
import { useWorkOrderOptions } from './useWorkOrderOptions';

export default function EmployeeFormPage() {
  const params = useParams();
  const id = params.id ? Number(params.id) : null;
  const [search] = useSearchParams();
  const navigate = useNavigate();
  const toast = useToast();
  const { can } = useAuth();
  const { options } = useMasters();
  const workOrders = useWorkOrderOptions();
  const existing = useAsync(() => employeesApi.get(id!), [id], !!id);
  const [error, setError] = useState<string | null>(null);
  const form = useForm<EmployeeForm>({
    resolver: zodResolver(employeeSchema),
    defaultValues: { employee_code: '', name: '', date_of_birth: '', date_of_joining: '', work_order_id: search.get('work_order_id') ? Number(search.get('work_order_id')) : null },
  });
  useEffect(() => {
    if (existing.data) form.reset(toForm(existing.data));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [existing.data]);
  if (id && existing.loading) return <LoadingState />;
  if (existing.error) return <ErrorState error={existing.error} />;
  const e = existing.data;
  // Lookup-backed fields store the code; screens show the label.
  const lk = (cat: string) => options(cat).map((o) => ({ value: o.code, label: o.label }));

  const save = form.handleSubmit(async (values) => {
    setError(null);
    try {
      let saved;
      if (e) {
        const { work_order_id: _w, ...rest } = values;
        saved = await employeesApi.update(e.id, { ...rest, client_id: e.client_id, legal_entity_id: e.legal_entity_id, unit_id: e.unit_id });
      } else {
        saved = await employeesApi.create(values);
      }
      saved.warnings.forEach((w) => toast.notify(w, 'warning'));
      toast.success(e ? 'Employee updated' : 'Employee added');
      navigate(`/employees/${saved.id}`);
    } catch (err) {
      setError(applyServerErrors(err, form.setError));
    }
  }, () => setError('Please correct the highlighted fields.'));

  const { control } = form;
  return (
    <>
      <PageHeader title={e ? `Edit ${e.name}` : 'Add employee'} crumbs={[{ label: 'Employees', to: '/employees' }, { label: e ? e.employee_code : 'New' }]}
        actions={<><Button onClick={() => navigate(-1)} color="inherit">Cancel</Button><Button variant="contained" onClick={save} disabled={form.formState.isSubmitting}>Save</Button></>} />
      {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
      <Box component="form" onSubmit={save} noValidate>
        <Section title="Personal details">
          <Grid container spacing={2}>
            <Grid size={{ xs: 12, md: 3 }}><RHFText name="employee_code" control={control} label="Employee code" required /></Grid>
            <Grid size={{ xs: 12, md: 5 }}><RHFText name="name" control={control} label="Full name" required /></Grid>
            <Grid size={{ xs: 12, md: 2 }}><RHFText name="date_of_birth" control={control} label="Date of birth" type="date" required /></Grid>
            <Grid size={{ xs: 12, md: 2 }}><RHFSelect name="gender" control={control} label="Gender" required options={['Male', 'Female', 'Other'].map((g) => ({ value: g, label: g }))} /></Grid>
            <Grid size={{ xs: 12, md: 4 }}><RHFText name="father_spouse_name" control={control} label="Father / spouse name" /></Grid>
            <Grid size={{ xs: 12, md: 4 }}><RHFText name="mobile" control={control} label="Mobile" /></Grid>
            <Grid size={{ xs: 12, md: 4 }}><RHFText name="email" control={control} label="Email" type="email" /></Grid>
            <Grid size={12}><RHFText name="address" control={control} label="Address" multiline minRows={2} /></Grid>
            <Grid size={{ xs: 12, md: 6 }}><RHFText name="emergency_contact_name" control={control} label="Emergency contact name" /></Grid>
            <Grid size={{ xs: 12, md: 6 }}><RHFText name="emergency_contact_number" control={control} label="Emergency contact number" /></Grid>
          </Grid>
        </Section>
        <Section title="Employment & deployment">
          <Grid container spacing={2}>
            <Grid size={{ xs: 12, md: 3 }}><RHFText name="date_of_joining" control={control} label="Date of joining" type="date" required /></Grid>
            <Grid size={{ xs: 12, md: 5 }}>
              {e ? <TextField label="Work order" disabled value={e.work_order_number ?? 'Not deployed'} helperText="Use Transfer on the employee page to change the work order" />
                : <RHFSelect name="work_order_id" control={control} label="Work order" options={workOrders} helperText="Licence and manpower limits are checked on save" />}
            </Grid>
            <Grid size={{ xs: 12, md: 4 }}><RHFSelect name="department" control={control} label="Department" options={lk('DEPARTMENT')} /></Grid>
            <Grid size={{ xs: 12, md: 4 }}><RHFSelect name="designation" control={control} label="Designation" options={lk('DESIGNATION')} /></Grid>
            <Grid size={{ xs: 12, md: 4 }}><RHFSelect name="category" control={control} label="Category" options={lk('EMPLOYEE_CATEGORY')} /></Grid>
            <Grid size={{ xs: 12, md: 4 }}><RHFSelect name="shift" control={control} label="Shift" options={lk('SHIFT')} /></Grid>
          </Grid>
        </Section>
        <Section title="Statutory & identity" subtitle="Stored encrypted and shown masked. Collect identity numbers only where legally permitted.">
          <Grid container spacing={2}>
            <Grid size={{ xs: 12, md: 3 }}><RHFText name="uan" control={control} label="UAN" autoComplete="off" helperText={e?.uan ? `Stored: ${e.uan}. Leave blank to keep.` : undefined} /></Grid>
            <Grid size={{ xs: 12, md: 3 }}><RHFText name="esi_number" control={control} label="ESI number" autoComplete="off" helperText={e?.esi_number ? `Stored: ${e.esi_number}. Leave blank to keep.` : undefined} /></Grid>
            <Grid size={{ xs: 12, md: 3 }}><RHFSelect name="id_proof_type" control={control} label="ID proof type" options={ID_PROOF_TYPES.map((t) => ({ value: t, label: titleCase(t) }))} /></Grid>
            <Grid size={{ xs: 12, md: 3 }}><RHFText name="id_proof_number" control={control} label="ID proof number" autoComplete="off" helperText={e?.id_proof_number ? `Stored: ${e.id_proof_number}. Leave blank to keep.` : undefined} /></Grid>
          </Grid>
        </Section>
        {!e && can('document:create') && <Alert severity="info">After saving, upload the photo, ID proof and address proof from the employee page.</Alert>}
        <Stack direction="row" sx={{ justifyContent: 'flex-end', mt: 2 }} spacing={1}>
          <Button onClick={() => navigate(-1)} color="inherit">Cancel</Button>
          <Button type="submit" variant="contained" disabled={form.formState.isSubmitting}>Save</Button>
        </Stack>
      </Box>
    </>
  );
}
