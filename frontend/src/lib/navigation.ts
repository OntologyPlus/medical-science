/** Route metadata shared by the navigation and breadcrumbs. */
export const navigationItems = [
  { path: '/dashboard', label: '工作台', group: 'workspace' },
  { path: '/agents', label: 'AI 任务', group: 'workspace' },
  { path: '/notebooks', label: '知识库', group: 'workspace' },
  { path: '/literature', label: '医学文献库', group: 'workspace' },
  { path: '/studies', label: '医学监察', group: 'medical', permission: 'study:read' },
  { path: '/writing', label: '医学撰写', group: 'medical', permission: 'writing:read' },
  { path: '/competitor', label: '竞品调研', group: 'medical', permission: 'competitor:read' },
  { path: '/safety', label: '药物警戒', group: 'medical', permission: 'safety:read' },
  // 研发与实验室：入口暂隐，路由与 API 保留
  { path: '/projects', label: '研发项目', group: 'research', hidden: true },
  { path: '/experiments', label: '实验记录', group: 'research', hidden: true },
  { path: '/compounds', label: '化合物与样品', group: 'research', hidden: true },
  { path: '/lims', label: '实验室信息', group: 'research', hidden: true },
  { path: '/inventory', label: '物料与设备', group: 'research', hidden: true },
  { path: '/quality', label: '质量管理', group: 'compliance' },
  { path: '/governance', label: '语义治理', group: 'compliance', permission: 'study:read' },
  { path: '/regulatory', label: '法规申报', group: 'compliance' },
] as const;

type NavigationContext = { label: string; activePath: string; parent?: { path: string; label: string } };

export function getNavigationContext(pathname: string): NavigationContext {
  const extraRoutes = [
    { path: '/settings', label: '设置' }, { path: '/search', label: '全局搜索' },
  ];
  if (pathname.startsWith('/notebook/')) {
    return { label: pathname.endsWith('/handover') ? '项目交接' : '笔记本详情', activePath: '/notebooks', parent: { path: '/notebooks', label: '知识库' } };
  }
  const route = [...navigationItems, ...extraRoutes].find(item => pathname === item.path || pathname.startsWith(`${item.path}/`));
  if (!route) return { label: '工作台', activePath: '/dashboard' };
  const detailLabels: Record<string, string> = {
    '/safety/icsr': 'ICSR 病例管理', '/safety/signals': '安全信号',
    '/competitor/analysis': '靶点分析', '/regulatory/triage': '三分流工作台',
  };
  return pathname === route.path
    ? { label: route.label, activePath: route.path }
    : { label: detailLabels[pathname] || '详情', activePath: route.path, parent: route };
}

export function getUserPermissions(): string[] | undefined {
  try {
    const permissions: unknown = JSON.parse(localStorage.getItem('user') || 'null')?.permissions;
    if (Array.isArray(permissions)) return permissions.filter((permission): permission is string => typeof permission === 'string');
  } catch {
    return undefined;
  }
}

export function isNavigationItemVisible(
  item: (typeof navigationItems)[number],
  permissions?: string[],
): boolean {
  if ('hidden' in item && item.hidden) return false;
  if (!('permission' in item) || !item.permission || !permissions) return true;
  return permissions.includes(item.permission);
}
