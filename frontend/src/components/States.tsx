import InboxOutlinedIcon from '@mui/icons-material/InboxOutlined';
import { Alert, AlertTitle, Box, Button, CircularProgress, Typography } from '@mui/material';
import type { ReactNode } from 'react';
import type { ApiError } from '../api/client';

export function LoadingState({ label = 'Loading…', minHeight = 200 }: { label?: string; minHeight?: number }) {
  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', minHeight, gap: 1.5 }} role="status">
      <CircularProgress size={32} />
      <Typography color="text.secondary" variant="body2">{label}</Typography>
    </Box>
  );
}

export function ErrorState({ error, onRetry }: { error: ApiError | Error | null; onRetry?: () => void }) {
  if (!error) return null;
  return (
    <Alert severity="error" action={onRetry && <Button color="inherit" size="small" onClick={onRetry}>Retry</Button>} sx={{ my: 2 }}>
      <AlertTitle>Something went wrong</AlertTitle>
      {error.message}
    </Alert>
  );
}

export function EmptyState({ title = 'No records found', message, action, icon }: {
  title?: string; message?: ReactNode; action?: ReactNode; icon?: ReactNode;
}) {
  return (
    <Box sx={{ textAlign: 'center', py: 6, px: 2, color: 'text.secondary' }}>
      <Box sx={{ fontSize: 48, opacity: 0.5, mb: 1 }}>{icon ?? <InboxOutlinedIcon fontSize="inherit" />}</Box>
      <Typography variant="h6" color="text.primary">{title}</Typography>
      {message && <Typography variant="body2" sx={{ mt: 0.5 }}>{message}</Typography>}
      {action && <Box sx={{ mt: 2 }}>{action}</Box>}
    </Box>
  );
}
