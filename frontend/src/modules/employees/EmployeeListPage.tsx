import AddIcon from '@mui/icons-material/Add';
import UploadFileIcon from '@mui/icons-material/UploadFile';
import WarningAmberIcon from '@mui/icons-material/WarningAmber';
import { Button, Tooltip, Typography } from '@mui/material';
import { useNavigate } from 'react-router';
import { employeesApi } from '../../api/services';
import { type Column, DataTable } from '../../components/DataTable';
import { FilterBar, SearchBox, SelectFilter } from '../../components/FilterBar';
import { PageHeader } from '../../components/PageHeader';
import { ErrorState } from '../../components/States';
import { StatusChip } from '../../components/StatusChip';
import { useAuth } from '../../contexts/AuthContext';
import { useMasters } from '../../contexts/MastersContext';
import { useContractorOptions } from '../../hooks/useContractorOptions';
import { usePagedList } from '../../hooks/usePagedList';
import type { Employee } from '../../types';
import { fmtDate } from '../../utils/format';
import { useWorkOrderOptions } from './useWorkOrderOptions';

export default function EmployeeListPage() {
  const navigate = useNavigate();
  const { can, isContractor, user } = useAuth();
  const { allUnits, options, label } = useMasters();
  const contractors = useContractorOptions();
  const workOrders = useWorkOrderOptions(isContractor);
  const list = usePagedList(employeesApi.list, { status: '', unit_id: '', contractor_id: '', work_order_id: '', department: '', designation: '' }, { sort: 'name', order: 'asc' });
  const active = user?.contractor_status === 'ACTIVE';
  const columns: Column<Employee>[] = [
    { key: 'employee_code', label: 'Code', sortable: true, render: (e) => <Typography sx={{ fontWeight: 600, fontSize: 14 }}>{e.employee_code}</Typography> },
    { key: 'name', label: 'Name', sortable: true, render: (e) => <>{e.name}{!e.documents_complete && e.status === 'ACTIVE' && <Tooltip title={`Missing: ${e.missing_documents.join(', ')}`}><WarningAmberIcon color="warning" fontSize="small" sx={{ ml: 0.5, verticalAlign: 'middle' }} /></Tooltip>}</> },
    { key: 'contractor_name', label: 'Contractor', hide: isContractor },
    { key: 'designation', label: 'Designation', render: (e) => label('DESIGNATION', e.designation) },
    { key: 'work_order_number', label: 'Work order', render: (e) => e.work_order_number ?? '—' },
    { key: 'unit_name', label: 'Unit', render: (e) => e.unit_name ?? '—' },
    { key: 'date_of_joining', label: 'Joined', sortable: true, render: (e) => fmtDate(e.date_of_joining) },
    { key: 'status', label: 'Status', sortable: true, render: (e) => <StatusChip status={e.status} /> },
  ];
  return (
    <>
      <PageHeader title="Employees" subtitle="Contract workforce, deployment and documents" crumbs={[{ label: 'Employees' }]}
        actions={isContractor && active && <>
          {can('employee:import') && <Button variant="outlined" startIcon={<UploadFileIcon />} onClick={() => navigate('/employees/import')}>Bulk upload</Button>}
          {can('employee:create') && <Button variant="contained" startIcon={<AddIcon />} onClick={() => navigate('/employees/new')}>Add employee</Button>}
        </>} />
      <FilterBar onReset={list.resetFilters}>
        <SearchBox value={list.state.search} onChange={list.setSearch} placeholder="Code, name, mobile…" />
        {!isContractor && <SelectFilter label="Contractor" value={list.state.filters.contractor_id} onChange={(v) => list.setFilter('contractor_id', v)} options={contractors} width={220} />}
        {isContractor && <SelectFilter label="Work order" value={list.state.filters.work_order_id} onChange={(v) => list.setFilter('work_order_id', v)} options={workOrders} width={220} />}
        <SelectFilter label="Unit" value={list.state.filters.unit_id} onChange={(v) => list.setFilter('unit_id', v)} options={allUnits.map((u) => ({ value: u.id, label: u.name }))} />
        <SelectFilter label="Department" value={list.state.filters.department} onChange={(v) => list.setFilter('department', v)} options={options('DEPARTMENT').map((o) => ({ value: o.code, label: o.label }))} />
        <SelectFilter label="Status" value={list.state.filters.status} onChange={(v) => list.setFilter('status', v)} options={['ACTIVE', 'INACTIVE', 'EXITED']} width={140} />
      </FilterBar>
      <ErrorState error={list.error} onRetry={list.reload} />
      <DataTable columns={columns} rows={list.rows} loading={list.loading} total={list.total} page={list.state.page}
        pageSize={list.state.pageSize} onPageChange={list.setPage} onPageSizeChange={list.setPageSize} sort={list.state.sort}
        order={list.state.order} onSort={list.setSort} rowKey={(e) => e.id} onRowClick={(e) => navigate(`/employees/${e.id}`)} />
    </>
  );
}
