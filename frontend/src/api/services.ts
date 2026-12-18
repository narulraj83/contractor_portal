import { api } from './client';
import type {
  AdminDashboard,
  ApprovalEvent,
  AuditEvent,
  AuditLog,
  Client,
  CompletenessItem,
  ComplianceSummary,
  Contractor,
  ContractorDashboard,
  ContractorListItem,
  Deployment,
  DocumentCategory,
  DocumentRecord,
  Employee,
  Extraction,
  ImportPreview,
  Licence,
  LoginHistory,
  Lookup,
  Me,
  Notification,
  Page,
  PublicConfig,
  Renewal,
  ReportDef,
  ReportResult,
  Requirement,
  Role,
  Setting,
  User,
  WorkOrder,
} from '../types';

export type Params = Record<string, string | number | boolean | null | undefined>;

const clean = (p?: Params) =>
  Object.fromEntries(Object.entries(p ?? {}).filter(([, v]) => v !== '' && v !== null && v !== undefined));

const get = async <T>(url: string, params?: Params) => (await api.get<T>(url, { params: clean(params) })).data;
const post = async <T>(url: string, body?: unknown) => (await api.post<T>(url, body ?? {})).data;
const put = async <T>(url: string, body?: unknown) => (await api.put<T>(url, body ?? {})).data;
const del = async <T>(url: string) => (await api.delete<T>(url)).data;

export const authApi = {
  login: (username: string, password: string) =>
    post<{ access_token: string; expires_in: number }>('/auth/login', { username, password }),
  logout: () => post('/auth/logout'),
  me: () => get<Me>('/auth/me'),
  register: (body: Record<string, string>) => post<{ message: string }>('/auth/register', body),
  changePassword: (current_password: string, new_password: string) =>
    post<{ message: string }>('/auth/change-password', { current_password, new_password }),
  config: () => get<PublicConfig>('/meta/config'),
};

export const mastersApi = {
  orgTree: (include_inactive = false) => get<Client[]>('/masters/org-tree', { include_inactive }),
  lookups: (category?: string, include_inactive = false) => get<Lookup[]>('/masters/lookups', { category, include_inactive }),
  saveClient: (id: number | null, body: unknown) => (id ? put(`/masters/clients/${id}`, body) : post('/masters/clients', body)),
  saveLegalEntity: (id: number | null, body: unknown) =>
    id ? put(`/masters/legal-entities/${id}`, body) : post('/masters/legal-entities', body),
  saveUnit: (id: number | null, body: unknown) => (id ? put(`/masters/units/${id}`, body) : post('/masters/units', body)),
  saveLookup: (id: number | null, body: unknown) => (id ? put(`/masters/lookups/${id}`, body) : post('/masters/lookups', body)),
};

export const usersApi = {
  list: (p?: Params) => get<Page<User>>('/users', p),
  roles: () => get<Role[]>('/users/roles'),
  create: (body: unknown) => post<User>('/users', body),
  update: (id: number, body: unknown) => put<User>(`/users/${id}`, body),
};

export const contractorsApi = {
  list: (p?: Params) => get<Page<ContractorListItem>>('/contractors', p),
  me: () => get<Contractor>('/contractors/me'),
  get: (id: number) => get<Contractor>(`/contractors/${id}`),
  update: (id: number, body: unknown) => put<Contractor>(`/contractors/${id}`, body),
  completeness: (id: number) => get<{ complete: boolean; items: CompletenessItem[] }>(`/contractors/${id}/completeness`),
  submit: (id: number) => post<Contractor>(`/contractors/${id}/submit`),
  startReview: (id: number) => post<Contractor>(`/contractors/${id}/start-review`),
  approve: (id: number, remarks: string | null, activate: boolean) =>
    post<Contractor>(`/contractors/${id}/approve`, { remarks, activate }),
  reject: (id: number, remarks: string) => post<Contractor>(`/contractors/${id}/reject`, { remarks }),
  activate: (id: number, remarks: string | null) => post<Contractor>(`/contractors/${id}/activate`, { remarks }),
  deactivate: (id: number, remarks: string) => post<Contractor>(`/contractors/${id}/deactivate`, { remarks }),
  history: (id: number) => get<ApprovalEvent[]>(`/contractors/${id}/history`),
};

export const licencesApi = {
  list: (p?: Params) => get<Page<Licence>>('/licences', p),
  get: (id: number) => get<Licence>(`/licences/${id}`),
  create: (body: unknown) => post<Licence>('/licences', body),
  update: (id: number, body: unknown) => put<Licence>(`/licences/${id}`, body),
  remove: (id: number) => del(`/licences/${id}`),
  submit: (id: number) => post<Licence>(`/licences/${id}/submit`),
  approve: (id: number, remarks: string | null) => post<Licence>(`/licences/${id}/approve`, { remarks }),
  reject: (id: number, remarks: string) => post<Licence>(`/licences/${id}/reject`, { remarks }),
  history: (id: number) => get<{ renewals: Renewal[]; events: AuditEvent[] }>(`/licences/${id}/history`),
  renewalPrefill: (id: number) =>
    get<{ licence: Licence; suggested: Record<string, string | number | null> }>(`/licences/${id}/renewal-prefill`),
  renew: (id: number, body: unknown) => post<Renewal>(`/licences/${id}/renew`, body),
  renewals: (p?: Params) => get<Page<Renewal>>('/licences/renewals', p),
  getRenewal: (id: number) => get<Renewal>(`/licences/renewals/${id}`),
  updateRenewal: (id: number, body: unknown) => put<Renewal>(`/licences/renewals/${id}`, body),
  submitRenewal: (id: number) => post<Renewal>(`/licences/renewals/${id}/submit`),
  approveRenewal: (licenceId: number, renewal_id: number, remarks: string | null) =>
    post<Renewal>(`/licences/${licenceId}/approve-renewal`, { renewal_id, remarks }),
  rejectRenewal: (licenceId: number, renewal_id: number, remarks: string) =>
    post<Renewal>(`/licences/${licenceId}/reject-renewal`, { renewal_id, remarks }),
};

export const workOrdersApi = {
  list: (p?: Params) => get<Page<WorkOrder>>('/work-orders', p),
  get: (id: number) => get<WorkOrder>(`/work-orders/${id}`),
  create: (body: unknown) => post<WorkOrder>('/work-orders', body),
  update: (id: number, body: unknown) => put<WorkOrder>(`/work-orders/${id}`, body),
  remove: (id: number) => del(`/work-orders/${id}`),
  assign: (id: number, contractor_id: number) => post<WorkOrder>(`/work-orders/${id}/assign`, { contractor_id }),
  acknowledge: (id: number, remarks: string | null) => post<WorkOrder>(`/work-orders/${id}/acknowledge`, { remarks }),
  activate: (id: number) => post<WorkOrder>(`/work-orders/${id}/activate`),
  extend: (id: number, body: unknown) => post<WorkOrder>(`/work-orders/${id}/extend`, body),
  complete: (id: number, remarks: string | null) => post<WorkOrder>(`/work-orders/${id}/complete`, { remarks }),
  close: (id: number, remarks: string | null) => post<WorkOrder>(`/work-orders/${id}/close`, { remarks }),
};

export const employeesApi = {
  list: (p?: Params) => get<Page<Employee>>('/employees', p),
  get: (id: number) => get<Employee>(`/employees/${id}`),
  create: (body: unknown) => post<Employee>('/employees', body),
  update: (id: number, body: unknown) => put<Employee>(`/employees/${id}`, body),
  remove: (id: number) => del(`/employees/${id}`),
  transfer: (id: number, body: unknown) => post<Employee>(`/employees/${id}/transfer`, body),
  exit: (id: number, body: unknown) => post<Employee>(`/employees/${id}/exit`, body),
  activate: (id: number, remarks: string | null) => post<Employee>(`/employees/${id}/activate`, { remarks }),
  deactivate: (id: number, remarks: string | null) => post<Employee>(`/employees/${id}/deactivate`, { remarks }),
  history: (id: number) => get<{ deployments: Deployment[]; events: AuditEvent[] }>(`/employees/${id}/history`),
  importPreview: async (file: File, mapping?: Record<string, string | null>) => {
    const fd = new FormData();
    fd.append('file', file);
    if (mapping) fd.append('mapping', JSON.stringify(mapping));
    return (await api.post<ImportPreview>('/employees/import/preview', fd)).data;
  },
  importCommit: (import_id: string) =>
    post<{ imported: number; failed: number; errors: { row_number: number; errors: { field: string; message: string }[] }[] }>(
      '/employees/import',
      { import_id },
    ),
};

export interface UploadMeta {
  entity_type: string;
  entity_id?: number | null;
  category_id?: number;
  category_code?: string;
  title?: string;
  document_number?: string;
  issue_date?: string;
  expiry_date?: string;
}

const toForm = (file: File, meta: Record<string, unknown>) => {
  const fd = new FormData();
  fd.append('file', file);
  Object.entries(meta).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') fd.append(k, String(v));
  });
  return fd;
};

export const documentsApi = {
  list: (p?: Params) => get<Page<DocumentRecord>>('/documents', p),
  get: (id: number) => get<DocumentRecord>(`/documents/${id}`),
  categories: (entity_type?: string) => get<DocumentCategory[]>('/documents/categories', { entity_type }),
  requirements: (entity_type: string, entity_id?: number | null) =>
    get<Requirement[]>('/documents/requirements', { entity_type, entity_id }),
  upload: async (file: File, meta: UploadMeta) =>
    (await api.post<DocumentRecord>('/documents/upload', toForm(file, meta as unknown as Record<string, unknown>))).data,
  resubmit: async (id: number, file: File, meta: Partial<UploadMeta>) =>
    (await api.post<DocumentRecord>(`/documents/${id}/resubmit`, toForm(file, meta as Record<string, unknown>))).data,
  approve: (id: number, remarks: string | null) => post<DocumentRecord>(`/documents/${id}/approve`, { remarks }),
  reject: (id: number, remarks: string) => post<DocumentRecord>(`/documents/${id}/reject`, { remarks }),
  remove: (id: number) => del(`/documents/${id}`),
  versions: (id: number) => get<DocumentRecord[]>(`/documents/${id}/versions`),
  history: (id: number) => get<ApprovalEvent[]>(`/documents/${id}/history`),
};

export const dashboardApi = {
  contractor: () => get<ContractorDashboard>('/dashboard/contractor'),
  admin: (p?: Params) => get<AdminDashboard>('/dashboard/admin', p),
};

export const notificationsApi = {
  list: (p?: Params) => get<Page<Notification>>('/notifications', p),
  unreadCount: () => get<{ count: number }>('/notifications/unread-count'),
  markRead: (id: number) => put<Notification>(`/notifications/${id}/read`),
  markAllRead: () => put<{ message: string }>('/notifications/read-all'),
};

export const reportsApi = {
  catalogue: () => get<ReportDef[]>('/reports'),
  run: (key: string, p?: Params) => get<ReportResult>(`/reports/${key}`, p),
};

export const adminApi = {
  settings: () => get<{ settings: Setting[]; events: string[] }>('/admin/settings'),
  updateSetting: (key: string, value: unknown) => put<{ key: string; value: unknown }>(`/admin/settings/${key}`, { value }),
  categories: () => get<DocumentCategory[]>('/admin/document-categories'),
  saveCategory: (id: number | null, body: unknown) =>
    id ? put<DocumentCategory>(`/admin/document-categories/${id}`, body) : post<DocumentCategory>('/admin/document-categories', body),
  auditLogs: (p?: Params) => get<Page<AuditLog>>('/admin/audit-logs', p),
  loginHistory: (p?: Params) => get<Page<LoginHistory>>('/admin/login-history', p),
  runExpiryCheck: () => post<Record<string, number>>('/admin/jobs/run-expiry-check'),
};

export const aiApi = {
  status: () => get<{ provider: string; available: boolean; features: Record<string, boolean> }>('/ai/status'),
  extractLicence: (document_id: number) => post<Extraction>('/ai/extract/licence', { document_id }),
  extractEmployee: (document_id: number) => post<Extraction>('/ai/extract/employee', { document_id }),
  verifyDocument: (document_id: number, expected: Record<string, string | null>) =>
    post<{ issues: { severity: string; code: string; message: string }[]; ok: boolean; text_checked: boolean }>(
      '/ai/verify-document',
      { document_id, expected },
    ),
  complianceSummary: (contractor_id?: number) => get<ComplianceSummary>('/ai/compliance-summary', { contractor_id }),
};
