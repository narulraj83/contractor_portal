import { describe, expect, it } from 'vitest';
import { contractorSchema } from '../modules/contractors/schema';
import { employeeSchema } from '../modules/employees/schema';
import { licenceSchema } from '../modules/licences/LicenceDialogs';
import { changePasswordSchema, registerSchema, v } from '../utils/validation';

const errorsOf = (r: { success: boolean; error?: { issues: { path: PropertyKey[]; message: string }[] } }) =>
  Object.fromEntries((r.error?.issues ?? []).map((i) => [i.path.join('.'), i.message]));

describe('field validators (mirror backend rules)', () => {
  it('accepts and normalises a valid PAN / GSTIN / IFSC', () => {
    expect(v.pan.parse('abcde1234f')).toBe('ABCDE1234F');
    expect(v.gstin.parse('36ABCDE1234F1Z5')).toBe('36ABCDE1234F1Z5');
    expect(v.ifsc.parse('sbin0001234')).toBe('SBIN0001234');
  });
  it('rejects malformed identifiers', () => {
    expect(v.pan.safeParse('ABCD1234F').success).toBe(false);
    expect(v.ifsc.safeParse('SBIN1001234').success).toBe(false);
    expect(v.mobile.safeParse('12345').success).toBe(false);
    expect(v.mobile.safeParse('+91 9876543210').success).toBe(true);
  });
  it('treats blank optional identifiers as null', () => {
    expect(v.pan.parse('')).toBeNull();
  });
  it('enforces the password policy', () => {
    expect(v.password.safeParse('short1').success).toBe(false);
    expect(v.password.safeParse('onlyletters!!').success).toBe(false);
    expect(v.password.safeParse('Valid-pass-2026').success).toBe(true);
  });
});

describe('form schemas', () => {
  it('registration requires matching passwords', () => {
    const r = registerSchema.safeParse({ company_name: 'Acme Services', full_name: 'A User', username: 'acme.admin', email: 'a@acme.co.in', mobile: '9876543210', password: 'Valid-pass-2026', confirm: 'different' });
    expect(errorsOf(r)).toEqual({ confirm: 'Passwords do not match' });
  });
  it('change password must differ from the current password', () => {
    const r = changePasswordSchema.safeParse({ current_password: 'Valid-pass-2026', new_password: 'Valid-pass-2026', confirm: 'Valid-pass-2026' });
    expect(errorsOf(r).new_password).toBe('Choose a different password');
  });
  it('licence expiry must be after issue date and a unit is required', () => {
    const r = licenceSchema.safeParse({ client_id: 1, legal_entity_id: 1, unit_id: 0, licence_number: 'CL-1', licence_type: 'CLRA', issue_date: '2026-05-01', expiry_date: '2026-04-01', approved_manpower: 10 });
    const e = errorsOf(r);
    expect(e.unit_id).toBe('Unit is required');
    expect(e.expiry_date).toMatch(/after the issue date/);
  });
  it('contractor draft may omit the contact, but a started contact needs mobile and email', () => {
    const base = { name: 'Acme Services', mappings: [] };
    expect(contractorSchema.safeParse({ ...base, contact: { contact_person: '', mobile: '', email: '' } }).success).toBe(true);
    const e = errorsOf(contractorSchema.safeParse({ ...base, contact: { contact_person: 'Ravi', mobile: '', email: '' } }));
    expect(e['contact.mobile']).toBe('Mobile is required');
    expect(e['contact.email']).toBe('Email is required');
  });
  it('contractor mappings cannot repeat a unit', () => {
    const m = { client_id: 1, legal_entity_id: 1, unit_id: 7 };
    const r = contractorSchema.safeParse({ name: 'Acme Services', contact: { contact_person: '', mobile: '', email: '' }, mappings: [m, m] });
    expect(errorsOf(r).mappings).toBe('Each unit can be mapped only once');
  });
  it('employee joining date must follow date of birth and UAN must be 12 digits', () => {
    const r = employeeSchema.safeParse({ employee_code: 'E1', name: 'Ravi Kumar', date_of_birth: '2000-01-01', gender: 'Male', date_of_joining: '1999-01-01', uan: '12345' });
    const e = errorsOf(r);
    expect(e.date_of_joining).toMatch(/after the date of birth/);
    expect(e.uan).toBe('UAN must be 12 digits');
  });
});
