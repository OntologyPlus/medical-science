import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { Alert, Button, Card, Space, Statistic, Table, Tag } from 'antd';
import PageHeader from '../components/PageHeader';
import ChartPanel from '../components/ChartPanel';
import StatusBadge from '../components/StatusBadge';
import { getPVDashboard, listICSR, type ICSRCase } from '../api/pharmacovigilance';
import { useChartTheme } from '../hooks/useChartTheme';

const seriousnessLabels: Record<string, string> = { non_serious: '非严重', serious: '严重' };

export default function PVDashboard() {
  const dashboard = useQuery({ queryKey: ['safety', 'dashboard'], queryFn: () => getPVDashboard() });
  const recent = useQuery({ queryKey: ['safety', 'recent-icsr'], queryFn: () => listICSR({ page: 1, page_size: 10 }) });
  const { colors } = useChartTheme();
  const summary = dashboard.data;
  const severity = Object.entries(summary?.icsr_by_seriousness ?? {}).map(([key, value]) => ({
    name: seriousnessLabels[key] ?? key, value, itemStyle: { color: key === 'serious' ? colors.error : colors.primary },
  }));
  const trend = summary?.icsr_trend ?? [];

  return <div className="aikg-page-inner">
    <PageHeader title="药物警戒" actions={<Space><Link to="/safety/icsr?create=1"><Button type="primary">新建 ICSR</Button></Link>
      <Link to="/safety/signals"><Button>安全信号</Button></Link></Space>} />
    {(dashboard.isError || recent.isError) && <Alert className="mb-3" showIcon type="error" message="部分药物警戒数据加载失败" />}
    <section className="aikg-dashboard-metrics">
      {[
        { title: 'ICSR 病例', value: summary?.total_icsr, to: '/safety/icsr' },
        { title: '未关闭 ICSR', value: summary?.open_icsr, to: '/safety/icsr' },
        { title: 'SUSAR 病例', value: summary?.susar_count, to: '/safety/icsr?susar=1' },
        { title: '活跃安全信号', value: summary?.active_signals, to: '/safety/signals' },
      ].map(stat => <Link key={stat.title} to={stat.to} className="aikg-dashboard-metric"><Statistic title={stat.title} value={stat.value ?? '—'} /></Link>)}
    </section>
    <section className="aikg-dashboard-data mb-4">
      <Card title="ICSR 按月趋势"><ChartPanel label="每月报告病例数" loading={dashboard.isPending} option={trend.length ? {
        tooltip: { trigger: 'axis' },
        grid: { left: 38, right: 16, top: 16, bottom: 36 },
        xAxis: { type: 'category', data: trend.map(row => row.month) },
        yAxis: { type: 'value', minInterval: 1 },
        series: [{ name: '病例', type: 'line', data: trend.map(row => row.count), smooth: true }],
      } : undefined} /></Card>
      <Card title="ICSR 严重性分布"><ChartPanel label="严重和非严重病例的分布" loading={dashboard.isPending} option={severity.some(row => row.value) ? {
        tooltip: { trigger: 'item' },
        legend: { bottom: 0 },
        series: [{ type: 'pie', radius: ['48%', '70%'], data: severity }],
      } : undefined} /></Card>
    </section>
    <Card title="近期病例">
      <Table<ICSRCase> sticky className="aikg-clinical-table" loading={recent.isPending} rowKey="id" size="small" pagination={false}
        dataSource={recent.data ?? []} scroll={{ x: 'max-content' }} columns={[
          { title: '病例编号', dataIndex: 'case_number', render: (value: string, row) => <Link to={`/safety/icsr?case=${row.id}`}>{value}</Link> },
          { title: '药品', dataIndex: 'drug_name' },
          { title: '严重性', dataIndex: 'seriousness', render: (value: string) => <Tag color={value === 'serious' ? 'red' : 'blue'}>{seriousnessLabels[value] ?? value}</Tag> },
          { title: 'SUSAR', dataIndex: 'is_susar', render: (value: boolean) => value ? <Tag color="red">SUSAR</Tag> : '—' },
          { title: '审阅状态', dataIndex: 'status', render: (value: string) => <StatusBadge status={value} /> },
          { title: '创建日期', dataIndex: 'created_at', render: (value?: string) => value?.slice(0, 10) ?? '—' },
        ]} />
    </Card>
  </div>;
}
