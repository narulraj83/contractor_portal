import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useSearchParams } from 'react-router';
import { type ApiError, toApiError } from '../api/client';
import type { Params } from '../api/services';
import type { Page } from '../types';

export interface ListState {
  page: number;
  pageSize: number;
  sort?: string;
  order: 'asc' | 'desc';
  search: string;
  filters: Record<string, string>;
}

/**
 * Server-side paginated list with filters. Filters present in the URL query string
 * (e.g. /work-orders?status=ASSIGNED from a dashboard link) are used as initial values.
 */
export function usePagedList<T>(
  fetcher: (p: Params) => Promise<Page<T>>,
  initialFilters: Record<string, string> = {},
  opts: { pageSize?: number; sort?: string; order?: 'asc' | 'desc' } = {},
) {
  const [searchParams] = useSearchParams();
  const fromUrl = useMemo(() => {
    const out: Record<string, string> = {};
    Object.keys(initialFilters).forEach((k) => {
      const v = searchParams.get(k);
      if (v !== null) out[k] = v;
    });
    return out;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  const [state, setState] = useState<ListState>({
    page: 1,
    pageSize: opts.pageSize ?? 20,
    sort: opts.sort,
    order: opts.order ?? 'desc',
    search: searchParams.get('search') ?? '',
    filters: { ...initialFilters, ...fromUrl },
  });
  const [rows, setRows] = useState<T[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<ApiError | null>(null);
  const seq = useRef(0);
  const fetcherRef = useRef(fetcher);
  fetcherRef.current = fetcher;

  const load = useCallback(async () => {
    const id = ++seq.current;
    setLoading(true);
    setError(null);
    try {
      const res = await fetcherRef.current({
        page: state.page, page_size: state.pageSize, sort: state.sort, order: state.order,
        search: state.search || undefined, ...state.filters,
      });
      if (id === seq.current) {
        setRows(res.items);
        setTotal(res.total);
      }
    } catch (e) {
      if (id === seq.current) setError(toApiError(e));
    } finally {
      if (id === seq.current) setLoading(false);
    }
  }, [state]);

  useEffect(() => {
    void load();
  }, [load]);

  return {
    rows, total, loading, error, reload: load, state,
    setPage: (page: number) => setState((s) => ({ ...s, page })),
    setPageSize: (pageSize: number) => setState((s) => ({ ...s, pageSize, page: 1 })),
    setSort: (sort: string) =>
      setState((s) => ({ ...s, sort, order: s.sort === sort && s.order === 'asc' ? 'desc' : 'asc', page: 1 })),
    setSearch: (search: string) => setState((s) => ({ ...s, search, page: 1 })),
    setFilter: (key: string, value: string) =>
      setState((s) => ({ ...s, filters: { ...s.filters, [key]: value }, page: 1 })),
    resetFilters: () => setState((s) => ({ ...s, filters: { ...initialFilters }, search: '', page: 1 })),
  };
}
