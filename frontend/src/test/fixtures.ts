import type { ContractorDashboard, Me } from '../types';

const role = (code: string, name: string, user_type: 'CONTRACTOR' | 'CLMS') => ({ id: 1, code, name, user_type });

export const contractorAdmin: Me = {
  id: 10, username: 'lakshmi.admin', email: 'admin@lakshmi.example.in', full_name: 'Lakshmi Admin', mobile: null,
  user_type: 'CONTRACTOR', contractor_id: 5, contractor_name: 'Sri Lakshmi Facility Services', contractor_status: 'ACTIVE',
  contractor_reference_no: 'CSP-2026-00001', roles: [role('CONTRACTOR_ADMIN', 'Contractor Admin', 'CONTRACTOR')],
  permissions: ['dashboard:contractor', 'contractor:view', 'contractor:edit', 'licence:view', 'licence:create', 'work_order:view',
    'work_order:acknowledge', 'employee:view', 'employee:create', 'employee:import', 'document:view', 'document:create', 'report:view', 'user:manage'],
  all_units_access: false, last_login_at: null,
};

export const docCoordinator: Me = {
  ...contractorAdmin, id: 12, username: 'lakshmi.docs', full_name: 'Docs Coordinator',
  roles: [role('CONTRACTOR_DOC_COORDINATOR', 'Document Coordinator', 'CONTRACTOR')],
  // mirrors backend RoleCode.CONTRACTOR_DOC: sees employees (to file their documents) but not sensitive fields or user admin
  permissions: ['dashboard:contractor', 'contractor:view', 'report:view', 'ai:use', 'licence:view', 'licence:create', 'licence:edit', 'licence:submit',
    'licence:download', 'work_order:view', 'work_order:download', 'employee:view', 'document:view', 'document:create', 'document:submit',
    'document:download', 'document:delete'],
};

export const clmsViewer: Me = {
  id: 20, username: 'clms.viewer', email: 'viewer@clms.example.in', full_name: 'CLMS Viewer', mobile: null, user_type: 'CLMS',
  contractor_id: null, contractor_name: null, contractor_status: null, contractor_reference_no: null,
  roles: [role('CLMS_VIEWER', 'Viewer', 'CLMS')],
  permissions: ['dashboard:admin', 'contractor:view', 'licence:view', 'work_order:view', 'employee:view', 'document:view', 'report:view'],
  all_units_access: false, last_login_at: null,
};

export const clmsAdmin: Me = {
  ...clmsViewer, id: 21, username: 'clms.admin', full_name: 'CLMS Admin', roles: [role('CLMS_ADMIN', 'CLMS Admin', 'CLMS')],
  permissions: [...clmsViewer.permissions, 'contractor:approve', 'user:manage', 'master:manage', 'settings:view', 'settings:manage', 'audit:view'],
  all_units_access: true,
};

export const contractorDashboard: ContractorDashboard = {
  contractor: { id: 5, name: 'Sri Lakshmi Facility Services', status: 'ACTIVE', reference_no: 'CSP-2026-00001' },
  cards: {
    total_work_orders: 4, active_work_orders: 3, expiring_work_orders: 1, total_employees: 14, active_employees: 13,
    pending_approvals: 2, pending_documents: 5, approved_documents: 20, rejected_documents: 1, expiring_licences: 1, expired_licences: 0,
  },
  work_order_status: [{ status: 'ACTIVE', count: 3 }, { status: 'ASSIGNED', count: 1 }],
  employee_strength: [{ work_order_number: 'WO-1', unit_name: 'Hyderabad Plant', approved: 10, deployed: 8 }],
  employee_status: [{ status: 'ACTIVE', count: 13 }],
  document_status: [{ status: 'APPROVED', count: 20 }],
  expiry_calendar: [], upcoming_expiries: [], recent_activities: [],
  pending_tasks: [{ type: 'WORK_ORDER', title: '1 work order(s) awaiting your acknowledgement', link: '/work-orders?status=ASSIGNED', severity: 'warning' }],
  notifications: [],
};
