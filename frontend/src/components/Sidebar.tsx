import { useState, type ReactNode } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import { Layout, Menu, Tooltip, Button, Avatar, Drawer, App } from 'antd';
import {
  DashboardOutlined, BookOutlined, LineChartOutlined, SettingOutlined,
  MenuFoldOutlined, MenuUnfoldOutlined, MoonOutlined, SunOutlined,
  LogoutOutlined, SearchOutlined, SafetyCertificateOutlined,
  FileProtectOutlined, EditOutlined, RadarChartOutlined, AuditOutlined,
  MedicineBoxOutlined, MenuOutlined, ProjectOutlined, ExperimentOutlined, DatabaseOutlined, AppstoreOutlined, FolderOpenOutlined,
} from '@ant-design/icons';
import { useTheme } from '../theme/themeContext';
import { useBreakpoint } from '../hooks/useBreakpoint';
import { getNavigationContext, getUserPermissions, isNavigationItemVisible, navigationItems } from '../lib/navigation';
import { queryClient } from '../api/queryClient';
import { useCommand, useWorkspace } from '../lib/workspaceStore';

const icons: Record<string, ReactNode> = {
  '/dashboard': <DashboardOutlined />, '/agents': <AuditOutlined />,
  '/notebooks': <BookOutlined />, '/studies': <LineChartOutlined />,
  '/writing': <EditOutlined />, '/competitor': <RadarChartOutlined />,
  '/safety': <SafetyCertificateOutlined />, '/governance': <AuditOutlined />,
  '/regulatory': <FileProtectOutlined />, '/literature': <FolderOpenOutlined />,
  '/projects': <ProjectOutlined />, '/experiments': <ExperimentOutlined />, '/compounds': <AppstoreOutlined />,
  '/lims': <DatabaseOutlined />, '/inventory': <AppstoreOutlined />, '/quality': <AuditOutlined />,
};

function Sidebar() {
  const navigate = useNavigate();
  const location = useLocation();
  const { themeMode, toggleTheme } = useTheme();
  const { isMobile } = useBreakpoint();
  const collapsed = useWorkspace(state => state.collapsed);
  const setCollapsed = useWorkspace(state => state.setCollapsed);
  const setCommandOpen = useCommand(state => state.setOpen);
  const { modal } = App.useApp();
  const openSearch = () => { setMobileOpen(false); setCommandOpen(true); };
  const [mobileOpen, setMobileOpen] = useState(false);
  const activeKey = getNavigationContext(location.pathname).activePath;
  const userInfo = (() => {
    try { return JSON.parse(localStorage.getItem('user') || 'null'); }
    catch { return null; }
  })();
  const permissions: string[] | undefined = getUserPermissions();
  const visibleMainNav = navigationItems.filter(item => isNavigationItemVisible(item, permissions));
  const displayName = userInfo?.display_name || userInfo?.username || '用户';
  const compact = !isMobile && collapsed;
  const handleMenuClick = ({ key }: { key: string }) => {
    navigate(key);
    setMobileOpen(false);
  };
  const handleLogout = () => {
    modal.confirm({
      title: '确认退出', content: '确定要退出登录吗？', okText: '退出', cancelText: '取消',
      onOk: () => {
        localStorage.removeItem('access_token');
        localStorage.removeItem('refresh_token');
        localStorage.removeItem('user');
        queryClient.clear();
        useWorkspace.setState({ recent: [] });
        navigate('/login');
      },
    });
  };
  const groups = [
    { key: 'workspace', label: '工作空间' },
    { key: 'medical', label: '医学业务' },
    { key: 'research', label: '研发与实验室' },
    { key: 'compliance', label: '治理与合规' },
  ];
  const menuItems = compact
    ? visibleMainNav.map(item => ({ key: item.path, label: item.label, icon: icons[item.path] }))
    : groups.map(group => ({
      type: 'group' as const, key: group.key, label: group.label,
      children: visibleMainNav.filter(item => item.group === group.key).map(item => ({ key: item.path, label: item.label, icon: icons[item.path] })),
    })).filter(group => group.children.length > 0);
  const themeLabel = themeMode === 'dark' ? '切换浅色模式' : '切换深色模式';
  const content = (
    <div className="aikg-sidebar-content">
      <div className="aikg-brand-row">
        <Link to="/dashboard" onClick={() => setMobileOpen(false)} className="aikg-brand" aria-label="AI 医学平台工作台">
          <span className="aikg-brand-mark"><MedicineBoxOutlined /></span>
          {!compact && <span><strong>AI 医学平台</strong><small>MEDICAL SCIENCE</small></span>}
        </Link>
        {!compact && !isMobile && <Button type="text" size="small" aria-label="收起导航" icon={<MenuFoldOutlined />} onClick={() => setCollapsed(true)} />}
      </div>
      {compact && <Button type="text" className="aikg-sidebar-expand" aria-label="展开导航" icon={<MenuUnfoldOutlined />} onClick={() => setCollapsed(false)} />}
      <Tooltip title={compact ? '全局搜索' : ''} placement="right">
        <Button className="aikg-sidebar-search" icon={<SearchOutlined />} aria-label="全局搜索" onClick={openSearch}>
          {!compact && <>全局搜索 <kbd className="aikg-shortcut">{navigator.platform.includes('Mac') ? '⌘K' : 'Ctrl+K'}</kbd></>}
        </Button>
      </Tooltip>
      <nav className="aikg-sidebar-nav" aria-label="主导航">
        <Menu mode="inline" inlineCollapsed={compact} selectedKeys={[activeKey]} items={menuItems} onClick={handleMenuClick} />
      </nav>
      <div className="aikg-sidebar-footer">
        <Menu mode="inline" inlineCollapsed={compact} selectedKeys={[activeKey]} items={[{ key: '/settings', label: '设置', icon: <SettingOutlined /> }]} onClick={handleMenuClick} />
        <div className={`aikg-user-row${compact ? ' aikg-user-row--compact' : ''}`}>
          {!compact && <><Avatar className="aikg-user-avatar">{displayName[0].toUpperCase()}</Avatar><span className="aikg-user-name" title={displayName}>{displayName}<small>{userInfo?.email || '医学科学工作空间'}</small></span></>}
          <Tooltip title={themeLabel}><Button type="text" size="small" aria-label={themeLabel} icon={themeMode === 'dark' ? <SunOutlined /> : <MoonOutlined />} onClick={toggleTheme} /></Tooltip>
          <Tooltip title="退出登录"><Button type="text" size="small" aria-label="退出登录" icon={<LogoutOutlined />} onClick={handleLogout} /></Tooltip>
        </div>
      </div>
    </div>
  );

  if (isMobile) return (
    <>
      <header className="aikg-mobile-bar">
        <Button type="text" aria-label="打开导航" icon={<MenuOutlined />} onClick={() => setMobileOpen(true)} />
        <Link to="/dashboard" className="aikg-mobile-brand"><MedicineBoxOutlined /> AI 医学平台</Link>
        <Button type="text" aria-label="全局搜索" icon={<SearchOutlined />} onClick={openSearch} />
      </header>
      <Drawer title="工作空间导航" placement="left" size={280} open={mobileOpen} onClose={() => setMobileOpen(false)} styles={{ body: { padding: 0 } }}>
        {content}
      </Drawer>
    </>
  );
  return (
    <Layout.Sider className="aikg-sidebar" width="var(--aikg-sidebar-width)" collapsedWidth="var(--aikg-sidebar-collapsed-width)" collapsed={collapsed} trigger={null}>
      {content}
    </Layout.Sider>
  );
}

export default Sidebar;
