import { zodResolver } from '@hookform/resolvers/zod';
import { Alert, Button, Card, CardContent, Stack } from '@mui/material';
import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { useNavigate } from 'react-router';
import type { z } from 'zod';
import { authApi } from '../../api/services';
import { RHFText } from '../../components/FormFields';
import { PageHeader } from '../../components/PageHeader';
import { useAuth } from '../../contexts/AuthContext';
import { useToast } from '../../contexts/ToastContext';
import { applyServerErrors, changePasswordSchema } from '../../utils/validation';

type Form = z.infer<typeof changePasswordSchema>;

export default function ChangePasswordPage() {
  const toast = useToast();
  const { logout } = useAuth();
  const navigate = useNavigate();
  const [error, setError] = useState<string | null>(null);
  const { control, handleSubmit, setError: setFieldError, formState } = useForm<Form>({
    resolver: zodResolver(changePasswordSchema),
    defaultValues: { current_password: '', new_password: '', confirm: '' },
  });
  const onSubmit = async (f: Form) => {
    setError(null);
    try {
      await authApi.changePassword(f.current_password, f.new_password);
      toast.success('Password changed. Please sign in again.');
      await logout();
      navigate('/login');
    } catch (e) {
      setError(applyServerErrors(e, setFieldError));
    }
  };
  return (
    <>
      <PageHeader title="Change password" crumbs={[{ label: 'Change password' }]} />
      <Card sx={{ maxWidth: 480 }}>
        <CardContent>
          <Stack component="form" spacing={2} onSubmit={handleSubmit(onSubmit)} noValidate>
            {error && <Alert severity="error">{error}</Alert>}
            <RHFText name="current_password" control={control} label="Current password" type="password" autoComplete="current-password" />
            <RHFText name="new_password" control={control} label="New password" type="password" autoComplete="new-password" helperText="Min 10 characters with a letter and a digit" />
            <RHFText name="confirm" control={control} label="Confirm new password" type="password" autoComplete="new-password" />
            <Button type="submit" variant="contained" disabled={formState.isSubmitting}>Change password</Button>
          </Stack>
        </CardContent>
      </Card>
    </>
  );
}
