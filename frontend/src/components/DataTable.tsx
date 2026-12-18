import {
  LinearProgress, Paper, Table, TableBody, TableCell, TableContainer, TableHead, TablePagination,
  TableRow, TableSortLabel,
} from '@mui/material';
import type { ReactNode } from 'react';
import { EmptyState } from './States';

export interface Column<T> {
  key: string;
  label: string;
  render?: (row: T) => ReactNode;
  sortable?: boolean;
  align?: 'left' | 'right' | 'center';
  width?: number | string;
  hide?: boolean;
}

export interface DataTableProps<T> {
  columns: Column<T>[];
  rows: T[];
  loading?: boolean;
  total?: number;
  page?: number;
  pageSize?: number;
  onPageChange?: (page: number) => void;
  onPageSizeChange?: (size: number) => void;
  sort?: string;
  order?: 'asc' | 'desc';
  onSort?: (key: string) => void;
  onRowClick?: (row: T) => void;
  rowKey?: (row: T) => string | number;
  empty?: ReactNode;
  dense?: boolean;
}

export function DataTable<T>({
  columns, rows, loading, total, page = 1, pageSize = 20, onPageChange, onPageSizeChange, sort, order = 'asc',
  onSort, onRowClick, rowKey, empty, dense,
}: DataTableProps<T>) {
  const cols = columns.filter((c) => !c.hide);
  return (
    <Paper variant="outlined" sx={{ overflow: 'hidden' }}>
      {loading && <LinearProgress sx={{ height: 2 }} />}
      <TableContainer>
        <Table size={dense ? 'small' : 'medium'} sx={{ '& td, & th': { py: dense ? 0.75 : 1.25 } }}>
          <TableHead>
            <TableRow>
              {cols.map((c) => (
                <TableCell key={c.key} align={c.align} sx={{ width: c.width }}>
                  {c.sortable && onSort ? (
                    <TableSortLabel active={sort === c.key} direction={sort === c.key ? order : 'asc'} onClick={() => onSort(c.key)}>
                      {c.label}
                    </TableSortLabel>
                  ) : (
                    c.label
                  )}
                </TableCell>
              ))}
            </TableRow>
          </TableHead>
          <TableBody>
            {rows.map((row, i) => (
              <TableRow
                key={rowKey ? rowKey(row) : i}
                hover={!!onRowClick}
                onClick={onRowClick ? () => onRowClick(row) : undefined}
                sx={{ cursor: onRowClick ? 'pointer' : undefined }}
              >
                {cols.map((c) => (
                  <TableCell key={c.key} align={c.align}>
                    {c.render ? c.render(row) : String((row as Record<string, unknown>)[c.key] ?? '—')}
                  </TableCell>
                ))}
              </TableRow>
            ))}
            {!loading && rows.length === 0 && (
              <TableRow>
                <TableCell colSpan={cols.length}>{empty ?? <EmptyState />}</TableCell>
              </TableRow>
            )}
          </TableBody>
        </Table>
      </TableContainer>
      {onPageChange && total !== undefined && (
        <TablePagination
          component="div"
          count={total}
          page={Math.max(0, page - 1)}
          rowsPerPage={pageSize}
          rowsPerPageOptions={[10, 20, 50, 100]}
          onPageChange={(_, p) => onPageChange(p + 1)}
          onRowsPerPageChange={(e) => onPageSizeChange?.(Number(e.target.value))}
        />
      )}
    </Paper>
  );
}
