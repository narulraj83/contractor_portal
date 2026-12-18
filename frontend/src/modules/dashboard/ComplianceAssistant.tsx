import AutoAwesomeOutlinedIcon from '@mui/icons-material/AutoAwesomeOutlined';
import { Alert, Box, Button, LinearProgress, List, ListItem, ListItemText, Stack, Typography } from '@mui/material';
import { useState } from 'react';
import { toApiError } from '../../api/client';
import { aiApi } from '../../api/services';
import { Section } from '../../components/Section';
import type { ComplianceSummary } from '../../types';
import { daysLeftLabel, fmtDate } from '../../utils/format';

/** Optional, rules-based compliance summary. Advisory only: it never changes any record. */
export function ComplianceAssistant({ contractorId }: { contractorId?: number }) {
  const [data, setData] = useState<ComplianceSummary | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const run = async () => {
    setBusy(true);
    setError(null);
    try {
      setData(await aiApi.complianceSummary(contractorId));
    } catch (e) {
      setError(toApiError(e).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <Section title="Compliance assistant" subtitle="Automated summary — please verify before acting"
      actions={<Button size="small" startIcon={<AutoAwesomeOutlinedIcon />} onClick={run} disabled={busy}>{data ? 'Refresh' : 'Generate'}</Button>}>
      {busy && <LinearProgress sx={{ mb: 1 }} />}
      {error && <Alert severity="info">{error}</Alert>}
      {!data && !busy && !error && <Typography variant="body2" color="text.secondary">Generate a summary of upcoming deadlines, missing items and risks.</Typography>}
      {data && (
        <Stack spacing={1.5}>
          <Box>
            <Typography variant="h4" component="div">{data.compliance_score}%</Typography>
            <Typography variant="caption" color="text.secondary">Compliance score · {fmtDate(data.generated_on)}</Typography>
            <LinearProgress variant="determinate" value={data.compliance_score} sx={{ mt: 1, height: 6, borderRadius: 3 }}
              color={data.compliance_score >= 80 ? 'success' : data.compliance_score >= 50 ? 'warning' : 'error'} />
          </Box>
          <Typography variant="body2">{data.summary}</Typography>
          {data.risks.length > 0 && <Alert severity="warning"><b>Risks:</b> {data.risks.join(' · ')}</Alert>}
          {data.missing_items.length > 0 && <Alert severity="error"><b>Missing:</b> {data.missing_items.join(' · ')}</Alert>}
          {data.upcoming_deadlines.length > 0 && (
            <List dense disablePadding>
              {data.upcoming_deadlines.slice(0, 6).map((d) => (
                <ListItem key={d.item + d.date} disableGutters>
                  <ListItemText primary={d.item} secondary={`${fmtDate(d.date)} · ${daysLeftLabel(d.days_left)}`} />
                </ListItem>
              ))}
            </List>
          )}
        </Stack>
      )}
    </Section>
  );
}
