import CheckCircleIcon from '@mui/icons-material/CheckCircle';
import RadioButtonUncheckedIcon from '@mui/icons-material/RadioButtonUnchecked';
import { Box, List, ListItem, ListItemIcon, ListItemText, Step, StepLabel, Stepper, Typography } from '@mui/material';
import { HistoryTimeline } from '../../components/HistoryTimeline';
import { Section } from '../../components/Section';
import type { ApprovalEvent, CompletenessItem } from '../../types';
import { titleCase } from '../../utils/format';

const FLOW = ['DRAFT', 'SUBMITTED', 'UNDER_REVIEW', 'APPROVED', 'ACTIVE'];

export function StatusStepper({ status }: { status: string }) {
  const rejected = status === 'REJECTED';
  const idx = rejected ? 2 : FLOW.indexOf(status === 'INACTIVE' ? 'ACTIVE' : status);
  return (
    <Stepper activeStep={idx} alternativeLabel sx={{ mb: 3 }}>
      {FLOW.map((s, i) => (
        <Step key={s} completed={i < idx || (status === 'ACTIVE' && i === idx)}>
          <StepLabel error={rejected && i === 3}>{rejected && i === 3 ? 'Rejected' : titleCase(s)}</StepLabel>
        </Step>
      ))}
    </Stepper>
  );
}

export function CompletenessList({ items }: { items: CompletenessItem[] }) {
  const sections = [...new Set(items.map((i) => i.section))];
  return (
    <Box>
      {sections.map((s) => (
        <Box key={s} sx={{ mb: 1 }}>
          <Typography variant="overline" color="text.secondary">{s}</Typography>
          <List dense disablePadding>
            {items.filter((i) => i.section === s).map((i) => (
              <ListItem key={i.key} disableGutters sx={{ py: 0 }}>
                <ListItemIcon sx={{ minWidth: 30 }}>{i.ok ? <CheckCircleIcon color="success" fontSize="small" /> : <RadioButtonUncheckedIcon color="disabled" fontSize="small" />}</ListItemIcon>
                <ListItemText primary={i.label} slotProps={{ primary: { sx: { color: i.ok ? 'text.primary' : 'text.secondary' } } }} />
              </ListItem>
            ))}
          </List>
        </Box>
      ))}
    </Box>
  );
}

export function ApprovalHistory({ events }: { events: ApprovalEvent[] }) {
  return (
    <Section title="Approval history">
      <HistoryTimeline items={events.map((e) => ({
        id: e.id, when: e.acted_at, who: e.acted_by_name,
        title: `${titleCase(e.action)}${e.to_status ? ` → ${titleCase(e.to_status)}` : ''}`,
        subtitle: e.remarks,
        color: e.action === 'REJECTED' || e.to_status === 'REJECTED' ? 'error.main' : e.to_status === 'ACTIVE' || e.to_status === 'APPROVED' ? 'success.main' : undefined,
      }))} />
    </Section>
  );
}
