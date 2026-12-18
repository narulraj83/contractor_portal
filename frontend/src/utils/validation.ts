import { z } from 'zod';
import type { FieldValues, Path, UseFormSetError } from 'react-hook-form';
import { toApiError } from '../api/client';

// Mirrors backend app/utils/validators.py so users see errors before submitting.
export const PATTERNS = {
  pan: /^[A-Z]{5}[0-9]{4}[A-Z]$/,
  gstin: /^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$/,
  ifsc: /^[A-Z]{4}0[A-Z0-9]{6}$/,
  pin: /^[1-9][0-9]{5}$/,
  mobile: /^(\+91[\s-]?)?[6-9][0-9]{9}$/,
  uan: /^[0-9]{12}$/,
  esi: /^[0-9]{10,17}$/,
  account: /^[0-9]{9,18}$/,
  username: /^[A-Za-z0-9_.-]+$/,
};

const opt = (re: RegExp, msg: string) =>
  z.string().trim().toUpperCase().regex(re, msg).nullable().optional().or(z.literal('').transform(() => null));

export const v = {
  pan: opt(PATTERNS.pan, 'Invalid PAN (e.g. ABCDE1234F)'),
  gstin: opt(PATTERNS.gstin, 'Invalid GSTIN (15 characters)'),
  ifsc: opt(PATTERNS.ifsc, 'Invalid IFSC (e.g. SBIN0001234)'),
  pin: z.string().trim().regex(PATTERNS.pin, 'Invalid PIN code').nullable().optional().or(z.literal('').transform(() => null)),
  mobile: z.string().trim().regex(PATTERNS.mobile, 'Enter a valid 10-digit mobile number'),
  mobileOpt: z.string().trim().regex(PATTERNS.mobile, 'Enter a valid 10-digit mobile number').nullable().optional(),
  email: z.string().trim().email('Enter a valid email address'),
  uan: z.string().trim().regex(PATTERNS.uan, 'UAN must be 12 digits').nullable().optional(),
  esi: z.string().trim().regex(PATTERNS.esi, 'ESI number must be 10–17 digits').nullable().optional(),
  account: z.string().trim().regex(PATTERNS.account, 'Account number must be 9–18 digits').nullable().optional(),
  password: z
    .string()
    .min(10, 'At least 10 characters')
    .max(128, 'At most 128 characters')
    .regex(/[A-Za-z]/, 'Must contain a letter')
    .regex(/[0-9]/, 'Must contain a digit'),
  requiredText: (label: string, min = 1) => z.string({ error: `${label} is required` }).trim().min(min, `${label} is required`),
  requiredId: (label: string) => z.number({ error: `${label} is required` }).int().positive(`${label} is required`),
  requiredDate: (label: string) => z.string({ error: `${label} is required` }).regex(/^\d{4}-\d{2}-\d{2}$/, `${label} is required`),
  optText: z.string().trim().nullable().optional(),
};

export const loginSchema = z.object({
  username: z.string().trim().min(1, 'Username is required'),
  password: z.string().min(1, 'Password is required'),
});

export const registerSchema = z
  .object({
    company_name: v.requiredText('Company name', 3),
    full_name: v.requiredText('Your name', 2),
    username: z.string().trim().min(4, 'At least 4 characters').regex(PATTERNS.username, 'Letters, digits, . _ - only'),
    email: v.email,
    mobile: v.mobile,
    password: v.password,
    confirm: z.string(),
  })
  .refine((d) => d.password === d.confirm, { path: ['confirm'], message: 'Passwords do not match' });

export const changePasswordSchema = z
  .object({ current_password: z.string().min(1, 'Required'), new_password: v.password, confirm: z.string() })
  .refine((d) => d.new_password === d.confirm, { path: ['confirm'], message: 'Passwords do not match' })
  .refine((d) => d.new_password !== d.current_password, { path: ['new_password'], message: 'Choose a different password' });

/** Push server-side field errors (422 details) into a react-hook-form instance. Returns the general message. */
export function applyServerErrors<T extends FieldValues>(err: unknown, setError: UseFormSetError<T>): string {
  const e = toApiError(err);
  Object.entries(e.fieldErrors).forEach(([field, message]) => setError(field as Path<T>, { type: 'server', message }));
  return e.message;
}
