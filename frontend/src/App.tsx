import { CssBaseline, ThemeProvider } from '@mui/material';
import { RouterProvider } from 'react-router';
import { AuthProvider } from './contexts/AuthContext';
import { MastersProvider } from './contexts/MastersContext';
import { ToastProvider } from './contexts/ToastContext';
import { router } from './routes/AppRouter';
import { theme } from './theme';

export default function App() {
  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <ToastProvider>
        <AuthProvider>
          <MastersProvider>
            <RouterProvider router={router} />
          </MastersProvider>
        </AuthProvider>
      </ToastProvider>
    </ThemeProvider>
  );
}
