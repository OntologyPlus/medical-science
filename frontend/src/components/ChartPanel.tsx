import { Skeleton } from 'antd';
import type { EChartsOption } from 'echarts';
import ReactECharts from '../lib/charts';
import { useChartTheme } from '../hooks/useChartTheme';
import EmptyState from './EmptyState';

export default function ChartPanel({ option, loading, label }: { option?: EChartsOption; loading?: boolean; label: string }) {
  const { themed } = useChartTheme();
  if (loading) return <Skeleton active paragraph={{ rows: 6 }} />;
  if (!option) return <EmptyState description="暂无图表数据" />;
  return <div role="img" aria-label={label}><ReactECharts option={themed(option)} /></div>;
}
