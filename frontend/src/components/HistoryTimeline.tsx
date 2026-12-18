import { Box, Stack, Typography } from '@mui/material';
import type { ReactNode } from 'react';
import { fmtDateTime } from '../utils/format';
import { EmptyState } from './States';

export interface TimelineItem {
  id: string | number;
  when: string;
  title: ReactNode;
  subtitle?: ReactNode;
  who?: string | null;
  color?: string;
}

export function HistoryTimeline({ items, emptyText = 'No history yet' }: { items: TimelineItem[]; emptyText?: string }) {
  if (!items.length) return <EmptyState title={emptyText} />;
  return (
    <Stack spacing={0}>
      {items.map((it, i) => (
        <Box key={it.id} sx={{ display: 'flex', gap: 2 }}>
          <Box sx={{ display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
            <Box sx={{ width: 12, height: 12, borderRadius: '50%', bgcolor: it.color ?? 'primary.main', mt: 0.75 }} />
            {i < items.length - 1 && <Box sx={{ flex: 1, width: 2, bgcolor: 'divider', my: 0.5 }} />}
          </Box>
          <Box sx={{ pb: 2.5, minWidth: 0 }}>
            <Typography sx={{ fontWeight: 600 }}>{it.title}</Typography>
            {it.subtitle && <Typography variant="body2" color="text.secondary" sx={{ whiteSpace: 'pre-wrap' }}>{it.subtitle}</Typography>}
            <Typography variant="caption" color="text.secondary">{fmtDateTime(it.when)}{it.who ? ` · ${it.who}` : ''}</Typography>
          </Box>
        </Box>
      ))}
    </Stack>
  );
}
