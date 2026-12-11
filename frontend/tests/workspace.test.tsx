// @vitest-environment jsdom

import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { App } from 'antd';
import { MemoryRouter, useLocation } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';

const createMemoryStorage = vi.hoisted(() => {
  const fn = (): Storage => {
    const store = new Map<string, string>();
    return {
      get length() { return store.size; },
      clear: () => store.clear(),
      getItem: key => store.get(key) ?? null,
      key: index => Array.from(store.keys())[index] ?? null,
      removeItem: key => { store.delete(key); },
      setItem: (key, value) => { store.set(key, value); },
    };
  };
  if (typeof window !== 'undefined' && !window.localStorage) {
    Object.defineProperty(window, 'localStorage', { value: fn(), configurable: true, writable: true });
  }
  return fn;
});

import CommandPalette from '../src/components/CommandPalette';
import ChatPanel from '../src/components/ChatPanel';
import StatusBadge from '../src/components/StatusBadge';
import { useCommand, useWorkspace } from '../src/lib/workspaceStore';
import { isExecuting } from '../src/api/agent';

vi.mock('../src/theme/themeContext', () => ({ useTheme: () => ({ toggleTheme: vi.fn() }) }));
vi.mock('../src/hooks/useWorkspaceSearch', () => ({ useWorkspaceSearch: () => ({ hits: [], incomplete: false, isFetching: false }) }));

beforeEach(() => {
  vi.stubGlobal('localStorage', createMemoryStorage());
  vi.stubGlobal('matchMedia', vi.fn(() => ({ matches: false, addListener: vi.fn(), removeListener: vi.fn() })));
  vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} });
  Element.prototype.scrollIntoView = vi.fn();
  useWorkspace.setState({ recent: [] });
  useCommand.setState({ open: false });
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test('Ctrl+K opens command search and Enter follows a keyboard-selected route', async () => {
  const client = new QueryClient();
  function Path() { return <output>{useLocation().pathname}</output>; }
  render(<QueryClientProvider client={client}><MemoryRouter><CommandPalette /><Path /></MemoryRouter></QueryClientProvider>);
  fireEvent.keyDown(window, { key: 'k', ctrlKey: true });
  const search = await screen.findByRole('combobox', { name: '搜索或输入命令' });
  await userEvent.type(search, '研发项目');
  expect(screen.getByRole('option', { name: /研发项目/ }).getAttribute('aria-selected')).toBe('true');
  fireEvent.keyDown(search, { key: 'Enter' });
  expect(screen.getByText('/projects')).toBeTruthy();
});

test('a Markdown reply renders GFM, math and a clickable source while preserving code', async () => {
  const onViewDocument = vi.fn();
  render(<App><ChatPanel sessions={[]} currentSession={null} streaming={false} loading={false}
    onViewDocument={onViewDocument} onSelectSession={vi.fn()} onCreateSession={vi.fn()} onSendMessage={vi.fn()} onStop={vi.fn()}
    messages={[{
      id: 1, role: 'assistant', created_at: '', content: '## 结论\n\n依据 [citation:7]，见 `[citation:7]`。\n\n| 药物 | 指标 |\n| --- | --- |\n| A | 7 |\n\n公式 $x^2$。',
      sources: [{ chunk_id: 7, chunk_index: 2, document_id: 9, page_number: 3, document_name: '研究方案', content: '原文证据' }],
    }]} /></App>);
  expect(screen.getByRole('heading', { name: '结论' })).toBeTruthy();
  expect(screen.getByRole('table')).toBeTruthy();
  expect(screen.getByText('[citation:7]').tagName).toBe('CODE');
  expect(document.querySelector('.katex')).toBeTruthy();
  await userEvent.click(screen.getByRole('button', { name: '[7]' }));
  expect(onViewDocument).toHaveBeenCalledWith({ documentId: 9, page: 3, chunkIndex: 2 });
});

test('review status is localized and only queued or running tasks keep polling', () => {
  render(<StatusBadge status="WAITING_REVIEW" />);
  expect(screen.getByText('待复核')).toBeTruthy();
  expect(['QUEUED', 'RUNNING', 'WAITING_REVIEW', 'SUCCEEDED', 'FAILED'].map(status => isExecuting({ status })))
    .toEqual([true, true, false, false, false]);
});

test('inline citation falls back to chunk_index when chunk_id is omitted', async () => {
  const onViewDocument = vi.fn();
  render(<App><ChatPanel sessions={[]} currentSession={null} streaming={false} loading={false}
    onViewDocument={onViewDocument} onSelectSession={vi.fn()} onCreateSession={vi.fn()} onSendMessage={vi.fn()} onStop={vi.fn()}
    messages={[{
      id: 2, role: 'assistant', created_at: '', content: '参考 [citation:4]。',
      sources: [{ chunk_index: 4, document_id: 12, page_number: 8, document_name: '临床综述', content: '摘要片段' }],
    }]} /></App>);
  await userEvent.click(screen.getByRole('button', { name: '[4]' }));
  expect(onViewDocument).toHaveBeenCalledWith({ documentId: 12, page: 8, chunkIndex: 4 });
});
