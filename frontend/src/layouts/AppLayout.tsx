import LockResetIcon from '@mui/icons-material/LockReset';
import LogoutIcon from '@mui/icons-material/Logout';
import MenuIcon from '@mui/icons-material/Menu';
import NotificationsOutlinedIcon from '@mui/icons-material/NotificationsOutlined';
import {
  AppBar, Avatar, Badge, Box, Chip, Divider, Drawer, IconButton, List, ListItemButton, ListItemIcon, ListItemText,
  ListSubheader, Menu, MenuItem, Toolbar, Tooltip, Typography, useMediaQuery, useTheme,
} from '@mui/material';
import { useCallback, useEffect, useState } from 'react';
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router';
import { notificationsApi } from '../api/services';
import { useAuth } from '../contexts/AuthContext';
import { visibleNav } from '../routes/navigation';

const DRAWER = 256;

export function AppLayout() {
  const { user, can, logout } = useAuth();
  const theme = useTheme();
  const desktop = useMediaQuery(theme.breakpoints.up('md'));
  const [open, setOpen] = useState(false);
  const [anchor, setAnchor] = useState<HTMLElement | null>(null);
  const [unread, setUnread] = useState(0);
  const navigate = useNavigate();
  const location = useLocation();

  const loadUnread = useCallback(() => {
    notificationsApi.unreadCount().then((r) => setUnread(r.count)).catch(() => undefined);
  }, []);
  useEffect(() => {
    loadUnread();
    const t = setInterval(loadUnread, 60000);
    window.addEventListener('notifications-changed', loadUnread);
    return () => {
      clearInterval(t);
      window.removeEventListener('notifications-changed', loadUnread);
    };
  }, [loadUnread]);
  useEffect(() => setOpen(false), [location.pathname]);

  if (!user) return null;
  const items = visibleNav(user.user_type, can);
  const main = items.filter((i) => !i.section);
  const admin = items.filter((i) => i.section === 'Administration');
  const roleNames = user.roles.map((r) => r.name).join(', ');

  const drawer = (
    <Box sx={{ height: '100%', display: 'flex', flexDirection: 'column', bgcolor: '#0F2A44', color: '#DCE6F2' }}>
      <Toolbar sx={{ px: 2.5 }}>
        <Box>
          <Typography sx={{ fontWeight: 800, letterSpacing: 0.5 }} color="#fff">CLMS · CSSP</Typography>
          <Typography variant="caption" sx={{ opacity: 0.7 }}>{user.user_type === 'CONTRACTOR' ? 'Contractor Portal' : 'CLMS Administration'}</Typography>
        </Box>
      </Toolbar>
      <Divider sx={{ borderColor: 'rgba(255,255,255,0.08)' }} />
      <List component="nav" aria-label="Main navigation" sx={{ px: 1, flex: 1, overflowY: 'auto' }}>
        {main.map((i) => <NavEntry key={i.to} {...i} />)}
        {admin.length > 0 && (
          <>
            <ListSubheader sx={{ bgcolor: 'transparent', color: 'rgba(255,255,255,0.5)', lineHeight: '32px', mt: 1 }}>Administration</ListSubheader>
            {admin.map((i) => <NavEntry key={i.to} {...i} />)}
          </>
        )}
      </List>
      {user.contractor_name && (
        <Box sx={{ p: 2, borderTop: '1px solid rgba(255,255,255,0.08)' }}>
          <Typography variant="caption" sx={{ opacity: 0.7 }}>Contractor</Typography>
          <Typography sx={{ fontWeight: 600 }} variant="body2" color="#fff">{user.contractor_name}</Typography>
          <Typography variant="caption" sx={{ opacity: 0.7 }}>{user.contractor_reference_no}</Typography>
        </Box>
      )}
    </Box>
  );

  return (
    <Box sx={{ display: 'flex', minHeight: '100vh' }}>
      <AppBar position="fixed" color="inherit" elevation={0}
        sx={{ width: { md: `calc(100% - ${DRAWER}px)` }, ml: { md: `${DRAWER}px` }, borderBottom: '1px solid', borderColor: 'divider' }}>
        <Toolbar>
          {!desktop && <IconButton edge="start" onClick={() => setOpen(true)} aria-label="Open menu" sx={{ mr: 1 }}><MenuIcon /></IconButton>}
          <Box sx={{ flex: 1 }}>
            {user.contractor_status && user.contractor_status !== 'ACTIVE' && (
              <Chip size="small" color="warning" label={`Registration: ${user.contractor_status.replace('_', ' ')}`} onClick={() => navigate('/registration')} />
            )}
          </Box>
          <Tooltip title="Notifications">
            <IconButton onClick={() => navigate('/notifications')} aria-label={`Notifications (${unread} unread)`}>
              <Badge badgeContent={unread} color="error" max={99}><NotificationsOutlinedIcon /></Badge>
            </IconButton>
          </Tooltip>
          <Box onClick={(e) => setAnchor(e.currentTarget)} sx={{ display: 'flex', alignItems: 'center', gap: 1, ml: 1.5, cursor: 'pointer' }} data-testid="user-menu">
            <Avatar sx={{ width: 34, height: 34, bgcolor: 'primary.main', fontSize: 14 }}>
              {user.full_name.split(' ').map((s) => s[0]).slice(0, 2).join('').toUpperCase()}
            </Avatar>
            <Box sx={{ display: { xs: 'none', sm: 'block' } }}>
              <Typography sx={{ fontWeight: 600, lineHeight: 1.2 }} variant="body2">{user.full_name}</Typography>
              <Typography variant="caption" color="text.secondary">{roleNames}</Typography>
            </Box>
          </Box>
          <Menu anchorEl={anchor} open={!!anchor} onClose={() => setAnchor(null)}>
            <MenuItem disabled><Typography variant="body2">{user.username} · {user.email}</Typography></MenuItem>
            <Divider />
            <MenuItem onClick={() => { setAnchor(null); navigate('/change-password'); }}>
              <ListItemIcon><LockResetIcon fontSize="small" /></ListItemIcon>Change password
            </MenuItem>
            <MenuItem onClick={async () => { setAnchor(null); await logout(); navigate('/login'); }}>
              <ListItemIcon><LogoutIcon fontSize="small" /></ListItemIcon>Sign out
            </MenuItem>
          </Menu>
        </Toolbar>
      </AppBar>
      <Box component="nav" sx={{ width: { md: DRAWER }, flexShrink: { md: 0 } }}>
        {desktop ? (
          <Drawer variant="permanent" open sx={{ '& .MuiDrawer-paper': { width: DRAWER, border: 0 } }}>{drawer}</Drawer>
        ) : (
          <Drawer variant="temporary" open={open} onClose={() => setOpen(false)} sx={{ '& .MuiDrawer-paper': { width: DRAWER } }}>{drawer}</Drawer>
        )}
      </Box>
      <Box component="main" sx={{ flex: 1, minWidth: 0, p: { xs: 2, sm: 3 }, mt: 8 }}>
        <Outlet />
      </Box>
    </Box>
  );
}

function NavEntry({ to, label, icon }: { to: string; label: string; icon: React.ReactNode }) {
  return (
    <ListItemButton component={NavLink} to={to}
      sx={{ borderRadius: 2, mb: 0.25, color: 'inherit', '&.active': { bgcolor: 'rgba(255,255,255,0.12)', color: '#fff', '& .MuiListItemIcon-root': { color: '#7FB3E6' } } }}>
      <ListItemIcon sx={{ color: 'rgba(255,255,255,0.6)', minWidth: 38 }}>{icon}</ListItemIcon>
      <ListItemText primary={label} slotProps={{ primary: { sx: { fontSize: 14, fontWeight: 500 } } }} />
    </ListItemButton>
  );
}
