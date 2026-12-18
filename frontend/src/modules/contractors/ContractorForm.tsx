import AddIcon from '@mui/icons-material/Add';
import DeleteOutlinedIcon from '@mui/icons-material/DeleteOutlined';
import { Alert, Button, Grid, IconButton, MenuItem, Paper, Stack, TextField, Typography } from '@mui/material';
import { type Control, Controller, useFieldArray, type UseFormReturn } from 'react-hook-form';
import { RHFSelect, RHFText } from '../../components/FormFields';
import { OrgSelect } from '../../components/OrgSelect';
import { Section } from '../../components/Section';
import { useMasters } from '../../contexts/MastersContext';
import type { ContractorForm as Form } from './schema';

export function ContractorFormFields({ form, maskedAccount }: { form: UseFormReturn<Form>; maskedAccount?: string | null }) {
  const { control } = form;
  const { options } = useMasters();
  const opts = (cat: string) => options(cat).map((o) => ({ value: o.code, label: o.label }));
  // States come from the STATE master (Masters > Reference lists) and are stored by label.
  const currentState = form.watch('state');
  const states = options('STATE').map((o) => ({ value: o.label, label: o.label }));
  if (currentState && !states.some((o) => o.value === currentState)) states.push({ value: currentState, label: `${currentState} (inactive)` });
  return (
    <>
      <Section title="Company details">
        <Grid container spacing={2}>
          <Grid size={{ xs: 12, md: 8 }}><RHFText name="name" control={control} label="Company / firm name" required /></Grid>
          <Grid size={{ xs: 12, md: 4 }}><RHFSelect name="company_type" control={control} label="Company type" required options={opts('COMPANY_TYPE')} /></Grid>
          <Grid size={{ xs: 12, md: 4 }}><RHFText name="registration_number" control={control} label="Registration number" required /></Grid>
          <Grid size={{ xs: 12, md: 4 }}><RHFText name="pan" control={control} label="PAN" required slotProps={{ htmlInput: { style: { textTransform: 'uppercase' } } }} /></Grid>
          <Grid size={{ xs: 12, md: 4 }}><RHFText name="gstin" control={control} label="GSTIN" slotProps={{ htmlInput: { style: { textTransform: 'uppercase' } } }} /></Grid>
          <Grid size={12}><RHFText name="registered_address" control={control} label="Registered address" required multiline minRows={2} /></Grid>
          <Grid size={12}><RHFText name="communication_address" control={control} label="Communication address" multiline minRows={2} /></Grid>
          <Grid size={{ xs: 12, md: 4 }}><RHFSelect name="state" control={control} label="State" required options={states} /></Grid>
          <Grid size={{ xs: 12, md: 4 }}><RHFText name="district" control={control} label="District" /></Grid>
          <Grid size={{ xs: 12, md: 4 }}><RHFText name="pin_code" control={control} label="PIN code" required /></Grid>
        </Grid>
      </Section>
      <Section title="Contact person">
        <Grid container spacing={2}>
          <Grid size={{ xs: 12, md: 4 }}><RHFText name="contact.contact_person" control={control} label="Contact person" required /></Grid>
          <Grid size={{ xs: 12, md: 4 }}><RHFText name="contact.designation" control={control} label="Designation" /></Grid>
          <Grid size={{ xs: 12, md: 4 }}><RHFText name="contact.email" control={control} label="Email" required type="email" /></Grid>
          <Grid size={{ xs: 12, md: 4 }}><RHFText name="contact.mobile" control={control} label="Mobile" required /></Grid>
          <Grid size={{ xs: 12, md: 4 }}><RHFText name="contact.alternate_mobile" control={control} label="Alternate mobile" /></Grid>
        </Grid>
      </Section>
      <Section title="Bank details">
        <Grid container spacing={2}>
          <Grid size={{ xs: 12, md: 4 }}><RHFText name="bank_name" control={control} label="Bank name" required /></Grid>
          <Grid size={{ xs: 12, md: 4 }}><RHFText name="bank_branch" control={control} label="Branch" /></Grid>
          <Grid size={{ xs: 12, md: 4 }}><RHFText name="account_holder" control={control} label="Account holder name" required /></Grid>
          <Grid size={{ xs: 12, md: 4 }}>
            <RHFText name="account_number" control={control} label="Account number" required={!maskedAccount}
              helperText={maskedAccount ? `Stored: ${maskedAccount}. Leave blank to keep it.` : 'Stored encrypted'} autoComplete="off" />
          </Grid>
          <Grid size={{ xs: 12, md: 4 }}><RHFText name="ifsc_code" control={control} label="IFSC" required slotProps={{ htmlInput: { style: { textTransform: 'uppercase' } } }} /></Grid>
        </Grid>
      </Section>
      <MappingFields control={control} form={form} />
    </>
  );
}

function MappingFields({ control, form }: { control: Control<Form>; form: UseFormReturn<Form> }) {
  const { fields, append, remove } = useFieldArray({ control, name: 'mappings' });
  const { options } = useMasters();
  const rootError = form.formState.errors.mappings?.root?.message ?? form.formState.errors.mappings?.message;
  return (
    <Section title="Client / unit mapping" subtitle="Units where you provide services"
      actions={<Button startIcon={<AddIcon />} onClick={() => append({ client_id: 0, legal_entity_id: 0, unit_id: 0, contractor_category: null, service_type: null })}>Add unit</Button>}>
      {rootError && <Alert severity="error" sx={{ mb: 2 }}>{rootError}</Alert>}
      {!fields.length && <Typography color="text.secondary">No units mapped yet. At least one unit is required before submission.</Typography>}
      <Stack spacing={1.5}>
        {fields.map((f, i) => (
          <Paper key={f.id} variant="outlined" sx={{ p: 2 }}>
            <Grid container spacing={2} sx={{ alignItems: 'center' }}>
              <Controller control={control} name={`mappings.${i}`} render={({ field, fieldState }) => (
                <OrgSelect size={3}
                  value={{ client_id: field.value.client_id || null, legal_entity_id: field.value.legal_entity_id || null, unit_id: field.value.unit_id || null }}
                  onChange={(o) => field.onChange({ ...field.value, client_id: o.client_id ?? 0, legal_entity_id: o.legal_entity_id ?? 0, unit_id: o.unit_id ?? 0 })}
                  required
                  errors={{ client_id: (fieldState.error as unknown as Record<string, { message?: string }> | undefined)?.client_id?.message, unit_id: (fieldState.error as unknown as Record<string, { message?: string }> | undefined)?.unit_id?.message }}
                />
              )} />
              <Grid size={{ xs: 12, md: 3 }}>
                <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
                  <Controller control={control} name={`mappings.${i}.contractor_category`} render={({ field }) => (
                    <TextField select label="Category" value={field.value ?? ''} onChange={(e) => field.onChange(e.target.value || null)}>
                      <MenuItem value="">—</MenuItem>
                      {options('CONTRACTOR_CATEGORY').map((o) => <MenuItem key={o.code} value={o.code}>{o.label}</MenuItem>)}
                    </TextField>
                  )} />
                  <IconButton onClick={() => remove(i)} aria-label="Remove unit"><DeleteOutlinedIcon /></IconButton>
                </Stack>
              </Grid>
              <Grid size={{ xs: 12, md: 3 }}>
                <Controller control={control} name={`mappings.${i}.service_type`} render={({ field }) => (
                  <TextField select label="Service type" value={field.value ?? ''} onChange={(e) => field.onChange(e.target.value || null)}>
                    <MenuItem value="">—</MenuItem>
                    {options('SERVICE_TYPE').map((o) => <MenuItem key={o.code} value={o.code}>{o.label}</MenuItem>)}
                  </TextField>
                )} />
              </Grid>
            </Grid>
          </Paper>
        ))}
      </Stack>
    </Section>
  );
}
