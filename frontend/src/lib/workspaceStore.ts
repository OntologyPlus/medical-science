import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import type { Layout } from 'react-resizable-panels';

interface WorkspaceState {
  collapsed: boolean;
  setCollapsed: (value: boolean) => void;
  layouts: Record<string, Layout>;
  saveLayout: (id: string, layout: Layout) => void;
  recent: string[];
  visit: (path: string) => void;
}

export const useWorkspace = create<WorkspaceState>()(persist(
  set => ({
    collapsed: false,
    setCollapsed: collapsed => set({ collapsed }),
    layouts: {},
    saveLayout: (id, layout) => set(state => ({ layouts: { ...state.layouts, [id]: layout } })),
    recent: [],
    visit: path => set(state => ({ recent: [path, ...state.recent.filter(item => item !== path)].slice(0, 6) })),
  }),
  { name: 'aikg-workspace' },
));

export const useCommand = create<{ open: boolean; setOpen: (open: boolean) => void }>(
  set => ({ open: false, setOpen: open => set({ open }) }),
);
