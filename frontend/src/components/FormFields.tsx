import { MenuItem, TextField, type TextFieldProps } from '@mui/material';
import { type Control, Controller, type FieldValues, type Path } from 'react-hook-form';

type Base<T extends FieldValues> = {
  name: Path<T>;
  control: Control<T>;
  label: string;
  required?: boolean;
  serverError?: string;
} & Omit<TextFieldProps, 'name' | 'label' | 'required'>;

/** Text / number / date / textarea field bound to react-hook-form. Empty strings become null. */
export function RHFText<T extends FieldValues>({ name, control, label, required, serverError, type, ...rest }: Base<T>) {
  return (
    <Controller
      name={name}
      control={control}
      render={({ field, fieldState }) => (
        <TextField
          {...rest}
          type={type}
          id={`f-${name}`}
          label={label + (required ? ' *' : '')}
          value={field.value ?? ''}
          onChange={(e) => field.onChange(type === 'number' ? (e.target.value === '' ? null : Number(e.target.value)) : e.target.value === '' ? null : e.target.value)}
          onBlur={field.onBlur}
          inputRef={field.ref}
          error={!!fieldState.error || !!serverError}
          helperText={fieldState.error?.message ?? serverError ?? rest.helperText}
          slotProps={{ ...(type === 'date' ? { inputLabel: { shrink: true } } : {}), ...rest.slotProps }}
        />
      )}
    />
  );
}

export function RHFSelect<T extends FieldValues>({ name, control, label, required, serverError, options, allowEmpty = true, ...rest }: Base<T> & {
  options: { value: string | number; label: string }[];
  allowEmpty?: boolean;
}) {
  return (
    <Controller
      name={name}
      control={control}
      render={({ field, fieldState }) => (
        <TextField
          {...rest}
          select
          id={`f-${name}`}
          label={label + (required ? ' *' : '')}
          value={field.value ?? ''}
          onChange={(e) => {
            const raw = e.target.value as string;
            const opt = options.find((o) => String(o.value) === raw);
            field.onChange(raw === '' ? null : opt && typeof opt.value === 'number' ? Number(raw) : raw);
          }}
          onBlur={field.onBlur}
          inputRef={field.ref}
          error={!!fieldState.error || !!serverError}
          helperText={fieldState.error?.message ?? serverError ?? rest.helperText}
        >
          {allowEmpty && <MenuItem value=""><em>Select…</em></MenuItem>}
          {options.map((o) => (
            <MenuItem key={o.value} value={String(o.value)}>{o.label}</MenuItem>
          ))}
        </TextField>
      )}
    />
  );
}
