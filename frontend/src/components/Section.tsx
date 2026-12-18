import { Box, Card, CardContent, Stack, Typography } from '@mui/material';
import type { ReactNode } from 'react';

export function Section({ title, subtitle, actions, children, noPadding }: {
  title?: ReactNode; subtitle?: ReactNode; actions?: ReactNode; children: ReactNode; noPadding?: boolean;
}) {
  return (
    <Card sx={{ mb: 2.5 }}>
      {(title || actions) && (
        <Stack direction="row" sx={{ px: 2.5, pt: 2, pb: noPadding ? 2 : 0, justifyContent: 'space-between', alignItems: 'center', gap: 1, flexWrap: 'wrap' }}>
          <Box>
            {title && <Typography variant="h6">{title}</Typography>}
            {subtitle && <Typography component="div" variant="body2" color="text.secondary">{subtitle}</Typography>}
          </Box>
          {actions && <Stack direction="row" spacing={1}>{actions}</Stack>}
        </Stack>
      )}
      {noPadding ? children : <CardContent sx={{ px: 2.5 }}>{children}</CardContent>}
    </Card>
  );
}
