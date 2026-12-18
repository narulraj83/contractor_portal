import { workOrdersApi } from '../../api/services';
import { useAsync } from '../../hooks/useAsync';

/** Work orders a contractor can deploy against (active, or acknowledged and started). */
export function useWorkOrderOptions(enabled = true) {
  const { data } = useAsync(() => workOrdersApi.list({ page_size: 500, validity: 'CURRENT', sort: 'work_order_number', order: 'asc' }), [], enabled);
  return (data?.items ?? [])
    .filter((w) => w.status === 'ACTIVE' || w.status === 'ACKNOWLEDGED')
    .map((w) => ({ value: w.id, label: `${w.work_order_number} · ${w.unit_name ?? ''} (${w.available_positions} open)` }));
}
