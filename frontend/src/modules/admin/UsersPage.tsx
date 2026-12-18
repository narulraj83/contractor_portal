import AddIcon from '@mui/icons-material/Add';
import DeleteOutlinedIcon from '@mui/icons-material/DeleteOutlined';
import {
  Alert, Button, Checkbox, Chip, Dialog, DialogActions, DialogContent, DialogTitle, FormControlLabel, FormGroup, Grid,
  IconButton, Stack, Switch, TextField, Typography,
} from '@mui/material';
import { useEffect, useState } from 'react';
import { toApiError } from '../../api/client';
import { usersApi } from '../../api/services';
import { type Column, DataTable } from '../../components/DataTable';
import { FilterBar, SearchBox, SelectFilter } from '../../components/FilterBar';
import { OrgSelect } from '../../components/OrgSelect';
import { PageHeader } from '../../components/PageHeader';
import { ErrorState } from '../../components/States';
import { StatusChip } from '../../components/StatusChip';
import { useAuth } from '../../contexts/AuthContext';
import { useMasters } from '../../contexts/MastersContext';
import { useToast } from '../../contexts/ToastContext';
import { useAsync } from '../../hooks/useAsync';
import { usePagedList } from '../../hooks/usePagedList';
import type { Role, Scope, User } from '../../types';
import { fmtDateTime } from '../../utils/format';
import { PATTERNS, v } from '../../utils/validation';

export default function UsersPage() {
  const { isContractor } = useAuth();
  const roles = useAsync(() => usersApi.roles(), []);
  const [editing, setEditing] = useState<User | null | 'new'>(null);
  const list = usePagedList(usersApi.list, { user_type: '' }, { sort: 'username', order: 'asc' });
  const columns: Column<User>[] = [
    { key: 'username', label: 'Username', sortable: true, render: (u) => <Typography sx={{ fontWeight: 600, fontSize: 14 }}>{u.username}</Typography> },
    { key: 'full_name', label: 'Name', sortable: true },
    { key: 'email', label: 'Email' },
    { key: 'roles', label: 'Roles', render: (u) => <Stack direction="row" spacing={0.5} useFlexGap sx={{ flexWrap: 'wrap' }}>{u.roles.map((r) => <Chip key={r.code} size="small" label={r.name} />)}</Stack> },
    { key: 'scope', label: 'Scope', hide: isContractor, render: (u) => u.user_type === 'CONTRACTOR' ? 'Contractor' : u.all_units_access ? 'All units' : `${u.scopes.length} scope(s)` },
    { key: 'last_login_at', label: 'Last login', render: (u) => fmtDateTime(u.last_login_at) },
    { key: 'is_active', label: 'Status', render: (u) => <>{<StatusChip status={u.is_active ? 'ACTIVE' : 'INACTIVE'} />}{u.locked_until && <Chip size="small" color="error" label="Locked" sx={{ ml: 0.5 }} />}</> },
  ];
  return (
    <>
      <PageHeader title="Users" subtitle={isContractor ? 'Your company\'s portal users' : 'Portal users, roles and unit access'} crumbs={[{ label: 'Users' }]}
        actions={<Button variant="contained" startIcon={<AddIcon />} onClick={() => setEditing('new')}>Add user</Button>} />
      <FilterBar onReset={list.resetFilters}>
        <SearchBox value={list.state.search} onChange={list.setSearch} placeholder="Username, name, email…" />
        {!isContractor && <SelectFilter label="User type" value={list.state.filters.user_type} onChange={(x) => list.setFilter('user_type', x)} options={['CLMS', 'CONTRACTOR']} />}
      </FilterBar>
      <ErrorState error={list.error ?? roles.error} onRetry={list.reload} />
      <DataTable columns={columns} rows={list.rows} loading={list.loading} total={list.total} page={list.state.page}
        pageSize={list.state.pageSize} onPageChange={list.setPage} onPageSizeChange={list.setPageSize} sort={list.state.sort}
        order={list.state.order} onSort={list.setSort} rowKey={(u) => u.id} onRowClick={setEditing} />
      <UserDialog open={editing !== null} user={editing === 'new' ? null : editing} roles={roles.data ?? []}
        onClose={() => setEditing(null)} onSaved={() => { setEditing(null); void list.reload(); }} />
    </>
  );
}

interface Draft {
  username: string; email: string; full_name: string; mobile: string; password: string;
  role_codes: string[]; all_units_access: boolean; scopes: Scope[]; is_active: boolean; unlock: boolean;
}

function UserDialog({ open, user, roles, onClose, onSaved }: { open: boolean; user: User | null; roles: Role[]; onClose: () => void; onSaved: () => void }) {
  const { user: me, isContractor } = useAuth();
  const { allUnits } = useMasters();
  const toast = useToast();
  const [d, setD] = useState<Draft>({ username: '', email: '', full_name: '', mobile: '', password: '', role_codes: [], all_units_access: false, scopes: [], is_active: true, unlock: false });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (!open) return;
    setErrors({});
    setError(null);
    setD(user ? {
      username: user.username, email: user.email, full_name: user.full_name, mobile: user.mobile ?? '', password: '',
      role_codes: user.roles.map((r) => r.code), all_units_access: user.all_units_access, scopes: user.scopes, is_active: user.is_active, unlock: false,
    } : { username: '', email: '', full_name: '', mobile: '', password: '', role_codes: [], all_units_access: false, scopes: [], is_active: true, unlock: false });
  }, [open, user]);
  const userType = user?.user_type ?? (isContractor ? 'CONTRACTOR' : 'CLMS');
  const roleOptions = roles.filter((r) => r.user_type === userType);
  const validate = () => {
    const e: Record<string, string> = {};
    if (!user && (d.username.length < 4 || !PATTERNS.username.test(d.username))) e.username = 'At least 4 characters: letters, digits, . _ -';
    if (!v.email.safeParse(d.email).success) e.email = 'Enter a valid email';
    if (d.full_name.trim().length < 2) e.full_name = 'Name is required';
    if (d.mobile && !PATTERNS.mobile.test(d.mobile)) e.mobile = 'Invalid mobile number';
    if (!user || d.password) {
      const p = v.password.safeParse(d.password);
      if (!p.success) e.password = p.error.issues[0].message;
    }
    if (!d.role_codes.length) e.role_codes = 'Select at least one role';
    if (userType === 'CLMS' && !d.all_units_access && (!d.scopes.length || d.scopes.some((s) => !s.client_id))) e.scopes = 'Grant all-unit access or add at least one complete scope';
    setErrors(e);
    return !Object.keys(e).length;
  };
  const save = async () => {
    if (!validate()) return;
    setBusy(true);
    setError(null);
    const scopes = d.scopes.map(({ client_id, legal_entity_id, unit_id }) => ({ client_id, legal_entity_id, unit_id }));
    try {
      if (user) {
        await usersApi.update(user.id, {
          email: d.email, full_name: d.full_name, mobile: d.mobile || null, role_codes: d.role_codes, is_active: d.is_active,
          ...(userType === 'CLMS' ? { all_units_access: d.all_units_access, scopes } : {}),
          ...(d.password ? { reset_password: d.password } : {}), ...(d.unlock ? { unlock: true } : {}),
        });
      } else {
        await usersApi.create({
          username: d.username, email: d.email, full_name: d.full_name, mobile: d.mobile || null, password: d.password,
          role_codes: d.role_codes, ...(userType === 'CLMS' ? { all_units_access: d.all_units_access, scopes } : { contractor_id: me?.contractor_id }),
        });
      }
      toast.success(user ? 'User updated' : 'User created');
      onSaved();
    } catch (e) {
      const err = toApiError(e);
      setErrors(err.fieldErrors);
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };
  const self = user?.id === me?.id;
  return (
    <Dialog open={open} onClose={onClose} maxWidth="md" fullWidth>
      <DialogTitle>{user ? `Edit ${user.username}` : 'Add user'}</DialogTitle>
      <DialogContent>
        {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
        <Grid container spacing={2} sx={{ mt: 0.5 }}>
          <Grid size={{ xs: 12, md: 6 }}><TextField label="Username *" value={d.username} disabled={!!user} onChange={(e) => setD({ ...d, username: e.target.value })} error={!!errors.username} helperText={errors.username} /></Grid>
          <Grid size={{ xs: 12, md: 6 }}><TextField label="Full name *" value={d.full_name} onChange={(e) => setD({ ...d, full_name: e.target.value })} error={!!errors.full_name} helperText={errors.full_name} /></Grid>
          <Grid size={{ xs: 12, md: 6 }}><TextField label="Email *" value={d.email} onChange={(e) => setD({ ...d, email: e.target.value })} error={!!errors.email} helperText={errors.email} /></Grid>
          <Grid size={{ xs: 12, md: 6 }}><TextField label="Mobile" value={d.mobile} onChange={(e) => setD({ ...d, mobile: e.target.value })} error={!!errors.mobile} helperText={errors.mobile} /></Grid>
          <Grid size={{ xs: 12, md: 6 }}>
            <TextField type="password" autoComplete="new-password" label={user ? 'Reset password' : 'Initial password *'} value={d.password}
              onChange={(e) => setD({ ...d, password: e.target.value })} error={!!errors.password}
              helperText={errors.password ?? (user ? 'Leave blank to keep the current password' : 'Min 10 characters with a letter and a digit. Share it securely.')} />
          </Grid>
          <Grid size={{ xs: 12, md: 6 }}>
            {user && <FormControlLabel control={<Switch checked={d.is_active} disabled={self} onChange={(e) => setD({ ...d, is_active: e.target.checked })} />} label="Active" />}
            {user?.locked_until && <FormControlLabel control={<Switch checked={d.unlock} onChange={(e) => setD({ ...d, unlock: e.target.checked })} />} label="Unlock account" />}
          </Grid>
          <Grid size={12}>
            <Typography variant="subtitle2">Roles *</Typography>
            <FormGroup row>
              {roleOptions.map((r) => (
                <FormControlLabel key={r.code} label={r.name} control={<Checkbox checked={d.role_codes.includes(r.code)}
                  onChange={(e) => setD({ ...d, role_codes: e.target.checked ? [...d.role_codes, r.code] : d.role_codes.filter((c) => c !== r.code) })} />} />
              ))}
            </FormGroup>
            {errors.role_codes && <Typography variant="caption" color="error">{errors.role_codes}</Typography>}
          </Grid>
          {userType === 'CLMS' && (
            <Grid size={12}>
              <Stack direction="row" sx={{ alignItems: 'center', justifyContent: 'space-between' }}>
                <Typography variant="subtitle2">Unit access</Typography>
                <FormControlLabel control={<Switch checked={d.all_units_access} onChange={(e) => setD({ ...d, all_units_access: e.target.checked })} />} label="All units" />
              </Stack>
              {!d.all_units_access && (
                <Stack spacing={1.5}>
                  {d.scopes.map((s, i) => (
                    <Grid container spacing={1.5} key={i} sx={{ alignItems: 'center' }}>
                      <OrgSelect size={3.6} value={{ client_id: s.client_id || null, legal_entity_id: s.legal_entity_id, unit_id: s.unit_id }}
                        onChange={(o) => setD({ ...d, scopes: d.scopes.map((x, j) => (j === i ? { client_id: o.client_id ?? 0, legal_entity_id: o.legal_entity_id, unit_id: o.unit_id } : x)) })} showAll />
                      <Grid size={1}><IconButton aria-label="Remove scope" onClick={() => setD({ ...d, scopes: d.scopes.filter((_, j) => j !== i) })}><DeleteOutlinedIcon /></IconButton></Grid>
                    </Grid>
                  ))}
                  <Typography variant="caption" color="text.secondary">Leave legal entity / unit as "All" to grant the whole client or legal entity. {allUnits.length} units visible to you.</Typography>
                  {errors.scopes && <Typography variant="caption" color="error">{errors.scopes}</Typography>}
                  <Button size="small" startIcon={<AddIcon />} onClick={() => setD({ ...d, scopes: [...d.scopes, { client_id: 0, legal_entity_id: null, unit_id: null }] })} sx={{ alignSelf: 'flex-start' }}>Add scope</Button>
                </Stack>
              )}
            </Grid>
          )}
        </Grid>
      </DialogContent>
      <DialogActions sx={{ px: 3, pb: 2 }}>
        <Button onClick={onClose} color="inherit">Cancel</Button>
        <Button variant="contained" onClick={save} disabled={busy}>Save</Button>
      </DialogActions>
    </Dialog>
  );
}
