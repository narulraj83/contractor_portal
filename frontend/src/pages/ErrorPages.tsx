import { Box, Button, Typography } from '@mui/material';
import { Link } from 'react-router';

function Message({ code, title, text }: { code: string; title: string; text: string }) {
  return (
    <Box sx={{ textAlign: 'center', py: 10 }}>
      <Typography sx={{ fontWeight: 800 }} variant="h2" color="primary">{code}</Typography>
      <Typography variant="h5" sx={{ mt: 1 }}>{title}</Typography>
      <Typography color="text.secondary" sx={{ mt: 1, mb: 3 }}>{text}</Typography>
      <Button component={Link} to="/dashboard" variant="contained">Go to dashboard</Button>
    </Box>
  );
}

export const ForbiddenPage = () => (
  <Message code="403" title="Access denied" text="Your role does not have permission to view this page." />
);
export const NotFoundPage = () => (
  <Message code="404" title="Page not found" text="The page you are looking for does not exist." />
);
