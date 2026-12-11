import { Suspense, useEffect } from 'react';
import { Breadcrumb, Button, Layout, Spin } from 'antd';
import { HomeOutlined, SearchOutlined } from '@ant-design/icons';
import { Link, Outlet, useLocation } from 'react-router-dom';
import Sidebar from './Sidebar';
import CommandPalette from './CommandPalette';
import { useCommand, useWorkspace } from '../lib/workspaceStore';
import { getNavigationContext } from '../lib/navigation';

function AppLayout() {
  const { pathname } = useLocation();
  const setOpen = useCommand(state => state.setOpen);
  const visit = useWorkspace(state => state.visit);
  useEffect(() => {
    if (pathname !== '/' && pathname !== '/search') visit(pathname);
  }, [pathname, visit]);
  const current = getNavigationContext(pathname);

  return (
    <Layout className="aikg-app">
      <Sidebar />
      <CommandPalette />
      <Layout className="aikg-main">
        <header className="aikg-topbar">
          <Breadcrumb items={[
            { title: <Link to="/dashboard" aria-label="返回工作台"><HomeOutlined /></Link> },
            { title: current.parent ? <Link to={current.parent.path}>{current.parent.label}</Link> : current.label },
            ...(current.parent ? [{ title: current.label }] : []),
          ]} />
          <Button type="text" icon={<SearchOutlined />} onClick={() => setOpen(true)}>
            全局搜索 <kbd className="aikg-shortcut">{navigator.platform.includes('Mac') ? '⌘K' : 'Ctrl+K'}</kbd>
          </Button>
        </header>
        <Layout.Content id="main-content" className="aikg-main-content" tabIndex={-1}>
          <Suspense fallback={<div className="aikg-page-inner flex! justify-center! py-16!" role="status" aria-label="页面加载中"><Spin /></div>}>
            <Outlet />
          </Suspense>
        </Layout.Content>
      </Layout>
    </Layout>
  );
}

export default AppLayout;
