import { z } from 'zod';
import type { Contractor } from '../../types';
import { PATTERNS, v } from '../../utils/validation';

const str = (max: number) => z.string().trim().max(max, `At most ${max} characters`).nullable().optional();

export const contractorSchema = z.object({
  name: v.requiredText('Company name', 3),
  company_type: str(50),
  registration_number: str(50),
  pan: v.pan,
  gstin: v.gstin,
  registered_address: str(500),
  communication_address: str(500),
  state: str(100),
  district: str(100),
  pin_code: v.pin,
  bank_name: str(150),
  bank_branch: str(150),
  account_holder: str(150),
  account_number: v.account,
  ifsc_code: v.ifsc,
  contact: z
    .object({
      contact_person: z.string().trim(),
      designation: str(100),
      mobile: z.string().trim().regex(PATTERNS.mobile, 'Enter a valid 10-digit mobile number').or(z.literal('')),
      email: z.string().trim().email('Enter a valid email address').or(z.literal('')),
      alternate_mobile: v.mobileOpt,
    })
    .superRefine((c, ctx) => {
      // Drafts may omit the contact entirely; once started, the core fields are required.
      if (!c.contact_person && !c.mobile && !c.email) return;
      if (c.contact_person.length < 2) ctx.addIssue({ code: 'custom', path: ['contact_person'], message: 'Contact person is required' });
      if (!c.mobile) ctx.addIssue({ code: 'custom', path: ['mobile'], message: 'Mobile is required' });
      if (!c.email) ctx.addIssue({ code: 'custom', path: ['email'], message: 'Email is required' });
    }),
  mappings: z
    .array(
      z.object({
        client_id: v.requiredId('Client'),
        legal_entity_id: v.requiredId('Legal entity'),
        unit_id: v.requiredId('Unit'),
        contractor_category: z.string().nullable().optional(),
        service_type: z.string().nullable().optional(),
      }),
    )
    .refine((m) => new Set(m.map((x) => x.unit_id)).size === m.length, 'Each unit can be mapped only once'),
});

export type ContractorForm = z.infer<typeof contractorSchema>;

export function toForm(c: Contractor): ContractorForm {
  const contact = c.contacts.find((x) => x.is_primary) ?? c.contacts[0];
  return {
    name: c.name, company_type: c.company_type, registration_number: c.registration_number, pan: c.pan, gstin: c.gstin,
    registered_address: c.registered_address, communication_address: c.communication_address, state: c.state,
    district: c.district, pin_code: c.pin_code, bank_name: c.bank_name, bank_branch: c.bank_branch,
    account_holder: c.account_holder, account_number: null, ifsc_code: c.ifsc_code,
    contact: {
      contact_person: contact?.contact_person ?? '', designation: contact?.designation ?? null, mobile: contact?.mobile ?? '',
      email: contact?.email ?? '', alternate_mobile: contact?.alternate_mobile ?? null,
    },
    mappings: c.mappings.map((m) => ({
      client_id: m.client_id, legal_entity_id: m.legal_entity_id, unit_id: m.unit_id,
      contractor_category: m.contractor_category, service_type: m.service_type,
    })),
  };
}

/** Shape the form for the API: an empty contact block is sent as null. */
export function toPayload(f: ContractorForm) {
  const { contact, ...rest } = f;
  return { ...rest, contact: contact.contact_person ? { ...contact, alternate_mobile: contact.alternate_mobile || null } : null };
}
