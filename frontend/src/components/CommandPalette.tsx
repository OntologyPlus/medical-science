import { useEffect, useId, useRef, useState } from 'react';
import { SearchOutlined } from '@ant-design/icons';
import { Input, Modal, type InputRef } from 'antd';
import { useNavigate } from 'react-router-dom';
import { useWorkspaceSearch } from '../hooks/useWorkspaceSearch';
import { getNavigationContext, getUserPermissions, isNavigationItemVisible, navigationItems } from '../lib/navigation';
import { useCommand, useWorkspace } from '../lib/workspaceStore';
import { useTheme } from '../theme/themeContext';

const shortcuts = [
  { path: '/safety/icsr', label: 'ICSR 病例', permission: 'safety:read' },
  { path: '/safety/signals', label: '安全信号', permission: 'safety:read' },
  { path: '/competitor/analysis', label: '靶点分析', permission: 'competitor:read' },
  { path: '/regulatory/triage', label: '三分流工作台' },
  { path: '/settings', label: '设置' },
];

export default function CommandPalette() {
  const { open, setOpen } = useCommand();
  useEffect(() => {
    const shortcut = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault();
        setOpen(!open);
      }
    };
    window.addEventListener('keydown', shortcut);
    return () => window.removeEventListener('keydown', shortcut);
  }, [open, setOpen]);

  return <Modal open={open} footer={null} title="全局命令面板" onCancel={() => setOpen(false)} destroyOnHidden width={640}>
    {open && <CommandList close={() => setOpen(false)} />}
  </Modal>;
}

function CommandList({ close }: { close: () => void }) {
  const [input, setInput] = useState('');
  const [query, setQuery] = useState('');
  const [activeKey, setActiveKey] = useState<string>();
  const listId = useId();
  const inputRef = useRef<InputRef>(null);
  const navigate = useNavigate();
  const { toggleTheme } = useTheme();
  const recent = useWorkspace(state => state.recent);
  const permissions = getUserPermissions();
  const term = input.trim().toLowerCase();

  useEffect(() => { inputRef.current?.focus(); }, []);
  useEffect(() => {
    const timer = window.setTimeout(() => setQuery(input.trim()), 230);
    return () => window.clearTimeout(timer);
  }, [input]);

  const currentQuery = query === input.trim() ? query : '';
  const results = useWorkspaceSearch(currentQuery);
  const go = (path: string) => { close(); navigate(path); };
  const commands = [
    { key: 'new-task', title: '创建 AI 任务', category: '操作', run: () => go('/agents?create=1') },
    { key: 'theme', title: '切换深浅色', category: '操作', run: () => { toggleTheme(); close(); } },
    ...(!term ? recent.filter(path => {
      const item = navigationItems.find(entry => entry.path === getNavigationContext(path).activePath);
      return !item || isNavigationItemVisible(item, permissions);
    }).map(path => ({
      key: `recent-${path}`, title: getNavigationContext(path).label, category: '最近访问', run: () => go(path),
    })) : []),
    ...[...navigationItems.filter(item => isNavigationItemVisible(item, permissions)), ...shortcuts.filter(item => !item.permission || !permissions || permissions.includes(item.permission))]
      .map(item => ({ key: item.path, title: item.label, category: '导航', run: () => go(item.path) })),
  ].filter(item => `${item.title} ${item.key}`.toLowerCase().includes(term));
  const hits = currentQuery ? results.hits : [];
  const options = [
    ...commands.map(item => ({ ...item, description: undefined })),
    ...hits.map(hit => ({ ...hit, run: () => go(hit.path) })),
  ];
  const focused = options.findIndex(option => option.key === activeKey);
  const index = options.length ? Math.max(focused, 0) : -1;

  return <>
    <Input ref={inputRef} role="combobox" aria-label="搜索或输入命令" aria-expanded aria-controls={listId}
      aria-activedescendant={index >= 0 ? `${listId}-${index}` : undefined} prefix={<SearchOutlined />}
      value={input} maxLength={100} placeholder="搜索资料、研究、化合物、病例或操作"
      onChange={event => { setInput(event.target.value); setActiveKey(undefined); }}
      onKeyDown={event => {
        if (event.nativeEvent.isComposing) return;
        if (event.key === 'Enter') { event.preventDefault(); options[index]?.run(); }
        if ((event.key === 'ArrowDown' || event.key === 'ArrowUp') && options.length) {
          event.preventDefault();
          const next = (index + (event.key === 'ArrowDown' ? 1 : -1) + options.length) % options.length;
          setActiveKey(options[next].key);
          document.getElementById(`${listId}-${next}`)?.scrollIntoView({ block: 'nearest' });
        }
      }} />
    <div id={listId} role="listbox" aria-label="命令与搜索结果" className="aikg-command-results">
      {options.map((option, i) => <div key={option.key} id={`${listId}-${i}`} role="option"
        aria-selected={i === index} onMouseMove={() => setActiveKey(option.key)} onMouseDown={event => event.preventDefault()}
        onClick={option.run}>
        <span><strong>{option.title}</strong>{option.description && <small>{option.description}</small>}</span>
        <span className="aikg-command-category">{option.category}</span>
      </div>)}
    </div>
    {term && <p role="status" className="aikg-command-status">
      {query !== input.trim() || results.isFetching ? '搜索中…' : results.incomplete ? '部分模块暂时无法搜索' : options.length === 0 ? '未找到匹配结果' : `${options.length} 项结果`}
    </p>}
  </>;
}
