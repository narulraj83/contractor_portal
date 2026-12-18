import {
  Alert, Button, CircularProgress, Dialog, DialogActions, DialogContent, DialogContentText, DialogTitle, TextField,
} from '@mui/material';
import { type ReactNode, useEffect, useState } from 'react';
import { toApiError } from '../api/client';

export interface ActionDialogProps {
  open: boolean;
  title: string;
  message?: ReactNode;
  confirmLabel?: string;
  confirmColor?: 'primary' | 'error' | 'success' | 'warning';
  remarks?: 'none' | 'optional' | 'required';
  remarksLabel?: string;
  children?: ReactNode;
  onClose: () => void;
  onConfirm: (remarks: string) => Promise<unknown> | void;
}

/** Confirmation for critical actions, with optional / mandatory remarks and inline error. */
export function ActionDialog({
  open, title, message, confirmLabel = 'Confirm', confirmColor = 'primary', remarks = 'none',
  remarksLabel = 'Remarks', children, onClose, onConfirm,
}: ActionDialogProps) {
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    if (open) {
      setText('');
      setError(null);
    }
  }, [open]);
  const invalid = remarks === 'required' && text.trim().length < 3;
  const submit = async () => {
    setBusy(true);
    setError(null);
    try {
      await onConfirm(text.trim());
      onClose();
    } catch (e) {
      setError(toApiError(e).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <Dialog open={open} onClose={busy ? undefined : onClose} maxWidth="sm" fullWidth>
      <DialogTitle>{title}</DialogTitle>
      <DialogContent>
        {message && <DialogContentText sx={{ mb: 2 }}>{message}</DialogContentText>}
        {children}
        {remarks !== 'none' && (
          <TextField
            autoFocus
            multiline
            minRows={3}
            label={`${remarksLabel}${remarks === 'required' ? ' *' : ''}`}
            value={text}
            onChange={(e) => setText(e.target.value)}
            error={remarks === 'required' && text.length > 0 && invalid}
            helperText={remarks === 'required' ? 'Required (at least 3 characters)' : 'Optional'}
            sx={{ mt: 1 }}
          />
        )}
        {error && <Alert severity="error" sx={{ mt: 2 }}>{error}</Alert>}
      </DialogContent>
      <DialogActions sx={{ px: 3, pb: 2 }}>
        <Button onClick={onClose} disabled={busy} color="inherit">Cancel</Button>
        <Button variant="contained" color={confirmColor} onClick={submit} disabled={busy || invalid}
          startIcon={busy ? <CircularProgress size={16} color="inherit" /> : undefined}>
          {confirmLabel}
        </Button>
      </DialogActions>
    </Dialog>
  );
}
