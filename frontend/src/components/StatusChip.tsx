import { Chip, type ChipProps } from '@mui/material';
import { titleCase } from '../utils/format';

type Color = ChipProps['color'];

const COLORS: Record<string, Color> = {
  DRAFT: 'default', SUBMITTED: 'info', UNDER_REVIEW: 'secondary', APPROVED: 'success', REJECTED: 'error',
  ACTIVE: 'success', INACTIVE: 'default', CREATED: 'default', ASSIGNED: 'warning', ACKNOWLEDGED: 'info',
  COMPLETED: 'primary', CLOSED: 'default', EXITED: 'default', SUPERSEDED: 'default', VALID: 'success',
  EXPIRING: 'warning', EXPIRED: 'error', NOT_STARTED: 'info', CURRENT: 'success', ENDED: 'default',
};

export function StatusChip({ status, size = 'small', label }: { status: string | null | undefined; size?: ChipProps['size']; label?: string }) {
  if (!status) return null;
  const color = COLORS[status] ?? 'default';
  return (
    <Chip
      size={size}
      label={label ?? titleCase(status)}
      color={color}
      variant={color === 'default' ? 'outlined' : 'filled'}
      sx={{ minWidth: 72 }}
    />
  );
}
