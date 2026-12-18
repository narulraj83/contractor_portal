import { contractorsApi } from '../api/services';
import { useAuth } from '../contexts/AuthContext';
import { useAsync } from './useAsync';

/** Contractor dropdown options for CLMS users (scoped server-side to their units). */
export function useContractorOptions(statusFilter?: string) {
  const { isContractor, can } = useAuth();
  const enabled = !isContractor && can('contractor:view');
  const { data } = useAsync(
    () => contractorsApi.list({ page_size: 500, sort: 'name', order: 'asc', status: statusFilter }),
    [statusFilter],
    enabled,
  );
  return (data?.items ?? []).map((c) => ({ value: c.id, label: `${c.name} (${c.reference_no})` }));
}
