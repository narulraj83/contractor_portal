import AssignmentOutlinedIcon from '@mui/icons-material/AssignmentOutlined';
import AutorenewOutlinedIcon from '@mui/icons-material/AutorenewOutlined';
import BadgeOutlinedIcon from '@mui/icons-material/BadgeOutlined';
import BusinessOutlinedIcon from '@mui/icons-material/BusinessOutlined';
import EventBusyOutlinedIcon from '@mui/icons-material/EventBusyOutlined';
import HowToRegOutlinedIcon from '@mui/icons-material/HowToRegOutlined';
import PendingActionsOutlinedIcon from '@mui/icons-material/PendingActionsOutlined';
import PlayCircleOutlineIcon from '@mui/icons-material/PlayCircleOutlined';
import RuleOutlinedIcon from '@mui/icons-material/RuleOutlined';
import StorefrontOutlinedIcon from '@mui/icons-material/StorefrontOutlined';
import TopicOutlinedIcon from '@mui/icons-material/TopicOutlined';
import UpdateOutlinedIcon from '@mui/icons-material/UpdateOutlined';
import { Button, Chip, Grid, List, ListItemButton, ListItemText } from '@mui/material';
import { useState } from 'react';
import { useNavigate } from 'react-router';
import { dashboardApi } from '../../api/services';
import { DistributionBars, TrendLine } from '../../components/Charts';
import { DateFilter, FilterBar, SelectFilter } from '../../components/FilterBar';
import { OrgSelect, type OrgValue } from '../../components/OrgSelect';
import { PageHeader } from '../../components/PageHeader';
import { Section } from '../../components/Section';
import { StatCard } from '../../components/StatCard';
import { EmptyState, ErrorState, LoadingState } from '../../components/States';
import { useAsync } from '../../hooks/useAsync';
import { useContractorOptions } from '../../hooks/useContractorOptions';
import { fmtDateTime, titleCase } from '../../utils/format';
import { ActivityList, ExpiryList } from './widgets';

const EMPTY_ORG: OrgValue = { client_id: null, legal_entity_id: null, unit_id: null };

export default function AdminDashboard() {
  const navigate = useNavigate();
  const [org, setOrg] = useState<OrgValue>(EMPTY_ORG);
  const [contractorId, setContractorId] = useState('');
  const [range, setRange] = useState({ date_from: '', date_to: '' });
  const contractors = useContractorOptions();
  const params = { ...org, contractor_id: contractorId || undefined, ...range };
  const { data, loading, error, reload } = useAsync(() => dashboardApi.admin(params), [JSON.stringify(params)]);
  const c = data?.cards ?? {};
  const cards = [
    { label: 'Total contractors', value: c.total_contractors, icon: <BusinessOutlinedIcon />, to: '/admin/contractors' },
    { label: 'Active contractors', value: c.active_contractors, icon: <HowToRegOutlinedIcon />, to: '/admin/contractors?status=ACTIVE', color: 'success.main' },
    { label: 'Pending registrations', value: c.pending_registrations, icon: <StorefrontOutlinedIcon />, to: '/admin/contractors?status=SUBMITTED', color: 'info.main' },
    { label: 'Pending licences', value: c.pending_licences, icon: <PendingActionsOutlinedIcon />, to: '/licences?approval_status=SUBMITTED', color: 'info.main' },
    { label: 'Pending renewals', value: c.pending_renewals, icon: <AutorenewOutlinedIcon />, to: '/licences?tab=renewals', color: 'info.main' },
    { label: 'Pending documents', value: c.pending_documents, icon: <TopicOutlinedIcon />, to: '/documents?status=SUBMITTED', color: 'info.main' },
    { label: 'Total work orders', value: c.total_work_orders, icon: <AssignmentOutlinedIcon />, to: '/work-orders' },
    { label: 'Active work orders', value: c.active_work_orders, icon: <PlayCircleOutlineIcon />, to: '/work-orders?status=ACTIVE', color: 'success.main' },
    { label: 'Expiring work orders', value: c.expiring_work_orders, icon: <UpdateOutlinedIcon />, to: '/work-orders?validity=EXPIRING', color: 'warning.main' },
    { label: 'Active employees', value: c.active_employees, icon: <BadgeOutlinedIcon />, to: '/employees?status=ACTIVE', color: 'success.main' },
    { label: 'Expiring licences', value: c.expiring_licences, icon: <RuleOutlinedIcon />, to: '/licences?validity=EXPIRING', color: 'warning.main' },
    { label: 'Expired licences', value: c.expired_licences, icon: <EventBusyOutlinedIcon />, to: '/licences?validity=EXPIRED', color: 'error.main' },
  ];
  return (
    <>
      <PageHeader title="CLMS Dashboard" subtitle="Contractor compliance across your units" actions={<Button onClick={reload}>Refresh</Button>} />
      <FilterBar onReset={() => { setOrg(EMPTY_ORG); setContractorId(''); setRange({ date_from: '', date_to: '' }); }}>
        <Grid container spacing={1.5} sx={{ flex: 1, minWidth: 300 }}>
          <OrgSelect value={org} onChange={setOrg} size={4} showAll />
        </Grid>
        <SelectFilter label="Contractor" value={contractorId} onChange={setContractorId} options={contractors} width={240} />
        <DateFilter label="Registered from" value={range.date_from} onChange={(v) => setRange({ ...range, date_from: v })} />
        <DateFilter label="Registered to" value={range.date_to} onChange={(v) => setRange({ ...range, date_to: v })} />
      </FilterBar>
      {error && <ErrorState error={error} onRetry={reload} />}
      {loading && !data ? <LoadingState /> : data && (
        <>
          <Grid container spacing={2} sx={{ mb: 2.5 }}>
            {cards.map((card) => <Grid key={card.label} size={{ xs: 12, sm: 6, md: 4, lg: 3, xl: 2 }}><StatCard {...card} /></Grid>)}
          </Grid>
          <Grid container spacing={2.5}>
            <Grid size={{ xs: 12, lg: 7 }}>
              <Section title="Approval queue" subtitle="Oldest first">
                {data.approval_queue.length ? (
                  <List dense disablePadding sx={{ maxHeight: 340, overflowY: 'auto' }}>
                    {data.approval_queue.map((q) => (
                      <ListItemButton key={`${q.type}-${q.id}`} onClick={() => navigate(q.link)} sx={{ borderRadius: 1 }}>
                        <Chip size="small" label={titleCase(q.type)} sx={{ mr: 1.5, minWidth: 96 }} variant="outlined" />
                        <ListItemText primary={q.title} secondary={q.submitted_at ? `Submitted ${fmtDateTime(q.submitted_at)}` : undefined} />
                      </ListItemButton>
                    ))}
                  </List>
                ) : <EmptyState title="No pending approvals" />}
              </Section>
              <Grid container spacing={2.5}>
                <Grid size={{ xs: 12, md: 6 }}><Section title="Contractors by status"><DistributionBars data={data.contractor_status.map((s) => ({ name: s.status, count: s.count }))} label="Contractors" /></Section></Grid>
                <Grid size={{ xs: 12, md: 6 }}><Section title="Licence validity"><DistributionBars data={data.licence_validity.map((s) => ({ name: s.status, count: s.count }))} label="Licences" /></Section></Grid>
                <Grid size={{ xs: 12, md: 6 }}><Section title="Work orders by status"><DistributionBars data={data.work_order_status.map((s) => ({ name: s.status, count: s.count }))} label="Work orders" /></Section></Grid>
                <Grid size={{ xs: 12, md: 6 }}><Section title="Documents by status"><DistributionBars data={data.document_status.map((s) => ({ name: s.status, count: s.count }))} label="Documents" /></Section></Grid>
                <Grid size={{ xs: 12, md: 6 }}><Section title="Active employees by unit"><DistributionBars data={data.employees_by_unit} label="Employees" /></Section></Grid>
                <Grid size={{ xs: 12, md: 6 }}><Section title="Active employees by contractor"><DistributionBars data={data.employees_by_contractor} label="Employees" /></Section></Grid>
              </Grid>
              <Section title="Registration submissions"><TrendLine data={data.registration_trend} label="Registrations" /></Section>
            </Grid>
            <Grid size={{ xs: 12, lg: 5 }}>
              <Section title="Upcoming expiries"><ExpiryList items={data.upcoming_expiries} showContractor /></Section>
              <Section title="Recent activities"><ActivityList items={data.recent_activities} /></Section>
            </Grid>
          </Grid>
        </>
      )}
    </>
  );
}
