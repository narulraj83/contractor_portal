import CloudUploadOutlinedIcon from '@mui/icons-material/CloudUploadOutlined';
import {
  Alert, Box, Button, CircularProgress, Dialog, DialogActions, DialogContent, DialogTitle, Grid, MenuItem, Stack,
  TextField, Typography,
} from '@mui/material';
import { useEffect, useRef, useState } from 'react';
import { downloadFile, fetchObjectUrl, toApiError } from '../api/client';
import { documentsApi } from '../api/services';
import type { DocumentCategory, DocumentRecord } from '../types';
import { fmtBytes } from '../utils/format';

const MAX_MB = 10;
const DEFAULT_EXT = ['pdf', 'jpg', 'jpeg', 'png', 'xls', 'xlsx'];

export interface UploadTarget {
  entity_type: string;
  entity_id?: number | null;
  /** Fixed category (from a requirement row); otherwise the user picks one. */
  category?: Pick<DocumentCategory, 'id' | 'name' | 'requires_expiry' | 'requires_number' | 'allowed_extensions'>;
  categories?: DocumentCategory[];
  /** When set, uploads a new version of this document. */
  resubmitOf?: DocumentRecord;
}

/** Client-side validation (the server re-validates type by magic bytes, size and category rules). */
export function checkFile(file: File, allowed: string[] | null | undefined, maxMb = MAX_MB): string | null {
  const ext = file.name.split('.').pop()?.toLowerCase() ?? '';
  const list = allowed?.length ? allowed : DEFAULT_EXT;
  if (!list.includes(ext)) return `File type .${ext || '?'} is not allowed. Allowed: ${list.join(', ')}`;
  if (file.size === 0) return 'The file is empty';
  if (file.size > maxMb * 1024 * 1024) return `File is larger than ${maxMb} MB`;
  return null;
}

export function UploadDialog({ open, target, onClose, onUploaded }: {
  open: boolean;
  target: UploadTarget | null;
  onClose: () => void;
  onUploaded: (doc: DocumentRecord) => void;
}) {
  const [file, setFile] = useState<File | null>(null);
  const [categoryId, setCategoryId] = useState<number | ''>('');
  const [meta, setMeta] = useState({ title: '', document_number: '', issue_date: '', expiry_date: '' });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (open) {
      setFile(null);
      setError(null);
      const prev = target?.resubmitOf;
      setCategoryId(target?.category?.id ?? prev?.category_id ?? '');
      setMeta({
        title: prev?.title ?? '', document_number: prev?.document_number ?? '',
        issue_date: prev?.issue_date ?? '', expiry_date: prev?.expiry_date ?? '',
      });
    }
  }, [open, target]);

  const category = target?.category ?? target?.categories?.find((c) => c.id === categoryId);
  const pick = (f: File | undefined) => {
    if (!f) return;
    const problem = checkFile(f, category?.allowed_extensions);
    setError(problem);
    setFile(problem ? null : f);
  };
  const missingExpiry = !!category?.requires_expiry && !meta.expiry_date;
  const missingNumber = !!category?.requires_number && !meta.document_number;

  const submit = async () => {
    if (!file || !target) return;
    setBusy(true);
    setError(null);
    try {
      const doc = target.resubmitOf
        ? await documentsApi.resubmit(target.resubmitOf.id, file, meta)
        : await documentsApi.upload(file, { entity_type: target.entity_type, entity_id: target.entity_id, category_id: Number(categoryId), ...meta });
      onUploaded(doc);
      onClose();
    } catch (e) {
      setError(toApiError(e).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Dialog open={open} onClose={busy ? undefined : onClose} maxWidth="sm" fullWidth>
      <DialogTitle>{target?.resubmitOf ? `Upload new version — ${target.resubmitOf.category_name}` : 'Upload document'}</DialogTitle>
      <DialogContent>
        <Stack spacing={2} sx={{ mt: 1 }}>
          {!target?.category && !target?.resubmitOf && (
            <TextField select label="Document category *" value={categoryId} onChange={(e) => setCategoryId(Number(e.target.value))}>
              {(target?.categories ?? []).map((c) => <MenuItem key={c.id} value={c.id}>{c.name}</MenuItem>)}
            </TextField>
          )}
          {(target?.category || target?.resubmitOf) && (
            <Typography color="text.secondary">Category: <b>{target.category?.name ?? target.resubmitOf?.category_name}</b></Typography>
          )}
          <Box
            onClick={() => inputRef.current?.click()}
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              pick(e.dataTransfer.files[0]);
            }}
            sx={{ border: '2px dashed', borderColor: file ? 'success.main' : 'divider', borderRadius: 2, p: 3, textAlign: 'center', cursor: 'pointer', bgcolor: 'background.default' }}
          >
            <CloudUploadOutlinedIcon color={file ? 'success' : 'action'} sx={{ fontSize: 40 }} />
            <Typography>{file ? `${file.name} (${fmtBytes(file.size)})` : 'Click or drop a file here'}</Typography>
            <Typography variant="caption" color="text.secondary">
              {(category?.allowed_extensions?.length ? category.allowed_extensions : DEFAULT_EXT).join(', ').toUpperCase()} · max {MAX_MB} MB
            </Typography>
            <input ref={inputRef} type="file" hidden data-testid="file-input" onChange={(e) => pick(e.target.files?.[0])} />
          </Box>
          <Grid container spacing={2}>
            <Grid size={{ xs: 12, sm: 6 }}>
              <TextField label={`Document number${category?.requires_number ? ' *' : ''}`} value={meta.document_number}
                onChange={(e) => setMeta({ ...meta, document_number: e.target.value })} />
            </Grid>
            <Grid size={{ xs: 12, sm: 6 }}>
              <TextField label="Title / description" value={meta.title} onChange={(e) => setMeta({ ...meta, title: e.target.value })} />
            </Grid>
            <Grid size={{ xs: 12, sm: 6 }}>
              <TextField type="date" label="Issue date" value={meta.issue_date} slotProps={{ inputLabel: { shrink: true } }}
                onChange={(e) => setMeta({ ...meta, issue_date: e.target.value })} />
            </Grid>
            <Grid size={{ xs: 12, sm: 6 }}>
              <TextField type="date" label={`Expiry date${category?.requires_expiry ? ' *' : ''}`} value={meta.expiry_date}
                slotProps={{ inputLabel: { shrink: true } }} onChange={(e) => setMeta({ ...meta, expiry_date: e.target.value })} />
            </Grid>
          </Grid>
          {error && <Alert severity="error">{error}</Alert>}
        </Stack>
      </DialogContent>
      <DialogActions sx={{ px: 3, pb: 2 }}>
        <Button onClick={onClose} disabled={busy} color="inherit">Cancel</Button>
        <Button variant="contained" onClick={submit}
          disabled={busy || !file || !categoryId || missingExpiry || missingNumber}
          startIcon={busy ? <CircularProgress size={16} color="inherit" /> : <CloudUploadOutlinedIcon />}>
          Upload
        </Button>
      </DialogActions>
    </Dialog>
  );
}

const PREVIEWABLE = ['application/pdf', 'image/png', 'image/jpeg'];

/** Inline preview through an authenticated blob URL (files are never publicly served). */
export function PreviewDialog({ doc, onClose }: { doc: DocumentRecord | null; onClose: () => void }) {
  const [url, setUrl] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    let current: string | null = null;
    setUrl(null);
    setError(null);
    if (doc && PREVIEWABLE.includes(doc.content_type)) {
      fetchObjectUrl(`/documents/${doc.id}/download`, { inline: true })
        .then((u) => {
          current = u;
          setUrl(u);
        })
        .catch((e) => setError(toApiError(e).message));
    }
    return () => {
      if (current) URL.revokeObjectURL(current);
    };
  }, [doc]);
  if (!doc) return null;
  const canPreview = PREVIEWABLE.includes(doc.content_type);
  return (
    <Dialog open onClose={onClose} maxWidth="lg" fullWidth>
      <DialogTitle>{doc.category_name} — v{doc.version} · {doc.original_filename}</DialogTitle>
      <DialogContent sx={{ minHeight: 400 }}>
        {error && <Alert severity="error">{error}</Alert>}
        {!canPreview && <Alert severity="info">Preview is not available for this file type. Use Download.</Alert>}
        {canPreview && !url && !error && <Box sx={{ display: 'grid', placeItems: 'center', height: 400 }}><CircularProgress /></Box>}
        {url && doc.content_type === 'application/pdf' && <iframe title="Document preview" src={url} style={{ width: '100%', height: '70vh', border: 0 }} />}
        {url && doc.content_type.startsWith('image/') && <Box component="img" src={url} alt={doc.original_filename} sx={{ maxWidth: '100%', display: 'block', mx: 'auto' }} />}
      </DialogContent>
      <DialogActions>
        <Button onClick={() => downloadFile(`/documents/${doc.id}/download`, doc.original_filename)}>Download</Button>
        <Button onClick={onClose} variant="contained">Close</Button>
      </DialogActions>
    </Dialog>
  );
}
