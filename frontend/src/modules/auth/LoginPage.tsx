import { zodResolver } from '@hookform/resolvers/zod';
import { Alert, Box, Button, CircularProgress, Link, Stack } from '@mui/material';
import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { Link as RouterLink, Navigate, useLocation, useNavigate } from 'react-router';
import type { z } from 'zod';
import { toApiError } from '../../api/client';
import { RHFText } from '../../components/FormFields';
import { useAuth } from '../../contexts/AuthContext';
import { AuthLayout } from '../../layouts/AuthLayout';
import { loginSchema } from '../../utils/validation';

type Form = z.infer<typeof loginSchema>;

export default function LoginPage() {
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [error, setError] = useState<string | null>(null);
  const { control, handleSubmit, formState } = useForm<Form>({ resolver: zodResolver(loginSchema), defaultValues: { username: '', password: '' } });
  const from = (location.state as { from?: string } | null)?.from ?? '/dashboard';
  if (user) return <Navigate to={from} replace />;

  const onSubmit = async (f: Form) => {
    setError(null);
    try {
      await login(f.username, f.password);
      navigate(from, { replace: true });
    } catch (e) {
      setError(toApiError(e).message);
    }
  };

  return (
    <AuthLayout title="Sign in" subtitle="Use your portal credentials">
      <Box component="form" onSubmit={handleSubmit(onSubmit)} noValidate>
        <Stack spacing={2}>
          {error && <Alert severity="error">{error}</Alert>}
          <RHFText name="username" control={control} label="Username" autoComplete="username" autoFocus />
          <RHFText name="password" control={control} label="Password" type="password" autoComplete="current-password" />
          <Button type="submit" variant="contained" size="large" disabled={formState.isSubmitting}
            startIcon={formState.isSubmitting ? <CircularProgress size={16} color="inherit" /> : undefined}>
            Sign in
          </Button>
          <Box sx={{ textAlign: 'center' }}>
            New contractor? <Link component={RouterLink} to="/register">Register your company</Link>
          </Box>
        </Stack>
      </Box>
    </AuthLayout>
  );
}
