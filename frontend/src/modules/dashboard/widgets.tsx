import { Box, Chip, List, ListItemButton, ListItemText, Stack, Typography } from '@mui/material';
import { useNavigate } from 'react-router';
import { EmptyState } from '../../components/States';
import type { Activity, ExpiryItem } from '../../types';
import { daysLeftLabel, fmtDate, fmtRelative, titleCase } from '../../utils/format';

const TYPE_LABEL: Record<string, string> = { LICENCE: 'Licence', WORK_ORDER: 'Work order', DOCUMENT: 'Document' };

export function ExpiryList({ items, showContractor }: { items: ExpiryItem[]; showContractor?: boolean }) {
  const navigate = useNavigate();
  if (!items.length) return <EmptyState title="Nothing expiring soon" />;
  return (
    <List dense disablePadding sx={{ maxHeight: 360, overflowY: 'auto' }}>
      {items.map((i) => (
        <ListItemButton key={`${i.type}-${i.id}`} onClick={() => navigate(i.link)} sx={{ borderRadius: 1 }}>
          <ListItemText
            primary={i.title}
            secondary={[TYPE_LABEL[i.type], showContractor ? i.contractor_name : null, i.unit_name, fmtDate(i.date)].filter(Boolean).join(' · ')}
          />
          <Chip size="small" color={i.days_left < 0 ? 'error' : i.days_left <= 7 ? 'warning' : 'default'} label={daysLeftLabel(i.days_left)} />
        </ListItemButton>
      ))}
    </List>
  );
}

export function ActivityList({ items }: { items: Activity[] }) {
  if (!items.length) return <EmptyState title="No recent activity" />;
  return (
    <Stack spacing={1.25} sx={{ maxHeight: 360, overflowY: 'auto' }}>
      {items.map((a) => (
        <Box key={a.id} sx={{ borderLeft: '3px solid', borderColor: 'primary.light', pl: 1.5 }}>
          <Typography variant="body2">{a.summary ?? `${titleCase(a.action)} ${titleCase(a.entity_type)}`}</Typography>
          <Typography variant="caption" color="text.secondary">{titleCase(a.action)} · {a.username ?? 'system'} · {fmtRelative(a.created_at)}</Typography>
        </Box>
      ))}
    </Stack>
  );
}
