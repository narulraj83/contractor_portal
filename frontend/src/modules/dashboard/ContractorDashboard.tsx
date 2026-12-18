import AssignmentOutlinedIcon from '@mui/icons-material/AssignmentOutlined';
import BadgeOutlinedIcon from '@mui/icons-material/BadgeOutlined';
import BlockOutlinedIcon from '@mui/icons-material/BlockOutlined';
import EventBusyOutlinedIcon from '@mui/icons-material/EventBusyOutlined';
import HourglassEmptyOutlinedIcon from '@mui/icons-material/HourglassEmptyOutlined';
import PendingActionsOutlinedIcon from '@mui/icons-material/PendingActionsOutlined';
import PlayCircleOutlineIcon from '@mui/icons-material/PlayCircleOutlined';
import RuleOutlinedIcon from '@mui/icons-material/RuleOutlined';
import TaskAltOutlinedIcon from '@mui/icons-material/TaskAltOutlined';
import UpdateOutlinedIcon from '@mui/icons-material/UpdateOutlined';
import VerifiedOutlinedIcon from '@mui/icons-material/VerifiedOutlined';
import { Alert, Button, Grid, List, ListItemButton, ListItemText, Stack } from '@mui/material';
import { useNavigate } from 'react-router';
import { dashboardApi } from '../../api/services';
import { DistributionBars, StrengthBars } from '../../components/Charts';
import { ExpiryCalendar } from '../../components/ExpiryCalendar';
import { PageHeader } from '../../components/PageHeader';
import { Section } from '../../components/Section';
import { StatCard } from '../../components/StatCard';
import { EmptyState, ErrorState, LoadingState } from '../../components/States';
import { StatusChip } from '../../components/StatusChip';
import { useAsync } from '../../hooks/useAsync';
import { fmtRelative } from '../../utils/format';
import { ComplianceAssistant } from './ComplianceAssistant';
import { ActivityList, ExpiryList } from './widgets';

export default function ContractorDashboard() {
  const navigate = useNavigate();
  const { data, loading, error, reload } = useAsync(() => dashboardApi.contractor(), []);
  if (loading && !data) return <LoadingState label="Loading dashboard…" />;
  if (error) return <ErrorState error={error} onRetry={reload} />;
  if (!data) return null;
  const c = data.cards;
  const cards = [
    { label: 'Total work orders', value: c.total_work_orders, icon: <AssignmentOutlinedIcon />, to: '/work-orders' },
    { label: 'Active work orders', value: c.active_work_orders, icon: <PlayCircleOutlineIcon />, to: '/work-orders?status=ACTIVE', color: 'success.main' },
    { label: 'Expiring work orders', value: c.expiring_work_orders, icon: <UpdateOutlinedIcon />, to: '/work-orders?validity=EXPIRING', color: 'warning.main' },
    { label: 'Total employees', value: c.total_employees, icon: <BadgeOutlinedIcon />, to: '/employees' },
    { label: 'Active employees', value: c.active_employees, icon: <TaskAltOutlinedIcon />, to: '/employees?status=ACTIVE', color: 'success.main' },
    { label: 'Pending approvals', value: c.pending_approvals, icon: <PendingActionsOutlinedIcon />, to: '/licences?approval_status=SUBMITTED', color: 'info.main' },
    { label: 'Pending documents', value: c.pending_documents, icon: <HourglassEmptyOutlinedIcon />, to: '/documents?status=SUBMITTED', color: 'info.main' },
    { label: 'Approved documents', value: c.approved_documents, icon: <VerifiedOutlinedIcon />, to: '/documents?status=APPROVED', color: 'success.main' },
    { label: 'Rejected documents', value: c.rejected_documents, icon: <BlockOutlinedIcon />, to: '/documents?status=REJECTED', color: 'error.main' },
    { label: 'Expiring licences', value: c.expiring_licences, icon: <RuleOutlinedIcon />, to: '/licences?validity=EXPIRING', color: 'warning.main' },
    { label: 'Expired licences', value: c.expired_licences, icon: <EventBusyOutlinedIcon />, to: '/licences?validity=EXPIRED', color: 'error.main' },
  ];
  return (
    <>
      <PageHeader
        title={`Welcome, ${data.contractor.name ?? 'Contractor'}`}
        subtitle={<Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}><span>{data.contractor.reference_no}</span><StatusChip status={data.contractor.status} /></Stack>}
        actions={<Button onClick={reload}>Refresh</Button>}
      />
      {data.contractor.status && data.contractor.status !== 'ACTIVE' && (
        <Alert severity={data.contractor.status === 'REJECTED' ? 'error' : 'info'} sx={{ mb: 2 }}
          action={<Button color="inherit" onClick={() => navigate('/registration')}>Open registration</Button>}>
          Your registration is {data.contractor.status.replace('_', ' ').toLowerCase()}. Licences, work orders and employees become available once it is approved and activated.
        </Alert>
      )}
      <Grid container spacing={2} sx={{ mb: 2.5 }}>
        {cards.map((card) => (
          <Grid key={card.label} size={{ xs: 12, sm: 6, md: 4, lg: 3, xl: 2 }}><StatCard {...card} /></Grid>
        ))}
      </Grid>
      <Grid container spacing={2.5}>
        <Grid size={{ xs: 12, lg: 7 }}>
          <Section title="Pending tasks">
            {data.pending_tasks.length ? (
              <Stack spacing={1}>
                {data.pending_tasks.map((t) => (
                  <Alert key={t.title} severity={t.severity} action={<Button color="inherit" size="small" onClick={() => navigate(t.link)}>Open</Button>}>{t.title}</Alert>
                ))}
              </Stack>
            ) : <EmptyState title="You're all caught up" />}
          </Section>
          <Section title="Employee strength by work order" subtitle="Approved manpower vs currently deployed">
            <StrengthBars data={data.employee_strength} />
          </Section>
          <Grid container spacing={2.5}>
            <Grid size={{ xs: 12, md: 6 }}><Section title="Work order status"><DistributionBars data={data.work_order_status.map((s) => ({ name: s.status, count: s.count }))} label="Work orders" /></Section></Grid>
            <Grid size={{ xs: 12, md: 6 }}><Section title="Document status"><DistributionBars data={data.document_status.map((s) => ({ name: s.status, count: s.count }))} label="Documents" /></Section></Grid>
          </Grid>
          <Section title="Recent activities"><ActivityList items={data.recent_activities} /></Section>
        </Grid>
        <Grid size={{ xs: 12, lg: 5 }}>
          <ComplianceAssistant />
          <Section title="Upcoming expiries"><ExpiryList items={data.upcoming_expiries} /></Section>
          <Section title="Expiry calendar"><ExpiryCalendar items={data.expiry_calendar} /></Section>
          <Section title="Latest notifications" actions={<Button size="small" onClick={() => navigate('/notifications')}>View all</Button>}>
            {data.notifications.length ? (
              <List dense disablePadding>
                {data.notifications.map((n) => (
                  <ListItemButton key={n.id} onClick={() => n.link && navigate(n.link)} sx={{ borderRadius: 1, opacity: n.is_read ? 0.7 : 1 }}>
                    <ListItemText primary={n.title} secondary={`${n.message} · ${fmtRelative(n.created_at)}`}
                      slotProps={{ primary: { sx: { fontWeight: n.is_read ? 400 : 600 } } }} />
                  </ListItemButton>
                ))}
              </List>
            ) : <EmptyState title="No notifications" />}
          </Section>
        </Grid>
      </Grid>
    </>
  );
}
