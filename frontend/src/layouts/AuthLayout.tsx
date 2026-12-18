import { Box, Paper, Typography } from '@mui/material';
import type { ReactNode } from 'react';

export function AuthLayout({ children, title, subtitle, wide }: { children: ReactNode; title: string; subtitle?: string; wide?: boolean }) {
  return (
    <Box sx={{ minHeight: '100vh', display: 'grid', gridTemplateColumns: { md: '1fr 1fr' }, bgcolor: 'background.default' }}>
      <Box sx={{ display: { xs: 'none', md: 'flex' }, flexDirection: 'column', justifyContent: 'center', p: 8, color: '#fff',
        background: 'linear-gradient(135deg, #153657 0%, #1F4E79 55%, #2F6DA8 100%)' }}>
        <Typography variant="overline" sx={{ opacity: 0.8, letterSpacing: 2 }}>CLMS</Typography>
        <Typography variant="h3" sx={{ fontWeight: 800, mb: 2 }}>Contractor Self-Service Portal</Typography>
        <Typography sx={{ opacity: 0.85, maxWidth: 460 }}>
          Register your company, maintain licences, acknowledge work orders, manage employees and documents,
          and stay ahead of compliance deadlines — in one place.
        </Typography>
      </Box>
      <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'center', p: { xs: 2, sm: 4 } }}>
        <Paper variant="outlined" sx={{ p: { xs: 3, sm: 5 }, width: '100%', maxWidth: wide ? 720 : 440 }}>
          <Typography variant="h5" component="h1">{title}</Typography>
          {subtitle && <Typography color="text.secondary" sx={{ mt: 0.5, mb: 3 }}>{subtitle}</Typography>}
          {children}
        </Paper>
      </Box>
    </Box>
  );
}
