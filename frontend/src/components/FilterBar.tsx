import RestartAltIcon from '@mui/icons-material/RestartAlt';
import SearchIcon from '@mui/icons-material/Search';
import { Button, InputAdornment, MenuItem, Paper, Stack, TextField } from '@mui/material';
import { type ReactNode, useEffect, useState } from 'react';
import { titleCase } from '../utils/format';

export function SearchBox({ value, onChange, placeholder = 'Search…' }: { value: string; onChange: (v: string) => void; placeholder?: string }) {
  const [text, setText] = useState(value);
  useEffect(() => setText(value), [value]);
  useEffect(() => {
    const t = setTimeout(() => text !== value && onChange(text), 400);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [text]);
  return (
    <TextField
      value={text}
      onChange={(e) => setText(e.target.value)}
      placeholder={placeholder}
      sx={{ minWidth: 220, maxWidth: 320 }}
      slotProps={{ input: { startAdornment: <InputAdornment position="start"><SearchIcon fontSize="small" /></InputAdornment> }, htmlInput: { 'aria-label': 'Search' } }}
    />
  );
}

export function SelectFilter({ label, value, onChange, options, width = 180 }: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  options: (string | { value: string | number; label: string })[];
  width?: number;
}) {
  return (
    <TextField select label={label} value={value} onChange={(e) => onChange(e.target.value)} sx={{ width }}>
      <MenuItem value="">All</MenuItem>
      {options.map((o) =>
        typeof o === 'string' ? (
          <MenuItem key={o} value={o}>{titleCase(o)}</MenuItem>
        ) : (
          <MenuItem key={o.value} value={String(o.value)}>{o.label}</MenuItem>
        ),
      )}
    </TextField>
  );
}

export function DateFilter({ label, value, onChange }: { label: string; value: string; onChange: (v: string) => void }) {
  return (
    <TextField type="date" label={label} value={value} onChange={(e) => onChange(e.target.value)} sx={{ width: 170 }}
      slotProps={{ inputLabel: { shrink: true } }} />
  );
}

export function FilterBar({ children, onReset }: { children: ReactNode; onReset?: () => void }) {
  return (
    <Paper variant="outlined" sx={{ p: 1.5, mb: 2 }}>
      <Stack direction="row" spacing={1.5} useFlexGap sx={{ flexWrap: 'wrap', alignItems: 'center' }}>
        {children}
        {onReset && <Button startIcon={<RestartAltIcon />} onClick={onReset} color="inherit">Reset</Button>}
      </Stack>
    </Paper>
  );
}
