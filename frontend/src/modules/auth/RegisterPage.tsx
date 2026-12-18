import { zodResolver } from '@hookform/resolvers/zod';
import { Alert, Box, Button, CircularProgress, Grid, Link, Typography } from '@mui/material';
import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { Link as RouterLink } from 'react-router';
import type { z } from 'zod';
import { authApi } from '../../api/services';
import { RHFText } from '../../components/FormFields';
import { useAsync } from '../../hooks/useAsync';
import { AuthLayout } from '../../layouts/AuthLayout';
import { applyServerErrors, registerSchema } from '../../utils/validation';

type Form = z.infer<typeof registerSchema>;

export default function RegisterPage() {
  const config = useAsync(() => authApi.config(), []);
  const [done, setDone] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const { control, handleSubmit, setError: setFieldError, formState } = useForm<Form>({
    resolver: zodResolver(registerSchema),
    defaultValues: { company_name: '', full_name: '', username: '', email: '', mobile: '', password: '', confirm: '' },
  });
  const onSubmit = async ({ confirm: _c, ...body }: Form) => {
    setError(null);
    try {
      const res = await authApi.register(body);
      setDone(res.message);
    } catch (e) {
      setError(applyServerErrors(e, setFieldError));
    }
  };
  if (config.data && !config.data.self_registration) {
    return (
      <AuthLayout title="Registration closed">
        <Alert severity="info">Self-registration is disabled. Please contact the CLMS administrator for an account.</Alert>
        <Button component={RouterLink} to="/login" sx={{ mt: 2 }}>Back to sign in</Button>
      </AuthLayout>
    );
  }
  if (done) {
    return (
      <AuthLayout title="Account created">
        <Alert severity="success" sx={{ mb: 2 }}>{done}</Alert>
        <Typography color="text.secondary" sx={{ mb: 2 }}>
          Sign in to complete your company registration, upload the mandatory documents and submit it for approval.
        </Typography>
        <Button component={RouterLink} to="/login" variant="contained">Sign in</Button>
      </AuthLayout>
    );
  }
  return (
    <AuthLayout title="Contractor registration" subtitle="Create the administrator account for your company" wide>
      <Box component="form" onSubmit={handleSubmit(onSubmit)} noValidate>
        {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
        <Grid container spacing={2}>
          <Grid size={12}><RHFText name="company_name" control={control} label="Company / firm name" required /></Grid>
          <Grid size={{ xs: 12, sm: 6 }}><RHFText name="full_name" control={control} label="Your full name" required /></Grid>
          <Grid size={{ xs: 12, sm: 6 }}><RHFText name="username" control={control} label="Username" required autoComplete="username" /></Grid>
          <Grid size={{ xs: 12, sm: 6 }}><RHFText name="email" control={control} label="Email" required type="email" /></Grid>
          <Grid size={{ xs: 12, sm: 6 }}><RHFText name="mobile" control={control} label="Mobile" required /></Grid>
          <Grid size={{ xs: 12, sm: 6 }}><RHFText name="password" control={control} label="Password" required type="password" autoComplete="new-password" helperText="Min 10 characters with a letter and a digit" /></Grid>
          <Grid size={{ xs: 12, sm: 6 }}><RHFText name="confirm" control={control} label="Confirm password" required type="password" autoComplete="new-password" /></Grid>
        </Grid>
        <Button type="submit" variant="contained" size="large" fullWidth sx={{ mt: 3 }} disabled={formState.isSubmitting}
          startIcon={formState.isSubmitting ? <CircularProgress size={16} color="inherit" /> : undefined}>
          Create account
        </Button>
        <Box sx={{ textAlign: 'center', mt: 2 }}>Already registered? <Link component={RouterLink} to="/login">Sign in</Link></Box>
      </Box>
    </AuthLayout>
  );
}
