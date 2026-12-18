import { z } from 'zod';
import type { Employee } from '../../types';
import { PATTERNS, v } from '../../utils/validation';

export const ID_PROOF_TYPES = ['AADHAAR', 'VOTER_ID', 'PASSPORT', 'DRIVING_LICENCE', 'PAN', 'OTHER'];
const optStr = (max: number) => z.string().trim().max(max).nullable().optional();
const optRe = (re: RegExp, msg: string) => z.string().trim().regex(re, msg).nullable().optional();

export const employeeSchema = z
  .object({
    employee_code: z.string().trim().min(1, 'Employee code is required').max(30).regex(/^[A-Za-z0-9][A-Za-z0-9/_\-.]*$/, 'Letters, digits and / _ - . only'),
    name: v.requiredText('Name', 2).max(150),
    date_of_birth: v.requiredDate('Date of birth'),
    gender: z.enum(['Male', 'Female', 'Other'], { error: 'Gender is required' }),
    father_spouse_name: optStr(150),
    mobile: v.mobileOpt,
    email: z.string().trim().email('Enter a valid email address').nullable().optional(),
    address: optStr(500),
    emergency_contact_name: optStr(150),
    emergency_contact_number: v.mobileOpt,
    date_of_joining: v.requiredDate('Date of joining'),
    work_order_id: z.number().int().positive().nullable().optional(),
    department: optStr(100),
    designation: optStr(100),
    category: optStr(50),
    shift: optStr(30),
    uan: optRe(PATTERNS.uan, 'UAN must be 12 digits'),
    esi_number: optRe(PATTERNS.esi, 'ESI number must be 10–17 digits'),
    id_proof_type: z.string().nullable().optional(),
    id_proof_number: optStr(40),
  })
  .refine((d) => !d.date_of_birth || !d.date_of_joining || d.date_of_joining > d.date_of_birth, {
    path: ['date_of_joining'], message: 'Joining date must be after the date of birth',
  })
  .refine((d) => !d.id_proof_number || !!d.id_proof_type, { path: ['id_proof_type'], message: 'Select the ID proof type' });

export type EmployeeForm = z.infer<typeof employeeSchema>;

/** Sensitive identifiers come back masked; the edit form starts them blank ("leave blank to keep"). */
export function toForm(e: Employee): EmployeeForm {
  return {
    employee_code: e.employee_code, name: e.name, date_of_birth: e.date_of_birth, gender: e.gender as EmployeeForm['gender'],
    father_spouse_name: e.father_spouse_name, mobile: e.mobile, email: e.email, address: e.address,
    emergency_contact_name: e.emergency_contact_name, emergency_contact_number: e.emergency_contact_number,
    date_of_joining: e.date_of_joining, work_order_id: e.current_work_order_id, department: e.department,
    designation: e.designation, category: e.category, shift: e.shift, uan: null, esi_number: null,
    id_proof_type: e.id_proof_type, id_proof_number: null,
  };
}
