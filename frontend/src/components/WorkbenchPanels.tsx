import { useEffect, useRef, type ReactNode } from 'react';
import { Button, Segmented, Tooltip } from 'antd';
import { Group, Panel, Separator, type PanelImperativeHandle } from 'react-resizable-panels';
import { useBreakpoint } from '../hooks/useBreakpoint';
import { useWorkspace } from '../lib/workspaceStore';

export type WorkbenchPane = 'sources' | 'main' | 'inspector';

interface WorkbenchPanelsProps {
  id: string;
  active: WorkbenchPane;
  onChange: (pane: WorkbenchPane) => void;
  sources: ReactNode;
  main: ReactNode;
  inspector: ReactNode;
  labels: Record<WorkbenchPane, string>;
}

export default function WorkbenchPanels({ id, active, onChange, sources, main, inspector, labels }: WorkbenchPanelsProps) {
  const { breakpoint } = useBreakpoint();
  const compact = breakpoint !== 'xl' && breakpoint !== 'xxl';
  const layout = useWorkspace(state => state.layouts[id]);
  const saveLayout = useWorkspace(state => state.saveLayout);
  const left = useRef<PanelImperativeHandle>(null);
  const right = useRef<PanelImperativeHandle>(null);
  const contents = { sources, main, inspector };
  const panes: WorkbenchPane[] = ['sources', 'main', 'inspector'];

  useEffect(() => {
    if (active === 'sources') left.current?.expand();
    if (active === 'inspector') right.current?.expand();
  }, [active]);

  useEffect(() => {
    const handleShortcut = (event: KeyboardEvent) => {
      if (!event.altKey || !event.shiftKey || event.metaKey || event.ctrlKey) return;
      const pane = { Digit1: 'sources', Digit2: 'main', Digit3: 'inspector' }[event.code] as WorkbenchPane | undefined;
      if (!pane) return;
      event.preventDefault();
      onChange(pane);
      if (pane === 'sources') left.current?.expand();
      if (pane === 'inspector') right.current?.expand();
      requestAnimationFrame(() => document.getElementById(`${id}-${pane}`)?.focus());
    };
    window.addEventListener('keydown', handleShortcut);
    return () => window.removeEventListener('keydown', handleShortcut);
  }, [id, onChange]);

  function panel(pane: WorkbenchPane) {
    return <section id={`${id}-${pane}`} tabIndex={-1} aria-label={labels[pane]} className="aikg-resizable-region">{contents[pane]}</section>;
  }

  return <div className="aikg-resizable-workbench">
    <div className="aikg-resizable-toolbar">
      {compact ? <Segmented block aria-label="切换工作台面板" value={active} onChange={onChange}
        options={panes.map(value => ({ value, label: labels[value] }))} /> :
        (['sources', 'inspector'] as const).map((pane, index) => {
          return <Tooltip key={pane} title={`Alt+Shift+${index === 0 ? 1 : 3}`}>
            <Button type="text" size="small" aria-controls={`${id}-${pane}`} onClick={() => {
              const ref = pane === 'sources' ? left : right;
              if (ref.current?.isCollapsed()) {
                ref.current.expand();
                onChange(pane);
              } else {
                ref.current?.collapse();
                if (active === pane) onChange('main');
              }
            }}>{labels[pane]}</Button>
          </Tooltip>;
        })}
    </div>
    {compact ? <div className="aikg-resizable-compact">
      {panes.map(pane => <div key={pane} hidden={active !== pane}>{panel(pane)}</div>)}
    </div> : <Group className="aikg-resizable-group" defaultLayout={layout}
      onLayoutChanged={sizes => {
        saveLayout(id, sizes);
        if (active !== 'main' && sizes[active] === 0) onChange('main');
      }}>
      <Panel id="sources" panelRef={left} defaultSize="24%" minSize="15%" maxSize="36%" collapsible>{panel('sources')}</Panel>
      <Separator className="aikg-resize-handle" aria-label={`调整${labels.sources}宽度`} />
      <Panel id="main" defaultSize="45%" minSize="30%">{panel('main')}</Panel>
      <Separator className="aikg-resize-handle" aria-label={`调整${labels.inspector}宽度`} />
      <Panel id="inspector" panelRef={right} defaultSize="31%" minSize="19%" maxSize="53%" collapsible>{panel('inspector')}</Panel>
    </Group>}
  </div>;
}
