import { Box, Table, TableBody, TableCell, TableHead, TableRow, Typography } from '@mui/material';
import { DetailGrid } from '../../components/DetailGrid';
import { Section } from '../../components/Section';
import { useMasters } from '../../contexts/MastersContext';
import type { Contractor } from '../../types';

/** Read-only contractor profile (sensitive values arrive masked unless the viewer may see them). */
export function ContractorView({ c }: { c: Contractor }) {
  const { label } = useMasters();
  const contact = c.contacts.find((x) => x.is_primary) ?? c.contacts[0];
  return (
    <>
      <Section title="Company details">
        <DetailGrid items={[
          { label: 'Company name', value: c.name },
          { label: 'Company type', value: label('COMPANY_TYPE', c.company_type) },
          { label: 'Registration number', value: c.registration_number },
          { label: 'PAN', value: c.pan },
          { label: 'GSTIN', value: c.gstin },
          { label: 'State / District', value: [c.state, c.district].filter(Boolean).join(' / ') },
          { label: 'Registered address', value: c.registered_address, span: 2 },
          { label: 'PIN code', value: c.pin_code },
          { label: 'Communication address', value: c.communication_address, span: 3 },
        ]} />
      </Section>
      <Section title="Contact person">
        {contact ? (
          <DetailGrid items={[
            { label: 'Name', value: contact.contact_person },
            { label: 'Designation', value: contact.designation },
            { label: 'Mobile', value: contact.mobile },
            { label: 'Email', value: contact.email },
            { label: 'Alternate mobile', value: contact.alternate_mobile },
          ]} />
        ) : <Typography color="text.secondary">Not provided</Typography>}
      </Section>
      <Section title="Bank details">
        <DetailGrid items={[
          { label: 'Bank', value: c.bank_name },
          { label: 'Branch', value: c.bank_branch },
          { label: 'Account holder', value: c.account_holder },
          { label: 'Account number', value: c.account_number },
          { label: 'IFSC', value: c.ifsc_code },
        ]} />
      </Section>
      <Section title="Client / unit mapping">
        {c.mappings.length ? (
          <Box sx={{ overflowX: 'auto' }}>
            <Table size="small">
              <TableHead><TableRow><TableCell>Client</TableCell><TableCell>Legal entity</TableCell><TableCell>Unit</TableCell><TableCell>Category</TableCell><TableCell>Service type</TableCell></TableRow></TableHead>
              <TableBody>
                {c.mappings.map((m) => (
                  <TableRow key={m.unit_id}>
                    <TableCell>{m.client_name}</TableCell><TableCell>{m.legal_entity_name}</TableCell><TableCell>{m.unit_name}</TableCell>
                    <TableCell>{label('CONTRACTOR_CATEGORY', m.contractor_category)}</TableCell><TableCell>{label('SERVICE_TYPE', m.service_type)}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </Box>
        ) : <Typography color="text.secondary">No units mapped</Typography>}
      </Section>
    </>
  );
}
