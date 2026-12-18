import { lazy, type ReactNode, Suspense } from 'react';
import { createBrowserRouter, Navigate, type RouteObject } from 'react-router';
import { LoadingState } from '../components/States';
import { AppLayout } from '../layouts/AppLayout';
import LoginPage from '../modules/auth/LoginPage';
import RegisterPage from '../modules/auth/RegisterPage';
import { NotFoundPage } from '../pages/ErrorPages';
import { Guard, RequireAuth } from './guards';

const ChangePasswordPage = lazy(() => import('../modules/auth/ChangePasswordPage'));
const DashboardPage = lazy(() => import('../modules/dashboard/DashboardPage'));
const RegistrationPage = lazy(() => import('../modules/contractors/RegistrationPage'));
const ContractorListPage = lazy(() => import('../modules/contractors/ContractorListPage'));
const ContractorDetailPage = lazy(() => import('../modules/contractors/ContractorDetailPage'));
const LicenceListPage = lazy(() => import('../modules/licences/LicenceListPage'));
const LicenceDetailPage = lazy(() => import('../modules/licences/LicenceDetailPage'));
const WorkOrderListPage = lazy(() => import('../modules/workOrders/WorkOrderListPage'));
const WorkOrderDetailPage = lazy(() => import('../modules/workOrders/WorkOrderDetailPage'));
const EmployeeListPage = lazy(() => import('../modules/employees/EmployeeListPage'));
const EmployeeFormPage = lazy(() => import('../modules/employees/EmployeeFormPage'));
const EmployeeDetailPage = lazy(() => import('../modules/employees/EmployeeDetailPage'));
const EmployeeImportPage = lazy(() => import('../modules/employees/EmployeeImportPage'));
const DocumentsPage = lazy(() => import('../modules/documents/DocumentsPage'));
const NotificationsPage = lazy(() => import('../modules/notifications/NotificationsPage'));
const ReportsPage = lazy(() => import('../modules/reports/ReportsPage'));
const UsersPage = lazy(() => import('../modules/admin/UsersPage'));
const SettingsPage = lazy(() => import('../modules/admin/SettingsPage'));
const MastersPage = lazy(() => import('../modules/admin/MastersPage'));
const AuditPage = lazy(() => import('../modules/admin/AuditPage'));

const page = (el: ReactNode, perms: string[] = [], userType?: 'CONTRACTOR' | 'CLMS') => (
  <Suspense fallback={<LoadingState />}>
    <Guard perms={perms} userType={userType}>{el}</Guard>
  </Suspense>
);

export const routes: RouteObject[] = [
  { path: '/login', element: <LoginPage /> },
  { path: '/register', element: <RegisterPage /> },
  {
    element: <RequireAuth />,
    children: [
      {
        element: <AppLayout />,
        children: [
          { index: true, element: <Navigate to="/dashboard" replace /> },
          { path: 'dashboard', element: page(<DashboardPage />, ['dashboard:contractor', 'dashboard:admin']) },
          { path: 'change-password', element: page(<ChangePasswordPage />) },
          { path: 'registration', element: page(<RegistrationPage />, ['contractor:view'], 'CONTRACTOR') },
          { path: 'admin/contractors', element: page(<ContractorListPage />, ['contractor:view'], 'CLMS') },
          { path: 'admin/contractors/:id', element: page(<ContractorDetailPage />, ['contractor:view'], 'CLMS') },
          { path: 'licences', element: page(<LicenceListPage />, ['licence:view']) },
          { path: 'licences/:id', element: page(<LicenceDetailPage />, ['licence:view']) },
          { path: 'work-orders', element: page(<WorkOrderListPage />, ['work_order:view']) },
          { path: 'work-orders/:id', element: page(<WorkOrderDetailPage />, ['work_order:view']) },
          { path: 'employees', element: page(<EmployeeListPage />, ['employee:view']) },
          { path: 'employees/new', element: page(<EmployeeFormPage />, ['employee:create'], 'CONTRACTOR') },
          { path: 'employees/import', element: page(<EmployeeImportPage />, ['employee:import'], 'CONTRACTOR') },
          { path: 'employees/:id', element: page(<EmployeeDetailPage />, ['employee:view']) },
          { path: 'employees/:id/edit', element: page(<EmployeeFormPage />, ['employee:edit'], 'CONTRACTOR') },
          { path: 'documents', element: page(<DocumentsPage />, ['document:view']) },
          { path: 'notifications', element: page(<NotificationsPage />) },
          { path: 'reports', element: page(<ReportsPage />, ['report:view']) },
          { path: 'users', element: page(<UsersPage />, ['user:manage']) },
          { path: 'admin/settings', element: page(<SettingsPage />, ['settings:view'], 'CLMS') },
          { path: 'admin/masters', element: page(<MastersPage />, ['master:manage'], 'CLMS') },
          { path: 'admin/audit', element: page(<AuditPage />, ['audit:view'], 'CLMS') },
          { path: '*', element: <NotFoundPage /> },
        ],
      },
    ],
  },
];

export const router = createBrowserRouter(routes);
