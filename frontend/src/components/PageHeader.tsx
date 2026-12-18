import { Box, Breadcrumbs, Link, Stack, Typography } from '@mui/material';
import type { ReactNode } from 'react';
import { Link as RouterLink } from 'react-router';

export interface Crumb {
  label: string;
  to?: string;
}

export function PageHeader({ title, subtitle, crumbs = [], actions }: {
  title: ReactNode;
  subtitle?: ReactNode;
  crumbs?: Crumb[];
  actions?: ReactNode;
}) {
  return (
    <Box sx={{ mb: 3 }}>
      <Breadcrumbs sx={{ mb: 0.5, fontSize: 13 }} aria-label="breadcrumb">
        <Link component={RouterLink} to="/dashboard" underline="hover" color="inherit">Home</Link>
        {crumbs.map((c) =>
          c.to ? (
            <Link key={c.label} component={RouterLink} to={c.to} underline="hover" color="inherit">{c.label}</Link>
          ) : (
            <Typography sx={{ fontSize: 13 }} key={c.label} color="text.primary">{c.label}</Typography>
          ),
        )}
      </Breadcrumbs>
      <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2} sx={{ justifyContent: 'space-between', alignItems: { sm: 'center' } }}>
        <Box>
          <Typography variant="h4" component="h1">{title}</Typography>
          {subtitle && <Typography component="div" color="text.secondary" sx={{ mt: 0.5 }}>{subtitle}</Typography>}
        </Box>
        {actions && <Stack direction="row" spacing={1} sx={{ flexWrap: 'wrap', gap: 1 }}>{actions}</Stack>}
      </Stack>
    </Box>
  );
}
