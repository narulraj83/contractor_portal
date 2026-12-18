import { Grid, MenuItem, TextField } from '@mui/material';
import { useMasters } from '../contexts/MastersContext';

export interface OrgValue {
  client_id: number | null;
  legal_entity_id: number | null;
  unit_id: number | null;
}

/** Cascading Client → Legal entity → Unit selector. `allowedUnitIds` restricts the choices. */
export function OrgSelect({ value, onChange, required, allowedUnitIds, errors, disabled, size = 4, showAll }: {
  value: OrgValue;
  onChange: (v: OrgValue) => void;
  required?: boolean;
  allowedUnitIds?: number[];
  errors?: Partial<Record<keyof OrgValue, string>>;
  disabled?: boolean;
  size?: number;
  showAll?: boolean;
}) {
  const { orgTree } = useMasters();
  const allowed = allowedUnitIds ? new Set(allowedUnitIds) : null;
  const clients = orgTree
    .map((c) => ({ ...c, legal_entities: c.legal_entities.map((l) => ({ ...l, units: l.units.filter((u) => !allowed || allowed.has(u.id)) })).filter((l) => l.units.length) }))
    .filter((c) => c.legal_entities.length);
  const client = clients.find((c) => c.id === value.client_id);
  const le = client?.legal_entities.find((l) => l.id === value.legal_entity_id);
  const star = required ? ' *' : '';
  const empty = showAll ? 'All' : 'Select…';
  return (
    <>
      <Grid size={{ xs: 12, md: size }}>
        <TextField select label={`Client${star}`} value={value.client_id ?? ''} disabled={disabled}
          error={!!errors?.client_id} helperText={errors?.client_id}
          onChange={(e) => onChange({ client_id: e.target.value === '' ? null : Number(e.target.value), legal_entity_id: null, unit_id: null })}>
          <MenuItem value=""><em>{empty}</em></MenuItem>
          {clients.map((c) => <MenuItem key={c.id} value={c.id}>{c.name}</MenuItem>)}
        </TextField>
      </Grid>
      <Grid size={{ xs: 12, md: size }}>
        <TextField select label={`Legal entity${star}`} value={value.legal_entity_id ?? ''} disabled={disabled || !client}
          error={!!errors?.legal_entity_id} helperText={errors?.legal_entity_id}
          onChange={(e) => onChange({ ...value, legal_entity_id: e.target.value === '' ? null : Number(e.target.value), unit_id: null })}>
          <MenuItem value=""><em>{empty}</em></MenuItem>
          {(client?.legal_entities ?? []).map((l) => <MenuItem key={l.id} value={l.id}>{l.name}</MenuItem>)}
        </TextField>
      </Grid>
      <Grid size={{ xs: 12, md: size }}>
        <TextField select label={`Unit${star}`} value={value.unit_id ?? ''} disabled={disabled || !le}
          error={!!errors?.unit_id} helperText={errors?.unit_id}
          onChange={(e) => onChange({ ...value, unit_id: e.target.value === '' ? null : Number(e.target.value) })}>
          <MenuItem value=""><em>{empty}</em></MenuItem>
          {(le?.units ?? []).map((u) => <MenuItem key={u.id} value={u.id}>{u.name}</MenuItem>)}
        </TextField>
      </Grid>
    </>
  );
}
