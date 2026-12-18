import AutoAwesomeOutlinedIcon from '@mui/icons-material/AutoAwesomeOutlined';
import {
  Alert, Box, Button, Chip, Dialog, DialogActions, DialogContent, DialogTitle, Grid, Stack, Table, TableBody,
  TableCell, TableHead, TableRow, Typography,
} from '@mui/material';
import { useState } from 'react';
import { useNavigate, useParams } from 'react-router';
import { toApiError } from '../../api/client';
import { aiApi, documentsApi, licencesApi } from '../../api/services';
import { ActionDialog } from '../../components/ActionDialog';
import { DetailGrid } from '../../components/DetailGrid';
import { DocumentPanel } from '../../components/DocumentPanel';
import { HistoryTimeline } from '../../components/HistoryTimeline';
import { PageHeader } from '../../components/PageHeader';
import { Section } from '../../components/Section';
import { ErrorState, LoadingState } from '../../components/States';
import { StatusChip } from '../../components/StatusChip';
import { useAuth } from '../../contexts/AuthContext';
import { useToast } from '../../contexts/ToastContext';
import { useAsync } from '../../hooks/useAsync';
import type { Extraction, Licence, Renewal } from '../../types';
import { daysLeftLabel, fmtDate, fmtDateTime, titleCase } from '../../utils/format';
import { LicenceDialog, RenewalDialog } from './LicenceDialogs';

type Act = { kind: 'submit' | 'delete' | 'approve' | 'reject' | 'submitRenewal' | 'approveRenewal' | 'rejectRenewal'; renewal?: Renewal } | null;

export default function LicenceDetailPage() {
  const id = Number(useParams().id);
  const navigate = useNavigate();
  const { can, isContractor } = useAuth();
  const toast = useToast();
  const [edit, setEdit] = useState(false);
  const [renew, setRenew] = useState<{ renewal?: Renewal } | null>(null);
  const [act, setAct] = useState<Act>(null);
  const [extraction, setExtraction] = useState<Extraction | null>(null);
  const lic = useAsync(() => licencesApi.get(id), [id]);
  const history = useAsync(() => licencesApi.history(id), [id, lic.data?.approval_status, lic.data?.renewal_count, lic.data?.open_renewal_status]);
  const l = lic.data;
  if (lic.loading && !l) return <LoadingState />;
  if (lic.error) return <ErrorState error={lic.error} onRetry={lic.reload} />;
  if (!l) return null;

  const editable = isContractor && can('licence:edit') && ['DRAFT', 'REJECTED'].includes(l.approval_status);
  const openRenewal = history.data?.renewals.find((r) => r.id === l.open_renewal_id) ?? null;
  const canRenew = isContractor && can('licence:create') && l.approval_status === 'APPROVED' && !l.open_renewal_id;
  const refresh = () => { void lic.reload(); void history.reload(); };

  const runExtraction = async () => {
    try {
      const docs = await documentsApi.list({ entity_type: 'LICENCE', entity_id: l.id, page_size: 1 });
      if (!docs.items[0]) {
        toast.notify('Upload the licence copy first', 'warning');
        return;
      }
      setExtraction(await aiApi.extractLicence(docs.items[0].id));
    } catch (e) {
      toast.error(e);
    }
  };
  const applyExtraction = async () => {
    if (!extraction) return;
    const f = Object.fromEntries(extraction.fields.map((x) => [x.field, x.value]));
    try {
      const updated = await licencesApi.update(l.id, {
        client_id: l.client_id, legal_entity_id: l.legal_entity_id, unit_id: l.unit_id, licence_type: l.licence_type,
        licence_number: f.licence_number ?? l.licence_number, issue_date: f.issue_date ?? l.issue_date,
        expiry_date: f.expiry_date ?? l.expiry_date, approved_manpower: f.approved_manpower ?? l.approved_manpower,
        issuing_authority: f.issuing_authority ?? l.issuing_authority, work_location: l.work_location, remarks: l.remarks,
      });
      lic.setData(updated);
      setExtraction(null);
      toast.success('Licence updated from the extracted values');
    } catch (e) {
      toast.error(toApiError(e).message);
    }
  };

  const ACTS = {
    submit: { title: 'Submit licence for approval', label: 'Submit', color: 'primary', remarks: 'none', go: async () => { lic.setData(await licencesApi.submit(l.id)); toast.success('Licence submitted'); } },
    delete: { title: 'Delete draft licence', label: 'Delete', color: 'error', remarks: 'none', go: async () => { await licencesApi.remove(l.id); toast.success('Licence deleted'); navigate('/licences'); } },
    approve: { title: 'Approve licence', label: 'Approve', color: 'success', remarks: 'optional', go: async (r: string) => { lic.setData(await licencesApi.approve(l.id, r || null)); toast.success('Licence approved'); } },
    reject: { title: 'Reject licence', label: 'Reject', color: 'error', remarks: 'required', go: async (r: string) => { lic.setData(await licencesApi.reject(l.id, r)); toast.success('Licence rejected'); } },
    submitRenewal: { title: 'Submit renewal application', label: 'Submit', color: 'primary', remarks: 'none', go: async () => { await licencesApi.submitRenewal(act!.renewal!.id); toast.success('Renewal submitted'); refresh(); } },
    approveRenewal: { title: 'Approve renewal', label: 'Approve', color: 'success', remarks: 'optional', go: async (r: string) => { await licencesApi.approveRenewal(l.id, act!.renewal!.id, r || null); toast.success('Renewal approved — licence updated'); refresh(); } },
    rejectRenewal: { title: 'Reject renewal', label: 'Reject', color: 'error', remarks: 'required', go: async (r: string) => { await licencesApi.rejectRenewal(l.id, act!.renewal!.id, r); toast.success('Renewal rejected'); refresh(); } },
  } as const;
  const a = act ? ACTS[act.kind] : null;

  return (
    <>
      <PageHeader
        title={`${l.licence_type_label ?? l.licence_type} · ${l.licence_number}`}
        subtitle={<Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}><StatusChip status={l.approval_status} /><StatusChip status={l.validity} /><span>{l.contractor_name} · {l.unit_name}</span></Stack>}
        crumbs={[{ label: 'Licences', to: '/licences' }, { label: l.licence_number }]}
        actions={<>
          {editable && <Button variant="outlined" onClick={() => setEdit(true)}>Edit</Button>}
          {editable && can('ai:use') && <Button startIcon={<AutoAwesomeOutlinedIcon />} onClick={runExtraction}>Auto-fill from document</Button>}
          {editable && can('licence:submit') && <Button variant="contained" onClick={() => setAct({ kind: 'submit' })}>Submit</Button>}
          {isContractor && can('licence:delete') && l.approval_status === 'DRAFT' && <Button color="error" onClick={() => setAct({ kind: 'delete' })}>Delete</Button>}
          {!isContractor && l.approval_status === 'SUBMITTED' && can('licence:approve') && <Button variant="contained" color="success" onClick={() => setAct({ kind: 'approve' })}>Approve</Button>}
          {!isContractor && l.approval_status === 'SUBMITTED' && can('licence:reject') && <Button variant="contained" color="error" onClick={() => setAct({ kind: 'reject' })}>Reject</Button>}
          {canRenew && <Button variant="contained" onClick={() => setRenew({})}>Apply for renewal</Button>}
        </>}
      />
      {l.approval_status === 'REJECTED' && l.review_remarks && <Alert severity="error" sx={{ mb: 2 }}><b>Rejected:</b> {l.review_remarks}</Alert>}
      {(l.validity === 'EXPIRED' || l.validity === 'EXPIRING') && l.approval_status === 'APPROVED' && !l.open_renewal_id && (
        <Alert severity={l.validity === 'EXPIRED' ? 'error' : 'warning'} sx={{ mb: 2 }}>
          This licence {l.validity === 'EXPIRED' ? 'has expired' : `expires on ${fmtDate(l.expiry_date)}`}. {isContractor ? 'Apply for renewal to keep deployments compliant.' : 'No renewal application has been submitted.'}
        </Alert>
      )}
      <Grid container spacing={2.5}>
        <Grid size={{ xs: 12, lg: 8 }}>
          <Section title="Licence details">
            <DetailGrid items={[
              { label: 'Licence number', value: l.licence_number },
              { label: 'Type', value: <>{l.licence_type_label ?? l.licence_type} {l.is_mandatory_type && <Chip size="small" label="Mandatory" sx={{ ml: 0.5 }} />}</> },
              { label: 'Issuing authority', value: l.issuing_authority },
              { label: 'Issue date', value: fmtDate(l.issue_date) },
              { label: 'Expiry date', value: <>{fmtDate(l.expiry_date)} <Typography variant="caption" color="text.secondary">({daysLeftLabel(l.days_to_expiry)})</Typography></> },
              { label: 'Approved / deployed', value: `${l.approved_manpower} / ${l.deployed_count ?? 0}` },
              { label: 'Client', value: l.client_name },
              { label: 'Legal entity', value: l.legal_entity_name },
              { label: 'Unit', value: l.unit_name },
              { label: 'Work location', value: l.work_location, span: 2 },
              { label: 'Renewals', value: l.renewal_count },
              { label: 'Remarks', value: l.remarks, span: 3 },
            ]} />
          </Section>
          <Section title="Licence documents">
            <DocumentPanel entityType="LICENCE" entityId={l.id} canUpload={editable && can('document:create')} />
          </Section>
          {openRenewal && (
            <RenewalCard licence={l} renewal={openRenewal} isContractor={isContractor} can={can}
              onEdit={() => setRenew({ renewal: openRenewal })} onAct={(kind) => setAct({ kind, renewal: openRenewal })} />
          )}
        </Grid>
        <Grid size={{ xs: 12, lg: 4 }}>
          <Section title="Renewal history">
            {(history.data?.renewals ?? []).length ? (
              <Table size="small">
                <TableHead><TableRow><TableCell>Validity</TableCell><TableCell>Status</TableCell></TableRow></TableHead>
                <TableBody>
                  {history.data!.renewals.map((r) => (
                    <TableRow key={r.id}>
                      <TableCell><Typography variant="body2">{r.new_licence_number}</Typography><Typography variant="caption" color="text.secondary">{fmtDate(r.new_issue_date)} → {fmtDate(r.new_expiry_date)}</Typography></TableCell>
                      <TableCell><StatusChip status={r.status} /></TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            ) : <Typography color="text.secondary" variant="body2">No renewals yet</Typography>}
          </Section>
          <Section title="Activity">
            <HistoryTimeline items={(history.data?.events ?? []).map((e) => ({ id: e.id, when: e.created_at, title: titleCase(e.action), subtitle: e.summary, who: e.username }))} />
          </Section>
        </Grid>
      </Grid>
      <LicenceDialog open={edit} licence={l} onClose={() => setEdit(false)} onSaved={(x: Licence) => { lic.setData(x); toast.success('Licence saved'); }} />
      <RenewalDialog open={!!renew} licence={l} renewal={renew?.renewal} onClose={() => setRenew(null)} onSaved={() => { toast.success('Renewal saved as draft — upload documents and submit'); refresh(); }} />
      <ActionDialog open={!!a} title={a?.title ?? ''} confirmLabel={a?.label} confirmColor={a?.color} remarks={a?.remarks}
        onClose={() => setAct(null)} onConfirm={(r) => a?.go(r)} />
      <Dialog open={!!extraction} onClose={() => setExtraction(null)} maxWidth="sm" fullWidth>
        <DialogTitle>Extracted values</DialogTitle>
        <DialogContent>
          <Alert severity="info" sx={{ mb: 2 }}>Values were read automatically ({extraction?.provider}). Check them against the document before applying.</Alert>
          {extraction?.warnings.map((w) => <Alert key={w} severity="warning" sx={{ mb: 1 }}>{w}</Alert>)}
          <Table size="small">
            <TableHead><TableRow><TableCell>Field</TableCell><TableCell>Value</TableCell><TableCell>Confidence</TableCell></TableRow></TableHead>
            <TableBody>
              {extraction?.fields.map((f) => (
                <TableRow key={f.field}><TableCell>{titleCase(f.field)}</TableCell><TableCell>{String(f.value)}</TableCell><TableCell>{Math.round(f.confidence * 100)}%</TableCell></TableRow>
              ))}
            </TableBody>
          </Table>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setExtraction(null)} color="inherit">Discard</Button>
          <Button variant="contained" onClick={applyExtraction} disabled={!extraction?.fields.length}>Apply to licence</Button>
        </DialogActions>
      </Dialog>
    </>
  );
}

function RenewalCard({ licence, renewal: r, isContractor, can, onEdit, onAct }: {
  licence: Licence; renewal: Renewal; isContractor: boolean; can: (p: string) => boolean;
  onEdit: () => void; onAct: (k: 'submitRenewal' | 'approveRenewal' | 'rejectRenewal') => void;
}) {
  const draft = ['DRAFT', 'REJECTED'].includes(r.status);
  return (
    <Section title="Renewal application" subtitle={<>Status: <StatusChip status={r.status} /> {r.submitted_at && `· submitted ${fmtDateTime(r.submitted_at)}`}</>}
      actions={<>
        {isContractor && draft && can('licence:edit') && <Button onClick={onEdit}>Edit</Button>}
        {isContractor && draft && can('licence:submit') && <Button variant="contained" onClick={() => onAct('submitRenewal')}>Submit renewal</Button>}
        {!isContractor && r.status === 'SUBMITTED' && can('licence:approve') && <Button variant="contained" color="success" onClick={() => onAct('approveRenewal')}>Approve</Button>}
        {!isContractor && r.status === 'SUBMITTED' && can('licence:reject') && <Button variant="contained" color="error" onClick={() => onAct('rejectRenewal')}>Reject</Button>}
      </>}>
      {r.status === 'REJECTED' && r.review_remarks && <Alert severity="error" sx={{ mb: 2 }}>{r.review_remarks}</Alert>}
      <Box sx={{ overflowX: 'auto', mb: 2 }}>
        <Table size="small">
          <TableHead><TableRow><TableCell /><TableCell>Current</TableCell><TableCell>Proposed</TableCell></TableRow></TableHead>
          <TableBody>
            <TableRow><TableCell>Licence number</TableCell><TableCell>{r.previous_licence_number}</TableCell><TableCell>{r.new_licence_number}</TableCell></TableRow>
            <TableRow><TableCell>Issue date</TableCell><TableCell>{fmtDate(r.previous_issue_date)}</TableCell><TableCell>{fmtDate(r.new_issue_date)}</TableCell></TableRow>
            <TableRow><TableCell>Expiry date</TableCell><TableCell>{fmtDate(r.previous_expiry_date)}</TableCell><TableCell>{fmtDate(r.new_expiry_date)}</TableCell></TableRow>
            <TableRow><TableCell>Approved manpower</TableCell><TableCell>{r.previous_approved_manpower}</TableCell><TableCell>{r.new_approved_manpower}</TableCell></TableRow>
          </TableBody>
        </Table>
      </Box>
      <DocumentPanel entityType="LICENCE_RENEWAL" entityId={r.id} canUpload={isContractor && draft && can('document:create')} title="Renewal documents" />
      <Typography variant="caption" color="text.secondary">Licence {licence.licence_number} remains valid until the renewal is approved.</Typography>
    </Section>
  );
}
