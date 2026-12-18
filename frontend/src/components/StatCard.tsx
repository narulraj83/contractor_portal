import { Box, Card, CardActionArea, CardContent, Typography } from '@mui/material';
import type { ReactNode } from 'react';
import { useNavigate } from 'react-router';

export function StatCard({ label, value, icon, color = 'primary.main', to, hint }: {
  label: string; value: number | string | undefined; icon?: ReactNode; color?: string; to?: string; hint?: string;
}) {
  const navigate = useNavigate();
  const body = (
    <CardContent sx={{ display: 'flex', alignItems: 'center', gap: 2, py: 2 }}>
      {icon && (
        <Box sx={{ width: 44, height: 44, borderRadius: 2, display: 'grid', placeItems: 'center', bgcolor: color, color: '#fff', flexShrink: 0, opacity: 0.92 }}>
          {icon}
        </Box>
      )}
      <Box sx={{ minWidth: 0 }}>
        <Typography variant="h5" component="div" data-testid={`stat-${label}`}>{value ?? '—'}</Typography>
        <Typography variant="body2" color="text.secondary" noWrap title={label}>{label}</Typography>
        {hint && <Typography variant="caption" color="text.secondary">{hint}</Typography>}
      </Box>
    </CardContent>
  );
  return <Card sx={{ height: '100%' }}>{to ? <CardActionArea onClick={() => navigate(to)} sx={{ height: '100%' }}>{body}</CardActionArea> : body}</Card>;
}
