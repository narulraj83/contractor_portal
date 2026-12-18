import AddIcon from '@mui/icons-material/Add';
import PlayCircleOutlinedIcon from '@mui/icons-material/PlayCircleOutlined';
import {
  Alert, Button, Checkbox, Chip, Dialog, DialogActions, DialogContent, DialogTitle, FormControlLabel, Grid, MenuItem,
  Stack, Switch, Tab, Tabs, TextField, Typography,
} from '@mui/material';
import { useEffect, useState } from 'react';
import { toApiError } from '../../api/client';
import { adminApi } from '../../api/services';
import { type Column, DataTable } from '../../components/DataTable';
import { PageHeader } from '../../components/PageHeader';
import { Section } from '../../components/Section';
import { ErrorState, LoadingState } from '../../components/States';
import { useAuth } from '../../contexts/AuthContext';
import { useToast } from '../../contexts/ToastContext';
import { useAsync } from '../../hooks/useAsync';
import type { DocumentCategory, Setting } from '../../types';
import { fmtDateTime, titleCase } from '../../utils/format';

export default function SettingsPage() {
  const [tab, setTab] = useState(0);
  return (
    <>
      <PageHeader title="Settings" subtitle="Alert intervals, workflow rules and document categories" crumbs={[{ label: 'Settings' }]} />
      <Tabs value={tab} onChange={(_, v) => setTab(v)} sx={{ mb: 2, borderBottom: 1, borderColor: 'divider' }}>
        <Tab label="Rules & alerts" />
        <Tab label="Document categories" />
      </Tabs>
      {tab === 0 ? <Rules /> : <Categories />}
    </>
  );
}

function parse(kind: Setting['kind'], text: string): unknown {
  if (kind === 'int') {
    if (!/^\d+$/.test(text.trim())) throw new Error('Enter a whole number');
    return Number(text);
  }
  if (kind === 'int_list') {
    const parts = text.split(',').map((s) => s.trim()).filter(Boolean);
    if (!parts.every((p) => /^\d+$/.test(p))) throw new Error('Enter comma-separated whole numbers, e.g. 90, 60, 30');
    return [...new Set(parts.map(Number))].sort((a, b) => b - a);
  }
  return text.split(',').map((s) => s.trim()).filter(Boolean);
}

function Rules() {
  const { can } = useAuth();
  const toast = useToast();
  const res = useAsync(() => adminApi.settings(), []);
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const editable = can('settings:manage');
  useEffect(() => {
    if (res.data) setDrafts(Object.fromEntries(res.data.settings.filter((s) => s.kind !== 'bool').map((s) => [s.key, Array.isArray(s.value) ? s.value.join(', ') : String(s.value)])));
  }, [res.data]);
  if (res.loading && !res.data) return <LoadingState />;
  if (res.error) return <ErrorState error={res.error} onRetry={res.reload} />;
  const save = async (s: Setting, value: unknown) => {
    try {
      await adminApi.updateSetting(s.key, value);
      setErrors((e) => ({ ...e, [s.key]: '' }));
      toast.success(`${s.description} saved`);
      void res.reload();
    } catch (e) {
      setErrors((x) => ({ ...x, [s.key]: e instanceof Error && !('status' in e) ? e.message : toApiError(e).message }));
    }
  };
  const groups = [...new Set(res.data!.settings.map((s) => s.category))];
  return (
    <>
      {groups.map((g) => (
        <Section key={g} title={titleCase(g)}>
          <Stack spacing={2}>
            {res.data!.settings.filter((s) => s.category === g).map((s) => (
              <Grid container spacing={2} key={s.key} sx={{ alignItems: 'center' }}>
                <Grid size={{ xs: 12, md: 5 }}>
                  <Typography sx={{ fontWeight: 500 }}>{s.description}</Typography>
                  <Typography variant="caption" color="text.secondary">{s.key}{s.updated_at ? ` · updated ${fmtDateTime(s.updated_at)}` : ' · default'}</Typography>
                </Grid>
                <Grid size={{ xs: 12, md: 7 }}>
                  {s.kind === 'bool' ? (
                    <Switch checked={Boolean(s.value)} disabled={!editable} onChange={(e) => save(s, e.target.checked)} />
                  ) : s.key === 'notifications.email_events' ? (
                    <EventPicker value={s.value as string[]} events={res.data!.events} disabled={!editable} onSave={(v) => save(s, v)} />
                  ) : (
                    <Stack direction="row" spacing={1}>
                      <TextField value={drafts[s.key] ?? ''} disabled={!editable} onChange={(e) => setDrafts({ ...drafts, [s.key]: e.target.value })}
                        error={!!errors[s.key]} helperText={errors[s.key] || (s.kind === 'int_list' ? 'Days before expiry, comma-separated (0 = on expiry day)' : undefined)} />
                      {editable && <Button onClick={() => { try { void save(s, parse(s.kind, drafts[s.key] ?? '')); } catch (e) { setErrors({ ...errors, [s.key]: (e as Error).message }); } }}>Save</Button>}
                    </Stack>
                  )}
                </Grid>
              </Grid>
            ))}
          </Stack>
        </Section>
      ))}
      {editable && (
        <Section title="Background jobs" subtitle="Expiry alerts run daily; run them now after changing intervals">
          <Button variant="outlined" startIcon={<PlayCircleOutlinedIcon />} disabled={busy} onClick={async () => {
            setBusy(true);
            try {
              const r = await adminApi.runExpiryCheck();
              toast.success(`Expiry check complete: ${Object.entries(r).map(([k, v]) => `${titleCase(k)} ${v}`).join(', ')}`);
            } catch (e) { toast.error(e); } finally { setBusy(false); }
          }}>Run expiry check now</Button>
        </Section>
      )}
    </>
  );
}

function EventPicker({ value, events, disabled, onSave }: { value: string[]; events: string[]; disabled: boolean; onSave: (v: string[]) => void }) {
  const all = value.includes('*');
  return (
    <Stack>
      <FormControlLabel control={<Switch checked={all} disabled={disabled} onChange={(e) => onSave(e.target.checked ? ['*'] : events)} />} label="Email all events" />
      {!all && (
        <Stack direction="row" useFlexGap sx={{ flexWrap: 'wrap' }}>
          {events.map((ev) => (
            <FormControlLabel key={ev} label={titleCase(ev)} control={<Checkbox size="small" checked={value.includes(ev)} disabled={disabled}
              onChange={(e) => onSave(e.target.checked ? [...value, ev] : value.filter((x) => x !== ev))} />} />
          ))}
        </Stack>
      )}
    </Stack>
  );
}

const ENTITY_TYPES = ['CONTRACTOR', 'LICENCE', 'LICENCE_RENEWAL', 'WORK_ORDER', 'EMPLOYEE', 'STATUTORY'];
const EXTS = ['pdf', 'jpg', 'jpeg', 'png', 'xls', 'xlsx'];

function Categories() {
  const { can } = useAuth();
  const res = useAsync(() => adminApi.categories(), []);
  const [edit, setEdit] = useState<DocumentCategory | 'new' | null>(null);
  const columns: Column<DocumentCategory>[] = [
    { key: 'name', label: 'Category', render: (c) => <><Typography sx={{ fontWeight: 600, fontSize: 14 }}>{c.name}</Typography><Typography variant="caption" color="text.secondary">{c.code}</Typography></> },
    { key: 'entity_type', label: 'Applies to', render: (c) => titleCase(c.entity_type) },
    { key: 'group_name', label: 'Group' },
    { key: 'flags', label: 'Rules', render: (c) => <Stack direction="row" spacing={0.5}>{c.is_mandatory && <Chip size="small" color="warning" label="Mandatory" />}{c.requires_expiry && <Chip size="small" label="Expiry" />}{c.requires_number && <Chip size="small" label="Number" />}</Stack> },
    { key: 'allowed_extensions', label: 'File types', render: (c) => (c.allowed_extensions ?? EXTS).join(', ') },
    { key: 'is_active', label: 'Active', render: (c) => (c.is_active ? 'Yes' : 'No') },
  ];
  return (
    <>
      {can('settings:manage') && <Stack direction="row" sx={{ justifyContent: 'flex-end', mb: 1.5 }}><Button variant="contained" startIcon={<AddIcon />} onClick={() => setEdit('new')}>Add category</Button></Stack>}
      <ErrorState error={res.error} onRetry={res.reload} />
      <DataTable dense columns={columns} rows={res.data ?? []} loading={res.loading} rowKey={(c) => c.id} onRowClick={can('settings:manage') ? setEdit : undefined} />
      <CategoryDialog cat={edit} onClose={() => setEdit(null)} onSaved={() => { setEdit(null); void res.reload(); }} />
    </>
  );
}

function CategoryDialog({ cat, onClose, onSaved }: { cat: DocumentCategory | 'new' | null; onClose: () => void; onSaved: () => void }) {
  const toast = useToast();
  const blank = { code: '', name: '', entity_type: 'STATUTORY', group_name: 'Statutory', is_mandatory: false, requires_expiry: false, requires_number: false, allowed_extensions: null as string[] | null, max_size_mb: null as number | null, sort_order: 0, description: '', is_active: true };
  const [d, setD] = useState(blank);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    setError(null);
    if (cat && cat !== 'new') setD({ ...cat, description: cat.description ?? '' });
    else setD(blank);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cat]);
  const save = async () => {
    try {
      await adminApi.saveCategory(cat === 'new' ? null : cat!.id, { ...d, description: d.description || null });
      toast.success('Category saved');
      onSaved();
    } catch (e) {
      setError(toApiError(e).message);
    }
  };
  const flag = (k: 'is_mandatory' | 'requires_expiry' | 'requires_number' | 'is_active', label: string) => (
    <FormControlLabel control={<Switch checked={d[k]} onChange={(e) => setD({ ...d, [k]: e.target.checked })} />} label={label} />
  );
  return (
    <Dialog open={!!cat} onClose={onClose} maxWidth="sm" fullWidth>
      <DialogTitle>{cat === 'new' ? 'Add document category' : 'Edit document category'}</DialogTitle>
      <DialogContent>
        {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
        <Grid container spacing={2} sx={{ mt: 0.5 }}>
          <Grid size={6}><TextField label="Code *" value={d.code} disabled={cat !== 'new'} onChange={(e) => setD({ ...d, code: e.target.value.toUpperCase().replace(/[^A-Z0-9_]/g, '_') })} /></Grid>
          <Grid size={6}><TextField label="Name *" value={d.name} onChange={(e) => setD({ ...d, name: e.target.value })} /></Grid>
          <Grid size={6}><TextField select label="Applies to *" value={d.entity_type} disabled={cat !== 'new'} onChange={(e) => setD({ ...d, entity_type: e.target.value })}>{ENTITY_TYPES.map((t) => <MenuItem key={t} value={t}>{titleCase(t)}</MenuItem>)}</TextField></Grid>
          <Grid size={6}><TextField label="Group *" value={d.group_name} onChange={(e) => setD({ ...d, group_name: e.target.value })} /></Grid>
          <Grid size={6}><TextField type="number" label="Max size (MB)" value={d.max_size_mb ?? ''} onChange={(e) => setD({ ...d, max_size_mb: e.target.value ? Number(e.target.value) : null })} /></Grid>
          <Grid size={6}><TextField type="number" label="Sort order" value={d.sort_order} onChange={(e) => setD({ ...d, sort_order: Number(e.target.value) })} /></Grid>
          <Grid size={12}>
            <Typography variant="subtitle2">Allowed file types (none selected = all)</Typography>
            {EXTS.map((x) => (
              <FormControlLabel key={x} label={x.toUpperCase()} control={<Checkbox size="small" checked={!!d.allowed_extensions?.includes(x)}
                onChange={(e) => { const cur = d.allowed_extensions ?? []; const next = e.target.checked ? [...cur, x] : cur.filter((y) => y !== x); setD({ ...d, allowed_extensions: next.length ? next : null }); }} />} />
            ))}
          </Grid>
          <Grid size={12}>{flag('is_mandatory', 'Mandatory')}{flag('requires_expiry', 'Requires expiry date')}{flag('requires_number', 'Requires document number')}{flag('is_active', 'Active')}</Grid>
          <Grid size={12}><TextField label="Description" value={d.description} onChange={(e) => setD({ ...d, description: e.target.value })} /></Grid>
        </Grid>
      </DialogContent>
      <DialogActions sx={{ px: 3, pb: 2 }}>
        <Button onClick={onClose} color="inherit">Cancel</Button>
        <Button variant="contained" onClick={save}>Save</Button>
      </DialogActions>
    </Dialog>
  );
}
