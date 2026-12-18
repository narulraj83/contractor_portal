import CheckIcon from '@mui/icons-material/Check';
import CloseIcon from '@mui/icons-material/Close';
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutlined';
import DownloadIcon from '@mui/icons-material/Download';
import HistoryIcon from '@mui/icons-material/History';
import UploadIcon from '@mui/icons-material/Upload';
import VisibilityIcon from '@mui/icons-material/Visibility';
import {
  Alert, Box, Button, Chip, Dialog, DialogContent, DialogTitle, IconButton, Stack, Table, TableBody, TableCell,
  TableHead, TableRow, Tooltip, Typography,
} from '@mui/material';
import { useState } from 'react';
import { downloadFile } from '../api/client';
import { documentsApi } from '../api/services';
import { useAuth } from '../contexts/AuthContext';
import { useToast } from '../contexts/ToastContext';
import { useAsync } from '../hooks/useAsync';
import type { DocumentRecord, Requirement } from '../types';
import { daysLeftLabel, fmtDate, fmtDateTime } from '../utils/format';
import { ActionDialog } from './ActionDialog';
import { PreviewDialog, type UploadTarget, UploadDialog } from './DocumentDialogs';
import { HistoryTimeline } from './HistoryTimeline';
import { ErrorState, LoadingState } from './States';
import { StatusChip } from './StatusChip';

/** Hook bundling per-document actions shared by the panel and the documents page. */
export function useDocumentActions(onChange: () => void) {
  const { can, isContractor } = useAuth();
  const toast = useToast();
  const [preview, setPreview] = useState<DocumentRecord | null>(null);
  const [review, setReview] = useState<{ doc: DocumentRecord; approve: boolean } | null>(null);
  const [remove, setRemove] = useState<DocumentRecord | null>(null);
  const [versionsOf, setVersionsOf] = useState<DocumentRecord | null>(null);
  const canReview = !isContractor && can('document:approve');
  const dialogs = (
    <>
      <PreviewDialog doc={preview} onClose={() => setPreview(null)} />
      <ActionDialog
        open={!!review}
        title={review?.approve ? 'Approve document' : 'Reject document'}
        message={review && `${review.doc.category_name} — ${review.doc.original_filename} (v${review.doc.version})`}
        confirmLabel={review?.approve ? 'Approve' : 'Reject'}
        confirmColor={review?.approve ? 'success' : 'error'}
        remarks={review?.approve ? 'optional' : 'required'}
        onClose={() => setReview(null)}
        onConfirm={async (remarks) => {
          if (!review) return;
          if (review.approve) await documentsApi.approve(review.doc.id, remarks || null);
          else await documentsApi.reject(review.doc.id, remarks);
          toast.success(review.approve ? 'Document approved' : 'Document rejected');
          onChange();
        }}
      />
      <ActionDialog
        open={!!remove}
        title="Delete document"
        message={`Delete ${remove?.original_filename}? This can only be done before review.`}
        confirmLabel="Delete"
        confirmColor="error"
        onClose={() => setRemove(null)}
        onConfirm={async () => {
          if (!remove) return;
          await documentsApi.remove(remove.id);
          toast.success('Document deleted');
          onChange();
        }}
      />
      <VersionsDialog doc={versionsOf} onClose={() => setVersionsOf(null)} onPreview={setPreview} />
    </>
  );
  const actions = (d: DocumentRecord, opts: { review?: boolean } = {}) => (
    <Stack direction="row" spacing={0.25} sx={{ justifyContent: 'flex-end' }}>
      <Tooltip title="Preview"><IconButton size="small" onClick={() => setPreview(d)} aria-label="Preview"><VisibilityIcon fontSize="small" /></IconButton></Tooltip>
      <Tooltip title="Download"><IconButton size="small" onClick={() => downloadFile(`/documents/${d.id}/download`, d.original_filename)} aria-label="Download"><DownloadIcon fontSize="small" /></IconButton></Tooltip>
      {d.version > 1 && <Tooltip title="Versions & history"><IconButton size="small" onClick={() => setVersionsOf(d)} aria-label="Versions"><HistoryIcon fontSize="small" /></IconButton></Tooltip>}
      {opts.review !== false && canReview && d.status === 'SUBMITTED' && (
        <>
          <Tooltip title="Approve"><IconButton size="small" color="success" onClick={() => setReview({ doc: d, approve: true })} aria-label="Approve"><CheckIcon fontSize="small" /></IconButton></Tooltip>
          <Tooltip title="Reject"><IconButton size="small" color="error" onClick={() => setReview({ doc: d, approve: false })} aria-label="Reject"><CloseIcon fontSize="small" /></IconButton></Tooltip>
        </>
      )}
      {/* the API also checks the document was uploaded by the user's own contractor */}
      {isContractor && can('document:delete') && d.status === 'SUBMITTED' && d.entity_type !== 'WORK_ORDER' && (
        <Tooltip title="Delete"><IconButton size="small" onClick={() => setRemove(d)} aria-label="Delete"><DeleteOutlineIcon fontSize="small" /></IconButton></Tooltip>
      )}
    </Stack>
  );
  return { dialogs, actions, setPreview };
}

function VersionsDialog({ doc, onClose, onPreview }: { doc: DocumentRecord | null; onClose: () => void; onPreview: (d: DocumentRecord) => void }) {
  const versions = useAsync(() => (doc ? documentsApi.versions(doc.id) : Promise.resolve([])), [doc?.id], !!doc);
  const history = useAsync(() => (doc ? documentsApi.history(doc.id) : Promise.resolve([])), [doc?.id], !!doc);
  if (!doc) return null;
  return (
    <Dialog open onClose={onClose} maxWidth="md" fullWidth>
      <DialogTitle>{doc.category_name} — version history</DialogTitle>
      <DialogContent>
        {versions.loading ? <LoadingState /> : (
          <Table size="small" sx={{ mb: 3 }}>
            <TableHead><TableRow><TableCell>Version</TableCell><TableCell>File</TableCell><TableCell>Uploaded</TableCell><TableCell>Status</TableCell><TableCell /></TableRow></TableHead>
            <TableBody>
              {(versions.data ?? []).map((v) => (
                <TableRow key={v.id}>
                  <TableCell>v{v.version}{v.is_current && <Chip size="small" label="Current" sx={{ ml: 1 }} />}</TableCell>
                  <TableCell>{v.original_filename}</TableCell>
                  <TableCell>{fmtDateTime(v.created_at)}</TableCell>
                  <TableCell><StatusChip status={v.status} /></TableCell>
                  <TableCell align="right"><IconButton size="small" onClick={() => onPreview(v)} aria-label="Preview version"><VisibilityIcon fontSize="small" /></IconButton></TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
        <Typography variant="subtitle2" sx={{ mb: 1 }}>Review history</Typography>
        <HistoryTimeline items={(history.data ?? []).map((h) => ({ id: h.id, when: h.acted_at, title: `${h.action} (v${h.version ?? ''})`, subtitle: h.remarks, who: h.acted_by_name }))} />
      </DialogContent>
    </Dialog>
  );
}

/**
 * Requirement checklist for one entity (contractor registration, licence, work order, employee…):
 * shows mandatory/optional categories, current document, status, and upload / resubmit / review actions.
 */
export function DocumentPanel({ entityType, entityId, canUpload, onChange, title }: {
  entityType: string;
  entityId?: number | null;
  canUpload: boolean;
  onChange?: () => void;
  title?: string;
}) {
  const reqs = useAsync(() => documentsApi.requirements(entityType, entityId), [entityType, entityId]);
  const [target, setTarget] = useState<UploadTarget | null>(null);
  const refresh = () => {
    void reqs.reload();
    onChange?.();
  };
  const { dialogs, actions } = useDocumentActions(refresh);
  if (reqs.loading && !reqs.data) return <LoadingState />;
  if (reqs.error) return <ErrorState error={reqs.error} onRetry={reqs.reload} />;
  const rows = reqs.data ?? [];
  const missing = rows.filter((r) => r.is_mandatory && (!r.document || r.document.status === 'REJECTED'));
  const uploadFor = (r: Requirement) =>
    setTarget({
      entity_type: entityType,
      entity_id: entityId,
      resubmitOf: r.document ?? undefined,
      category: { id: r.category_id, name: r.name, requires_expiry: r.requires_expiry, requires_number: r.requires_number, allowed_extensions: r.allowed_extensions },
    });
  return (
    <Box>
      {title && <Typography variant="subtitle1" sx={{ fontWeight: 600, mb: 1 }}>{title}</Typography>}
      {missing.length > 0 && (
        <Alert severity="warning" sx={{ mb: 2 }}>
          Mandatory documents pending: {missing.map((m) => m.name).join(', ')}
        </Alert>
      )}
      <Box sx={{ overflowX: 'auto' }}>
        <Table size="small">
          <TableHead>
            <TableRow>
              <TableCell>Document</TableCell>
              <TableCell>File</TableCell>
              <TableCell>Number / Expiry</TableCell>
              <TableCell>Status</TableCell>
              <TableCell align="right">Actions</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {rows.map((r) => {
              const d = r.document;
              return (
                <TableRow key={r.category_id}>
                  <TableCell>
                    <Typography sx={{ fontWeight: 500 }}>{r.name}</Typography>
                    {r.is_mandatory ? <Chip size="small" label="Mandatory" color="warning" variant="outlined" /> : <Typography variant="caption" color="text.secondary">Optional</Typography>}
                  </TableCell>
                  <TableCell>
                    {d ? (
                      <>
                        <Typography variant="body2">{d.original_filename}</Typography>
                        <Typography variant="caption" color="text.secondary">v{d.version} · {fmtDateTime(d.created_at)}</Typography>
                      </>
                    ) : <Typography color="text.secondary" variant="body2">Not uploaded</Typography>}
                  </TableCell>
                  <TableCell>
                    {d?.document_number && <Typography variant="body2">{d.document_number}</Typography>}
                    {d?.expiry_date && (
                      <Typography variant="caption" color={d.expiry_status === 'EXPIRED' ? 'error' : d.expiry_status === 'EXPIRING' ? 'warning.main' : 'text.secondary'}>
                        {fmtDate(d.expiry_date)} · {daysLeftLabel(d.days_to_expiry)}
                      </Typography>
                    )}
                  </TableCell>
                  <TableCell>
                    {d ? <StatusChip status={d.status} /> : <StatusChip status="PENDING" label="Pending" />}
                    {d?.status === 'REJECTED' && d.review_remarks && <Typography sx={{ display: 'block' }} variant="caption" color="error">{d.review_remarks}</Typography>}
                  </TableCell>
                  <TableCell align="right">
                    <Stack direction="row" spacing={0.5} sx={{ justifyContent: 'flex-end', alignItems: 'center' }}>
                      {d && actions(d)}
                      {canUpload && (
                        <Button size="small" startIcon={<UploadIcon />} onClick={() => uploadFor(r)} sx={{ whiteSpace: 'nowrap', flexShrink: 0 }}>
                          {d ? 'New version' : 'Upload'}
                        </Button>
                      )}
                    </Stack>
                  </TableCell>
                </TableRow>
              );
            })}
          </TableBody>
        </Table>
      </Box>
      <UploadDialog open={!!target} target={target} onClose={() => setTarget(null)} onUploaded={() => {
        refresh();
      }} />
      {dialogs}
    </Box>
  );
}
