import ChevronLeftIcon from '@mui/icons-material/ChevronLeft';
import ChevronRightIcon from '@mui/icons-material/ChevronRight';
import { Box, IconButton, Stack, Tooltip, Typography } from '@mui/material';
import { useMemo, useState } from 'react';
import { useNavigate } from 'react-router';
import type { ExpiryItem } from '../types';
import { todayISO } from '../utils/format';

const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
const COLOR: Record<string, string> = { LICENCE: '#C62828', WORK_ORDER: '#ED6C02', DOCUMENT: '#0277BD' };

/** Month calendar of licence / work order / document expiries. */
export function ExpiryCalendar({ items }: { items: ExpiryItem[] }) {
  const navigate = useNavigate();
  const today = todayISO();
  const [cursor, setCursor] = useState(() => today.slice(0, 7));
  const [year, month] = cursor.split('-').map(Number) as [number, number];
  const byDate = useMemo(() => {
    const m = new Map<string, ExpiryItem[]>();
    items.forEach((i) => m.set(i.date, [...(m.get(i.date) ?? []), i]));
    return m;
  }, [items]);
  const first = new Date(Date.UTC(year, month - 1, 1));
  const offset = (first.getUTCDay() + 6) % 7;
  const daysIn = new Date(Date.UTC(year, month, 0)).getUTCDate();
  const cells = Array.from({ length: Math.ceil((offset + daysIn) / 7) * 7 }, (_, i) => i - offset + 1);
  const shift = (n: number) => {
    const d = new Date(Date.UTC(year, month - 1 + n, 1));
    setCursor(`${d.getUTCFullYear()}-${String(d.getUTCMonth() + 1).padStart(2, '0')}`);
  };
  return (
    <Box>
      <Stack direction="row" sx={{ alignItems: 'center', justifyContent: 'space-between', mb: 1 }}>
        <IconButton size="small" onClick={() => shift(-1)} aria-label="Previous month"><ChevronLeftIcon /></IconButton>
        <Typography sx={{ fontWeight: 600 }}>{first.toLocaleString('en-IN', { month: 'long', year: 'numeric', timeZone: 'UTC' })}</Typography>
        <IconButton size="small" onClick={() => shift(1)} aria-label="Next month"><ChevronRightIcon /></IconButton>
      </Stack>
      <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(7, minmax(0, 1fr))', gap: 0.5 }}>
        {DAYS.map((d) => <Typography key={d} variant="caption" align="center" color="text.secondary">{d}</Typography>)}
        {cells.map((day, i) => {
          if (day < 1 || day > daysIn) return <Box key={i} />;
          const iso = `${cursor}-${String(day).padStart(2, '0')}`;
          const list = byDate.get(iso) ?? [];
          const isToday = iso === today;
          return (
            <Tooltip key={i} title={list.map((l) => `${l.title}${l.contractor_name ? ` — ${l.contractor_name}` : ''}`).join('\n')} disableHoverListener={!list.length}>
              <Box onClick={() => list[0] && navigate(list[0].link)}
                sx={{ aspectRatio: '1.3', minWidth: 0, overflow: 'hidden', borderRadius: 1, border: '1px solid', borderColor: isToday ? 'primary.main' : 'divider',
                  p: 0.5, cursor: list.length ? 'pointer' : 'default', bgcolor: list.length ? 'action.hover' : undefined }}>
                <Typography sx={{ fontWeight: isToday ? 700 : 400 }} variant="caption">{day}</Typography>
                <Stack direction="row" spacing={0.3} sx={{ flexWrap: 'wrap' }}>
                  {list.slice(0, 4).map((l) => <Box key={`${l.type}${l.id}`} sx={{ width: 7, height: 7, borderRadius: '50%', bgcolor: COLOR[l.type] }} />)}
                </Stack>
              </Box>
            </Tooltip>
          );
        })}
      </Box>
      <Stack direction="row" spacing={2} sx={{ mt: 1 }}>
        {Object.entries(COLOR).map(([k, c]) => (
          <Stack key={k} direction="row" spacing={0.5} sx={{ alignItems: 'center' }}>
            <Box sx={{ width: 8, height: 8, borderRadius: '50%', bgcolor: c }} />
            <Typography variant="caption">{k === 'WORK_ORDER' ? 'Work order' : k[0] + k.slice(1).toLowerCase()}</Typography>
          </Stack>
        ))}
      </Stack>
    </Box>
  );
}
