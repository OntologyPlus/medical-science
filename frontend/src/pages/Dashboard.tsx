import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { Alert, Button, Card, List, Segmented, Skeleton, Statistic } from 'antd';
import { SearchOutlined } from '@ant-design/icons';
import type { EChartsOption } from 'echarts';
import PageHeader from '../components/PageHeader';
import ChartPanel from '../components/ChartPanel';
import { useCommand } from '../lib/workspaceStore';
import { formatRelativeTime } from '../lib/format';
import * as api from '../api/dashboard';
import { agentRunsQuery } from '../api/agent';
import { getUserPermissions } from '../lib/navigation';

export default function Dashboard() {
  const [days, setDays] = useState(7);
  const setSearchOpen = useCommand(state => state.setOpen);
  const permissions = getUserPermissions();
  const queryQueue = useQuery({ queryKey: ['dashboard', 'work-queue'], queryFn: api.getWorkQueue });
  const queryStats = useQuery({ queryKey: ['dashboard', 'stats'], queryFn: api.getStats });
  const queryActivities = useQuery({ queryKey: ['dashboard', 'activities'], queryFn: api.getActivities });
  const queryTrend = useQuery({ queryKey: ['dashboard', 'trend', days], queryFn: () => api.getTrend(days) });
  const queryRuns = useQuery(agentRunsQuery);
  const canSeeSafety = !permissions || permissions.includes('safety:read');
  const canSeeWriting = !permissions || permissions.includes('writing:read');
  const canSeeStudy = !permissions || permissions.includes('study:read');
  const points = queryTrend.data ?? [];
  const trend: EChartsOption | undefined = points.some(point => point.studies || point.documents) ? {
    tooltip: { trigger: 'axis' },
    legend: { top: 0 },
    grid: { left: 40, right: 16, top: 40, bottom: 32 },
    xAxis: { type: 'category', data: points.map(point => point.date.slice(5)) },
    yAxis: { type: 'value', minInterval: 1 },
    series: [
      { type: 'line', name: '新增研究', data: points.map(point => point.studies), smooth: true, showSymbol: false },
      { type: 'line', name: '新增资料', data: points.map(point => point.documents), smooth: true, showSymbol: false },
    ],
  } : undefined;
  const queue = queryQueue.data;
  const medical = queue?.medical;
  const firstStudy = medical?.recent_studies?.[0]?.id;
  const metrics = [
    ...(canSeeStudy ? [
      { label: '待审 AE/SAE', value: medical?.pending_ae_review_count, to: firstStudy ? `/studies/${firstStudy}` : '/studies', loading: queryQueue.isPending },
      { label: '新增/变更 AE', value: medical?.changed_ae_count, to: firstStudy ? `/studies/${firstStudy}` : '/studies', loading: queryQueue.isPending },
      { label: '新增 SAE', value: medical?.new_sae_count, to: firstStudy ? `/studies/${firstStudy}` : '/studies', loading: queryQueue.isPending },
      { label: '未关闭 Query', value: medical?.open_query_count, to: firstStudy ? `/studies/${firstStudy}` : '/studies', loading: queryQueue.isPending },
    ] : []),
    { label: '待复核 AI 任务', value: queryRuns.data?.filter(run => run.status === 'WAITING_REVIEW').length, to: '/agents?status=WAITING_REVIEW', loading: queryRuns.isPending },
    ...(canSeeSafety ? [{ label: '活跃高风险安全信号', value: queue?.high_risk_count, to: '/safety/signals?priority=risk', loading: queryQueue.isPending }] : []),
    ...(canSeeWriting ? [{ label: '近 30 天方案和 CSR 草稿', value: queue?.recent_draft_count, to: '/writing', loading: queryQueue.isPending }] : []),
  ];

  return <div className="aikg-page-inner">
    <PageHeader title="临床工作台" actions={<Button icon={<SearchOutlined />} onClick={() => setSearchOpen(true)}>检索工作空间</Button>} />
    {(queryQueue.isError || queryRuns.isError) && <Alert className="mb-3" type="warning" message="部分待办指标暂时无法读取" />}
    <section className="aikg-dashboard-metrics" aria-label="临床工作待办">
      {metrics.map(metric => <Link className="aikg-dashboard-metric" key={`${metric.label}-${metric.to}`} to={metric.to}>
        {metric.loading ? <Skeleton active title={false} paragraph={{ rows: 2 }} /> :
          <Statistic title={metric.label} value={metric.value ?? '—'} />}
      </Link>)}
    </section>
    <section className="aikg-dashboard-data">
      <Card title="近期研究（进入 AE 审阅）">
        <List loading={queryQueue.isPending} dataSource={medical?.recent_studies || []} rowKey="id"
          locale={{ emptyText: '暂无研究' }}
          renderItem={item => <List.Item><Link to={`/studies/${item.id}`}>{item.name}</Link></List.Item>} />
      </Card>
      <Card title="研究与资料趋势" extra={<Segmented<number> size="small" aria-label="趋势时间窗口" value={days}
        options={[{ label: '7 天', value: 7 }, { label: '30 天', value: 30 }, { label: '90 天', value: 90 }]} onChange={setDays} />}>
        {queryTrend.isError ? <Alert type="error" message="无法读取趋势" /> :
          <ChartPanel option={trend} loading={queryTrend.isPending} label="每日新增研究与资料" />}
      </Card>
      <Card title="近期研究活动">
        {queryActivities.isError ? <Alert type="error" message="无法读取近期研究" /> :
          <List loading={queryActivities.isPending} dataSource={queryActivities.data} rowKey="id" locale={{ emptyText: '暂无研究活动' }}
            renderItem={item => <List.Item><Link to={`/studies/${item.id}`}>{item.description}</Link>
              {item.timestamp && <small className="text-muted">{formatRelativeTime(item.timestamp)}</small>}</List.Item>} />}
      </Card>
      {canSeeWriting && <Card title="近期撰写草稿">
        <List loading={queryQueue.isPending} dataSource={queue?.drafts} rowKey={draft => `${draft.kind}-${draft.id}`}
          locale={{ emptyText: '近 30 天暂无草稿' }} renderItem={draft => <List.Item>
            <Link to={`/writing?section=${draft.kind}&notebook=${draft.notebook_id}&draft=${draft.id}`}>{draft.title}</Link>
            <small className="text-muted">{formatRelativeTime(draft.created_at)}</small>
          </List.Item>} />
      </Card>}
      <Card title="工作空间数据">
        <div className="aikg-dashboard-overview">
          <Link to="/notebooks"><Statistic title="知识库" value={queryStats.data?.notebooks ?? '—'} /></Link>
          <Link to="/notebooks"><Statistic title="资料" value={queryStats.data?.documents ?? '—'} /></Link>
          {canSeeStudy &&
            <Link to="/studies"><Statistic title="研究" value={queryStats.data?.studies ?? '—'} /></Link>}
        </div>
      </Card>
    </section>
  </div>;
}
