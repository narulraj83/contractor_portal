import { Box, Grid, Typography } from '@mui/material';
import type { ReactNode } from 'react';

export interface DetailItem {
  label: string;
  value: ReactNode;
  span?: number;
}

export function DetailGrid({ items, columns = 3 }: { items: DetailItem[]; columns?: number }) {
  return (
    <Grid container spacing={2}>
      {items.map((it) => (
        <Grid key={it.label} size={{ xs: 12, sm: 6, md: (it.span ?? 1) * (12 / columns) }}>
          <Box>
            <Typography variant="caption" color="text.secondary" sx={{ textTransform: 'uppercase', letterSpacing: 0.4 }}>{it.label}</Typography>
            <Typography component="div" sx={{ wordBreak: 'break-word' }}>{it.value === null || it.value === undefined || it.value === '' ? '—' : it.value}</Typography>
          </Box>
        </Grid>
      ))}
    </Grid>
  );
}
