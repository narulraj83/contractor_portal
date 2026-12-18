import AdminPanelSettingsOutlinedIcon from '@mui/icons-material/AdminPanelSettingsOutlined';
import AssessmentOutlinedIcon from '@mui/icons-material/AssessmentOutlined';
import AssignmentOutlinedIcon from '@mui/icons-material/AssignmentOutlined';
import BadgeOutlinedIcon from '@mui/icons-material/BadgeOutlined';
import BusinessOutlinedIcon from '@mui/icons-material/BusinessOutlined';
import DashboardOutlinedIcon from '@mui/icons-material/DashboardOutlined';
import DescriptionOutlinedIcon from '@mui/icons-material/DescriptionOutlined';
import GroupsOutlinedIcon from '@mui/icons-material/GroupsOutlined';
import HistoryOutlinedIcon from '@mui/icons-material/HistoryOutlined';
import ManageAccountsOutlinedIcon from '@mui/icons-material/ManageAccountsOutlined';
import NotificationsOutlinedIcon from '@mui/icons-material/NotificationsOutlined';
import SettingsOutlinedIcon from '@mui/icons-material/SettingsOutlined';
import StorefrontOutlinedIcon from '@mui/icons-material/StorefrontOutlined';
import VerifiedOutlinedIcon from '@mui/icons-material/VerifiedOutlined';
import type { ReactNode } from 'react';

export interface NavItem {
  label: string;
  to: string;
  icon: ReactNode;
  /** Any one of these permissions grants the item. Empty = every signed-in user. */
  perms: string[];
  userType?: 'CONTRACTOR' | 'CLMS';
  section?: string;
}

export const NAV_ITEMS: NavItem[] = [
  { label: 'Dashboard', to: '/dashboard', icon: <DashboardOutlinedIcon />, perms: ['dashboard:contractor', 'dashboard:admin'] },
  { label: 'Company Registration', to: '/registration', icon: <StorefrontOutlinedIcon />, perms: ['contractor:view'], userType: 'CONTRACTOR' },
  { label: 'Contractors', to: '/admin/contractors', icon: <BusinessOutlinedIcon />, perms: ['contractor:view'], userType: 'CLMS' },
  { label: 'Licences', to: '/licences', icon: <VerifiedOutlinedIcon />, perms: ['licence:view'] },
  { label: 'Work Orders', to: '/work-orders', icon: <AssignmentOutlinedIcon />, perms: ['work_order:view'] },
  { label: 'Employees', to: '/employees', icon: <BadgeOutlinedIcon />, perms: ['employee:view'] },
  { label: 'Documents', to: '/documents', icon: <DescriptionOutlinedIcon />, perms: ['document:view'] },
  { label: 'Reports', to: '/reports', icon: <AssessmentOutlinedIcon />, perms: ['report:view'] },
  { label: 'Notifications', to: '/notifications', icon: <NotificationsOutlinedIcon />, perms: [] },
  { label: 'Users', to: '/users', icon: <ManageAccountsOutlinedIcon />, perms: ['user:manage'], section: 'Administration' },
  { label: 'Masters', to: '/admin/masters', icon: <GroupsOutlinedIcon />, perms: ['master:manage'], userType: 'CLMS', section: 'Administration' },
  { label: 'Settings', to: '/admin/settings', icon: <SettingsOutlinedIcon />, perms: ['settings:view'], userType: 'CLMS', section: 'Administration' },
  { label: 'Audit Logs', to: '/admin/audit', icon: <HistoryOutlinedIcon />, perms: ['audit:view'], userType: 'CLMS', section: 'Administration' },
];

export const ADMIN_ICON = <AdminPanelSettingsOutlinedIcon />;

export function visibleNav(userType: string | undefined, has: (p: string) => boolean): NavItem[] {
  return NAV_ITEMS.filter(
    (i) => (!i.userType || i.userType === userType) && (i.perms.length === 0 || i.perms.some(has)),
  );
}
