import { Button, Checkbox, Popover, Segmented } from 'antd';
import { SettingOutlined } from '@ant-design/icons';
import { create } from 'zustand';
import { persist } from 'zustand/middleware';

type Density = 'small' | 'middle';
type Preferences = { density: Density; hidden: string[] };
const defaults: Preferences = { density: 'small', hidden: [] };

const useTablePreferences = create<{
  tables: Record<string, Preferences>;
  update: (id: string, value: Preferences) => void;
}>()(persist(
  set => ({
    tables: {},
    update: (id, value) => set(state => ({ tables: { ...state.tables, [id]: value } })),
  }),
  { name: 'aikg-table-preferences' },
));

export function useClinicalTable(id: string, columns: [string, string][]) {
  const current = useTablePreferences(state => state.tables[id] ?? defaults);
  const update = useTablePreferences(state => state.update);
  const isVisible = (key: string) => !current.hidden.includes(key);
  const visibleCount = columns.filter(([key]) => isVisible(key)).length;
  return {
    tableProps: { size: current.density, className: 'aikg-clinical-table', isVisible },
    preferences: <div className="aikg-table-controls">
      <Segmented<Density> size="small" aria-label="表格密度" value={current.density}
        options={[{ label: '紧凑', value: 'small' }, { label: '标准', value: 'middle' }]}
        onChange={density => update(id, { ...current, density })} />
      <Popover title="显示列" trigger="click" content={
        <div className="aikg-column-picker">
          {columns.map(([key, label]) => <Checkbox key={key} checked={isVisible(key)}
            disabled={isVisible(key) && visibleCount === 1}
            onChange={event => update(id, {
              ...current, hidden: event.target.checked ? current.hidden.filter(item => item !== key) : [...current.hidden, key],
            })}>{label}</Checkbox>)}
        </div>
      }><Button icon={<SettingOutlined />} size="small">显示列</Button></Popover>
    </div>,
  };
}
