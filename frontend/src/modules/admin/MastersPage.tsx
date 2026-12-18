import AddIcon from '@mui/icons-material/Add';
import EditOutlinedIcon from '@mui/icons-material/EditOutlined';
import {
  Alert, Box, Button, Chip, Dialog, DialogActions, DialogContent, DialogTitle, FormControlLabel, Grid, IconButton, List,
  ListItemButton, ListItemText, MenuItem, Paper, Stack, Switch, Tab, Tabs, TextField, Typography,
} from '@mui/material';
import { useEffect, useState } from 'react';
import { toApiError } from '../../api/client';
import { mastersApi } from '../../api/services';
import { type Column, DataTable } from '../../components/DataTable';
import { PageHeader } from '../../components/PageHeader';
import { ErrorState, LoadingState } from '../../components/States';
import { useMasters } from '../../contexts/MastersContext';
import { useToast } from '../../contexts/ToastContext';
import { useAsync } from '../../hooks/useAsync';
import type { Lookup } from '../../types';
import { titleCase } from '../../utils/format';

const CATEGORIES = ['COMPANY_TYPE', 'CONTRACTOR_CATEGORY', 'SERVICE_TYPE', 'LICENCE_TYPE', 'DEPARTMENT', 'DESIGNATION', 'EMPLOYEE_CATEGORY', 'SHIFT', 'WORK_ORDER_TYPE', 'STATE'];

type OrgKind = 'client' | 'legal_entity' | 'unit';
interface OrgEdit { kind: OrgKind; id: number | null; parentId?: number; values: Record<string, string | boolean> }

export default function MastersPage() {
  const [tab, setTab] = useState(0);
  return (
    <>
      <PageHeader title="Masters" subtitle="Organisation structure and reference lists" crumbs={[{ label: 'Masters' }]} />
      <Tabs value={tab} onChange={(_, v) => setTab(v)} sx={{ mb: 2, borderBottom: 1, borderColor: 'divider' }}>
        <Tab label="Clients, legal entities & units" /><Tab label="Reference lists" />
      </Tabs>
      {tab === 0 ? <OrgTree /> : <Lookups />}
    </>
  );
}

function OrgTree() {
  const masters = useMasters();
  const tree = useAsync(() => mastersApi.orgTree(true), []);
  const [edit, setEdit] = useState<OrgEdit | null>(null);
  if (tree.loading && !tree.data) return <LoadingState />;
  if (tree.error) return <ErrorState error={tree.error} onRetry={tree.reload} />;
  const base = (x: { code: string; name: string; external_code: string | null; is_active: boolean }) => ({ code: x.code, name: x.name, external_code: x.external_code ?? '', is_active: x.is_active });
  const inactive = (a: boolean) => !a && <Chip size="small" label="Inactive" sx={{ ml: 1 }} />;
  return (
    <>
      <Stack direction="row" sx={{ justifyContent: 'flex-end', mb: 1.5 }}>
        <Button variant="contained" startIcon={<AddIcon />} onClick={() => setEdit({ kind: 'client', id: null, values: { code: '', name: '', external_code: '', is_active: true } })}>Add client</Button>
      </Stack>
      <Stack spacing={2}>
        {(tree.data ?? []).map((c) => (
          <Paper key={c.id} variant="outlined" sx={{ p: 2 }}>
            <Stack direction="row" sx={{ alignItems: 'center', justifyContent: 'space-between' }}>
              <Typography variant="h6">{c.name} <Typography component="span" color="text.secondary">({c.code})</Typography>{inactive(c.is_active)}</Typography>
              <Box>
                <IconButton aria-label="Edit client" onClick={() => setEdit({ kind: 'client', id: c.id, values: base(c) })}><EditOutlinedIcon /></IconButton>
                <Button size="small" startIcon={<AddIcon />} onClick={() => setEdit({ kind: 'legal_entity', id: null, parentId: c.id, values: { code: '', name: '', external_code: '', is_active: true } })}>Legal entity</Button>
              </Box>
            </Stack>
            {c.legal_entities.map((l) => (
              <Box key={l.id} sx={{ ml: 3, mt: 1.5, pl: 2, borderLeft: '2px solid', borderColor: 'divider' }}>
                <Stack direction="row" sx={{ alignItems: 'center', justifyContent: 'space-between' }}>
                  <Typography sx={{ fontWeight: 600 }}>{l.name} <Typography component="span" color="text.secondary" variant="body2">({l.code})</Typography>{inactive(l.is_active)}</Typography>
                  <Box>
                    <IconButton size="small" aria-label="Edit legal entity" onClick={() => setEdit({ kind: 'legal_entity', id: l.id, parentId: c.id, values: base(l) })}><EditOutlinedIcon fontSize="small" /></IconButton>
                    <Button size="small" startIcon={<AddIcon />} onClick={() => setEdit({ kind: 'unit', id: null, parentId: l.id, values: { code: '', name: '', external_code: '', is_active: true, address: '', state: '' } })}>Unit</Button>
                  </Box>
                </Stack>
                <Stack direction="row" useFlexGap spacing={1} sx={{ flexWrap: 'wrap', mt: 0.5 }}>
                  {l.units.map((u) => (
                    <Chip key={u.id} label={`${u.name} (${u.code})${u.is_active ? '' : ' · inactive'}`} variant="outlined" onClick={() => setEdit({ kind: 'unit', id: u.id, parentId: l.id, values: { ...base(u), address: u.address ?? '', state: u.state ?? '' } })} />
                  ))}
                  {!l.units.length && <Typography variant="caption" color="text.secondary">No units</Typography>}
                </Stack>
              </Box>
            ))}
          </Paper>
        ))}
      </Stack>
      <OrgDialog edit={edit} onClose={() => setEdit(null)} onSaved={() => { setEdit(null); void tree.reload(); void masters.reload(); }} />
    </>
  );
}

function OrgDialog({ edit, onClose, onSaved }: { edit: OrgEdit | null; onClose: () => void; onSaved: () => void }) {
  const toast = useToast();
  const { options } = useMasters();
  const [v, setV] = useState<Record<string, string | boolean>>({});
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { if (edit) { setV(edit.values); setError(null); } }, [edit]);
  if (!edit) return null;
  const save = async () => {
    const body: Record<string, unknown> = { ...v, external_code: v.external_code || null };
    try {
      if (edit.kind === 'client') await mastersApi.saveClient(edit.id, body);
      if (edit.kind === 'legal_entity') await mastersApi.saveLegalEntity(edit.id, { ...body, client_id: edit.parentId });
      if (edit.kind === 'unit') await mastersApi.saveUnit(edit.id, { ...body, legal_entity_id: edit.parentId, address: v.address || null, state: v.state || null });
      toast.success(`${titleCase(edit.kind)} saved`);
      onSaved();
    } catch (e) {
      setError(toApiError(e).message);
    }
  };
  const field = (k: string, label: string, grid = 6) => (
    <Grid size={grid}><TextField label={label} value={String(v[k] ?? '')} onChange={(e) => setV({ ...v, [k]: e.target.value })} /></Grid>
  );
  return (
    <Dialog open onClose={onClose} maxWidth="sm" fullWidth>
      <DialogTitle>{edit.id ? 'Edit' : 'Add'} {titleCase(edit.kind)}</DialogTitle>
      <DialogContent>
        {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
        <Grid container spacing={2} sx={{ mt: 0.5 }}>
          {field('code', 'Code *')}
          {field('external_code', 'External / CLMS code')}
          {field('name', 'Name *', 12)}
          {edit.kind === 'unit' && field('address', 'Address', 12)}
          {edit.kind === 'unit' && (() => {
            // States come from the STATE reference list and are stored by label.
            const cur = String(v.state ?? '');
            const states = options('STATE').map((o) => o.label);
            return (
              <Grid size={6}>
                <TextField select label="State" value={cur} onChange={(e) => setV({ ...v, state: e.target.value })}>
                  <MenuItem value=""><em>None</em></MenuItem>
                  {states.map((s) => <MenuItem key={s} value={s}>{s}</MenuItem>)}
                  {cur && !states.includes(cur) && <MenuItem value={cur}>{cur} (inactive)</MenuItem>}
                </TextField>
              </Grid>
            );
          })()}
          <Grid size={12}><FormControlLabel control={<Switch checked={Boolean(v.is_active)} onChange={(e) => setV({ ...v, is_active: e.target.checked })} />} label="Active" /></Grid>
        </Grid>
      </DialogContent>
      <DialogActions sx={{ px: 3, pb: 2 }}><Button onClick={onClose} color="inherit">Cancel</Button><Button variant="contained" onClick={save}>Save</Button></DialogActions>
    </Dialog>
  );
}

function Lookups() {
  const masters = useMasters();
  const [cat, setCat] = useState(CATEGORIES[0]);
  const res = useAsync(() => mastersApi.lookups(cat, true), [cat]);
  const [edit, setEdit] = useState<Partial<Lookup> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const toast = useToast();
  const columns: Column<Lookup>[] = [
    { key: 'code', label: 'Code' },
    { key: 'label', label: 'Label' },
    { key: 'sort_order', label: 'Order', align: 'right' },
    { key: 'attributes', label: 'Attributes', render: (l) => (l.attributes ? JSON.stringify(l.attributes) : '—') },
    { key: 'is_active', label: 'Active', render: (l) => (l.is_active ? 'Yes' : 'No') },
  ];
  const save = async () => {
    if (!edit) return;
    try {
      await mastersApi.saveLookup(edit.id ?? null, { category: cat, code: edit.code, label: edit.label, sort_order: edit.sort_order ?? 0, attributes: edit.attributes ?? null, is_active: edit.is_active ?? true });
      toast.success('Saved');
      setEdit(null);
      void res.reload();
      void masters.reload();
    } catch (e) {
      setError(toApiError(e).message);
    }
  };
  return (
    <Grid container spacing={2.5}>
      <Grid size={{ xs: 12, md: 3 }}>
        <Paper variant="outlined">
          <List dense>
            {CATEGORIES.map((c) => <ListItemButton key={c} selected={c === cat} onClick={() => setCat(c)}><ListItemText primary={titleCase(c)} /></ListItemButton>)}
          </List>
        </Paper>
      </Grid>
      <Grid size={{ xs: 12, md: 9 }}>
        <Stack direction="row" sx={{ justifyContent: 'space-between', alignItems: 'center', mb: 1.5 }}>
          <Typography variant="h6">{titleCase(cat)}</Typography>
          <Button variant="contained" startIcon={<AddIcon />} onClick={() => { setError(null); setEdit({ is_active: true, sort_order: (res.data?.length ?? 0) + 1 }); }}>Add value</Button>
        </Stack>
        <ErrorState error={res.error} onRetry={res.reload} />
        <DataTable dense columns={columns} rows={res.data ?? []} loading={res.loading} rowKey={(l) => l.id} onRowClick={(l) => { setError(null); setEdit(l); }} />
      </Grid>
      <Dialog open={!!edit} onClose={() => setEdit(null)} maxWidth="xs" fullWidth>
        <DialogTitle>{edit?.id ? 'Edit value' : 'Add value'}</DialogTitle>
        <DialogContent>
          {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
          <Stack spacing={2} sx={{ mt: 1 }}>
            <TextField label="Code *" value={edit?.code ?? ''} disabled={!!edit?.id} onChange={(e) => setEdit({ ...edit, code: e.target.value })} />
            <TextField label="Label *" value={edit?.label ?? ''} onChange={(e) => setEdit({ ...edit, label: e.target.value })} />
            <TextField type="number" label="Sort order" value={edit?.sort_order ?? 0} onChange={(e) => setEdit({ ...edit, sort_order: Number(e.target.value) })} />
            {cat === 'LICENCE_TYPE' && <FormControlLabel control={<Switch checked={Boolean(edit?.attributes?.mandatory)} onChange={(e) => setEdit({ ...edit, attributes: { ...(edit?.attributes ?? {}), mandatory: e.target.checked } })} />} label="Mandatory for deployment" />}
            <FormControlLabel control={<Switch checked={edit?.is_active ?? true} onChange={(e) => setEdit({ ...edit, is_active: e.target.checked })} />} label="Active" />
          </Stack>
        </DialogContent>
        <DialogActions><Button onClick={() => setEdit(null)} color="inherit">Cancel</Button><Button variant="contained" onClick={save}>Save</Button></DialogActions>
      </Dialog>
    </Grid>
  );
}
