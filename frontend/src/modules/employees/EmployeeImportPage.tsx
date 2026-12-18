import CloudUploadOutlinedIcon from '@mui/icons-material/CloudUploadOutlined';
import DownloadIcon from '@mui/icons-material/Download';
import {
  Alert, Box, Button, Chip, Grid, LinearProgress, MenuItem, Paper, Stack, Step, StepLabel, Stepper, Table, TableBody,
  TableCell, TableContainer, TableHead, TableRow, TextField, ToggleButton, ToggleButtonGroup, Typography,
} from '@mui/material';
import { useRef, useState } from 'react';
import { useNavigate } from 'react-router';
import { downloadFile, toApiError } from '../../api/client';
import { employeesApi } from '../../api/services';
import { checkFile } from '../../components/DocumentDialogs';
import { PageHeader } from '../../components/PageHeader';
import { Section } from '../../components/Section';
import { useToast } from '../../contexts/ToastContext';
import type { ImportPreview } from '../../types';

type MappingInfo = { headers: string[]; mapping: Record<string, string | null>; fields: { key: string; label: string; required: boolean }[] };

export default function EmployeeImportPage() {
  const navigate = useNavigate();
  const toast = useToast();
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [mapInfo, setMapInfo] = useState<MappingInfo | null>(null);
  const [preview, setPreview] = useState<ImportPreview | null>(null);
  const [filter, setFilter] = useState<'all' | 'invalid' | 'valid'>('all');
  const [result, setResult] = useState<{ imported: number; failed: number; import_id: string } | null>(null);
  const step = result ? 3 : preview ? 2 : file ? 1 : 0;

  const runPreview = async (f: File, mapping?: Record<string, string | null>) => {
    setBusy(true);
    setError(null);
    try {
      const p = await employeesApi.importPreview(f, mapping);
      setPreview(p);
      setMapInfo({ headers: p.headers, mapping: p.mapping, fields: p.fields });
    } catch (e) {
      const err = toApiError(e);
      const d = err.details as Partial<MappingInfo> | undefined;
      if (d && !Array.isArray(d) && d.headers && d.fields) setMapInfo(d as MappingInfo);
      setError(err.message);
      setPreview(null);
    } finally {
      setBusy(false);
    }
  };
  const pick = (f: File | undefined) => {
    if (!f) return;
    const problem = checkFile(f, ['xlsx', 'xls']);
    if (problem) return setError(problem);
    setFile(f);
    setResult(null);
    setMapInfo(null);
    void runPreview(f);
  };
  const commit = async () => {
    if (!preview) return;
    setBusy(true);
    setError(null);
    try {
      const r = await employeesApi.importCommit(preview.import_id);
      setResult({ ...r, import_id: preview.import_id });
      toast.success(`${r.imported} employee(s) imported`);
    } catch (e) {
      setError(toApiError(e).message);
    } finally {
      setBusy(false);
    }
  };
  const reset = () => { setFile(null); setPreview(null); setMapInfo(null); setResult(null); setError(null); };
  const rows = (preview?.rows ?? []).filter((r) => filter === 'all' || (filter === 'valid' ? r.valid : !r.valid));
  const cols = (preview?.fields ?? []).filter((f) => preview?.mapping[f.key]);

  return (
    <>
      <PageHeader title="Bulk employee upload" subtitle="Upload an Excel file, review validation results, then import the valid rows"
        crumbs={[{ label: 'Employees', to: '/employees' }, { label: 'Bulk upload' }]}
        actions={<Button startIcon={<DownloadIcon />} onClick={() => downloadFile('/employees/import/template', 'employee_upload_template.xlsx').catch((e) => toast.error(e))}>Download template</Button>} />
      <Stepper activeStep={step} sx={{ mb: 3 }}>
        {['Select file', 'Map columns', 'Review', 'Done'].map((s) => <Step key={s}><StepLabel>{s}</StepLabel></Step>)}
      </Stepper>
      {busy && <LinearProgress sx={{ mb: 2 }} />}
      {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}

      {!result && (
        <Section title="1. Select file">
          <Box onClick={() => inputRef.current?.click()} onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); pick(e.dataTransfer.files[0]); }}
            sx={{ border: '2px dashed', borderColor: file ? 'success.main' : 'divider', borderRadius: 2, p: 4, textAlign: 'center', cursor: 'pointer', bgcolor: 'background.default' }}>
            <CloudUploadOutlinedIcon sx={{ fontSize: 44 }} color={file ? 'success' : 'action'} />
            <Typography>{file ? file.name : 'Click or drop the completed template (.xlsx)'}</Typography>
            <Typography variant="caption" color="text.secondary">Use the template's columns. Work order numbers must belong to your active work orders.</Typography>
            <input ref={inputRef} type="file" hidden accept=".xlsx,.xls" data-testid="import-file" onChange={(e) => { pick(e.target.files?.[0]); e.target.value = ''; }} />
          </Box>
        </Section>
      )}

      {mapInfo && file && !result && (
        <Section title="2. Column mapping" subtitle="Detected automatically — adjust if your headers differ"
          actions={<Button variant="outlined" onClick={() => runPreview(file, mapInfo.mapping)} disabled={busy}>Apply mapping & re-validate</Button>}>
          <Grid container spacing={1.5}>
            {mapInfo.fields.map((f) => (
              <Grid key={f.key} size={{ xs: 12, sm: 6, md: 3 }}>
                <TextField select label={f.label + (f.required ? ' *' : '')} value={mapInfo.mapping[f.key] ?? ''}
                  error={f.required && !mapInfo.mapping[f.key]}
                  onChange={(e) => setMapInfo({ ...mapInfo, mapping: { ...mapInfo.mapping, [f.key]: e.target.value || null } })}>
                  <MenuItem value=""><em>Not mapped</em></MenuItem>
                  {mapInfo.headers.map((h) => <MenuItem key={h} value={h}>{h}</MenuItem>)}
                </TextField>
              </Grid>
            ))}
          </Grid>
        </Section>
      )}

      {preview && !result && (
        <Section title="3. Review" noPadding
          subtitle={<Stack direction="row" spacing={1} sx={{ mt: 0.5 }}><Chip label={`${preview.total} rows`} /><Chip color="success" label={`${preview.valid} valid`} /><Chip color={preview.invalid ? 'error' : 'default'} label={`${preview.invalid} with errors`} /></Stack>}
          actions={<>
            <ToggleButtonGroup size="small" exclusive value={filter} onChange={(_, v) => v && setFilter(v)}>
              <ToggleButton value="all">All</ToggleButton><ToggleButton value="invalid">Errors</ToggleButton><ToggleButton value="valid">Valid</ToggleButton>
            </ToggleButtonGroup>
            {preview.invalid > 0 && <Button startIcon={<DownloadIcon />} onClick={() => downloadFile(`/employees/import/${preview.import_id}/errors`, 'import_errors.xlsx')}>Error report</Button>}
            <Button variant="contained" onClick={commit} disabled={busy || preview.valid === 0}>Import {preview.valid} valid row(s)</Button>
          </>}>
          <TableContainer component={Paper} variant="outlined" sx={{ maxHeight: 520, mx: 2.5, mb: 2.5, width: 'auto' }}>
            <Table size="small" stickyHeader>
              <TableHead>
                <TableRow>
                  <TableCell>Row</TableCell><TableCell>Result</TableCell>
                  {cols.map((c) => <TableCell key={c.key}>{c.label}</TableCell>)}
                </TableRow>
              </TableHead>
              <TableBody>
                {rows.map((r) => {
                  const bad = new Set(r.errors.map((x) => x.field));
                  return (
                    <TableRow key={r.row_number} sx={{ bgcolor: r.valid ? undefined : 'rgba(198,40,40,0.04)' }}>
                      <TableCell>{r.row_number}</TableCell>
                      <TableCell sx={{ minWidth: 220 }}>
                        {r.valid ? <Chip size="small" color="success" label="Valid" /> : r.errors.map((x) => <Typography key={x.field + x.message} variant="caption" color="error" sx={{ display: 'block' }}>{x.message}</Typography>)}
                      </TableCell>
                      {cols.map((c) => <TableCell key={c.key} sx={{ color: bad.has(c.key) ? 'error.main' : undefined, fontWeight: bad.has(c.key) ? 600 : undefined, whiteSpace: 'nowrap' }}>{r.data[c.key] ?? ''}</TableCell>)}
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>
          </TableContainer>
        </Section>
      )}

      {result && (
        <Section title="Import complete">
          <Alert severity={result.failed ? 'warning' : 'success'} sx={{ mb: 2 }}>
            {result.imported} employee(s) imported{result.failed ? `, ${result.failed} row(s) failed on re-validation` : ''}.
          </Alert>
          <Stack direction="row" spacing={1}>
            <Button variant="contained" onClick={() => navigate('/employees')}>View employees</Button>
            {result.failed > 0 && <Button startIcon={<DownloadIcon />} onClick={() => downloadFile(`/employees/import/${result.import_id}/errors`, 'import_errors.xlsx')}>Error report</Button>}
            <Button onClick={reset}>Upload another file</Button>
          </Stack>
        </Section>
      )}
    </>
  );
}
