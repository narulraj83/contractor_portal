import DoneAllIcon from '@mui/icons-material/DoneAll';
import { Alert, Box, Button, Chip, List, ListItemButton, ListItemText, Paper, Stack, Tab, Tabs, Typography } from '@mui/material';
import { useNavigate } from 'react-router';
import { notificationsApi } from '../../api/services';
import { PageHeader } from '../../components/PageHeader';
import { EmptyState, ErrorState, LoadingState } from '../../components/States';
import { useToast } from '../../contexts/ToastContext';
import { usePagedList } from '../../hooks/usePagedList';
import type { Notification } from '../../types';
import { fmtDateTime, fmtRelative, titleCase } from '../../utils/format';

const changed = () => window.dispatchEvent(new Event('notifications-changed'));

export default function NotificationsPage() {
  const navigate = useNavigate();
  const toast = useToast();
  const list = usePagedList(notificationsApi.list, { unread: '' }, { pageSize: 50 });
  const open = async (n: Notification) => {
    if (!n.is_read) {
      await notificationsApi.markRead(n.id).catch(() => undefined);
      changed();
    }
    if (n.link) navigate(n.link);
    else void list.reload();
  };
  return (
    <>
      <PageHeader title="Notifications" crumbs={[{ label: 'Notifications' }]}
        actions={<Button startIcon={<DoneAllIcon />} onClick={async () => { await notificationsApi.markAllRead(); changed(); toast.success('All marked as read'); void list.reload(); }}>Mark all as read</Button>} />
      <Tabs value={list.state.filters.unread ? 1 : 0} onChange={(_, v) => list.setFilter('unread', v ? 'true' : '')} sx={{ mb: 2 }}>
        <Tab label="All" /><Tab label="Unread" />
      </Tabs>
      <ErrorState error={list.error} onRetry={list.reload} />
      {list.loading && !list.rows.length ? <LoadingState /> : (
        <Paper variant="outlined">
          {list.rows.length ? (
            <List disablePadding>
              {list.rows.map((n) => (
                <ListItemButton key={n.id} onClick={() => open(n)} divider sx={{ alignItems: 'flex-start', bgcolor: n.is_read ? undefined : 'rgba(31,78,121,0.04)' }}>
                  <Box sx={{ width: 8, height: 8, borderRadius: '50%', mt: 1, mr: 1.5, flexShrink: 0, bgcolor: n.is_read ? 'transparent' : 'primary.main' }} />
                  <ListItemText
                    primary={<Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}><Typography sx={{ fontWeight: n.is_read ? 400 : 600 }}>{n.title}</Typography><Chip size="small" variant="outlined" label={titleCase(n.event)} /></Stack>}
                    secondary={<><Typography variant="body2" component="span" sx={{ display: 'block' }}>{n.message}</Typography><Typography variant="caption" title={fmtDateTime(n.created_at)}>{fmtRelative(n.created_at)}{n.email_status ? ` · email ${n.email_status.toLowerCase()}` : ''}</Typography></>}
                  />
                  <Alert severity={n.severity} icon={false} sx={{ py: 0, px: 1, ml: 1, display: { xs: 'none', sm: 'flex' } }}>{titleCase(n.severity)}</Alert>
                </ListItemButton>
              ))}
            </List>
          ) : <EmptyState title="No notifications" />}
        </Paper>
      )}
      {list.total > list.rows.length && (
        <Stack direction="row" sx={{ justifyContent: 'center', mt: 2 }} spacing={1}>
          <Button disabled={list.state.page <= 1} onClick={() => list.setPage(list.state.page - 1)}>Newer</Button>
          <Button disabled={list.state.page * list.state.pageSize >= list.total} onClick={() => list.setPage(list.state.page + 1)}>Older</Button>
        </Stack>
      )}
    </>
  );
}
