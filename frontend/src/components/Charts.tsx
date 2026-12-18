import { Box, Typography } from '@mui/material';
import {
  Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts';
import { titleCase } from '../utils/format';
import { EmptyState } from './States';

// Validated categorical slots (dataviz reference palette, light mode), assigned in fixed order.
export const SERIES = ['#257de0', '#f47230'];
const AXIS = { fontSize: 12, fill: '#5B6576' };
const GRID = '#EEF1F5';

/** Horizontal single-hue bars for a status / category distribution (one series → no legend). */
export function DistributionBars({ data, height, label = 'Count' }: { data: { name: string; count: number }[]; height?: number; label?: string }) {
  if (!data.length || data.every((d) => d.count === 0)) return <EmptyState title="No data" />;
  const rows = data.map((d) => ({ ...d, name: titleCase(d.name) }));
  return (
    <ResponsiveContainer width="100%" height={height ?? Math.max(140, rows.length * 38 + 30)}>
      <BarChart data={rows} layout="vertical" margin={{ left: 8, right: 24, top: 4, bottom: 4 }} barCategoryGap={6}>
        <CartesianGrid horizontal={false} stroke={GRID} />
        <XAxis type="number" allowDecimals={false} tick={AXIS} axisLine={false} tickLine={false} />
        <YAxis type="category" dataKey="name" width={130} tick={AXIS} axisLine={false} tickLine={false} />
        <Tooltip cursor={{ fill: 'rgba(31,78,121,0.06)' }} formatter={(v) => [v, label]} />
        <Bar isAnimationActive={false} dataKey="count" name={label} fill={SERIES[0]} radius={[0, 4, 4, 0]} maxBarSize={22}
          label={{ position: 'right', fontSize: 12, fill: '#1B2533' }} />
      </BarChart>
    </ResponsiveContainer>
  );
}

/** Approved vs deployed manpower per work order (two series → legend). */
export function StrengthBars({ data }: { data: { work_order_number: string; approved: number; deployed: number }[] }) {
  if (!data.length) return <EmptyState title="No active work orders" />;
  return (
    <ResponsiveContainer width="100%" height={260}>
      <BarChart data={data} margin={{ left: 0, right: 8, top: 8, bottom: 4 }} barGap={2}>
        <CartesianGrid vertical={false} stroke={GRID} />
        <XAxis dataKey="work_order_number" tick={AXIS} axisLine={false} tickLine={false} />
        <YAxis allowDecimals={false} tick={AXIS} axisLine={false} tickLine={false} width={36} />
        <Tooltip cursor={{ fill: 'rgba(31,78,121,0.06)' }} />
        <Legend iconType="circle" wrapperStyle={{ fontSize: 12 }} />
        <Bar isAnimationActive={false} dataKey="approved" name="Approved manpower" fill={SERIES[0]} radius={[4, 4, 0, 0]} maxBarSize={28} />
        <Bar isAnimationActive={false} dataKey="deployed" name="Deployed" fill={SERIES[1]} radius={[4, 4, 0, 0]} maxBarSize={28} />
      </BarChart>
    </ResponsiveContainer>
  );
}

/** Single-series trend line (month on x). */
export function TrendLine({ data, label }: { data: { month: string; count: number }[]; label: string }) {
  if (!data.length) return <EmptyState title="No data" />;
  return (
    <Box>
      <ResponsiveContainer width="100%" height={220}>
        <LineChart data={data} margin={{ left: 0, right: 16, top: 8, bottom: 4 }}>
          <CartesianGrid vertical={false} stroke={GRID} />
          <XAxis dataKey="month" tick={AXIS} axisLine={false} tickLine={false} />
          <YAxis allowDecimals={false} tick={AXIS} axisLine={false} tickLine={false} width={32} />
          <Tooltip formatter={(v) => [v, label]} />
          <Line isAnimationActive={false} type="monotone" dataKey="count" name={label} stroke={SERIES[0]} strokeWidth={2} dot={{ r: 4 }} activeDot={{ r: 6 }} />
        </LineChart>
      </ResponsiveContainer>
      <Typography variant="caption" color="text.secondary">{label} per month</Typography>
    </Box>
  );
}
