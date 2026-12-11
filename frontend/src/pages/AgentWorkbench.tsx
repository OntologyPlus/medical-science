import PageHeader from '../components/PageHeader';
import { useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import AgentRunDetail, { type ReviewInput } from '../components/AgentRunDetail';
import { agentDate } from '../lib/format';
import EmptyState from '../components/EmptyState';
import StatusBadge from '../components/StatusBadge';
import { agentRunsQuery, fetchAgentData, isExecuting, type AgentKind as Kind, type AgentRun as Run, type AgentScope as Scope } from '../api/agent';
import { Alert, App, Button, Card, Col, Form, Input, InputNumber, List, Modal, Row, Select, Space, Statistic, Table, Tabs, Tag } from 'antd';
import { apiClient } from '../api/client';

type SourceDocument = { id: number; filename: string; classification: string; approved_for_ai: boolean; study_id?: number };
type Schedule = { id: number; kind: Kind; scope_id: number; interval_hours: number; next_due: string; enabled: boolean };
type Rule = { id: number; version: string; active: boolean; author_id: number };
const labels: Record<Kind, string> = { knowledge: '医学知识问答', competitor: '竞品变化报告', monitoring: '医学监察影子运行', csr: 'CSR 章节草稿' };

export default function AgentWorkbench() {
  const { message: api } = App.useApp();
  const queryClient = useQueryClient();
  const [params, setParams] = useSearchParams();
  const pendingSubmission = useRef<{ key: string; payload: string }>(undefined);
  const [intervalHours, setIntervalHours] = useState(168);
  const statusFilter = params.get('status') ?? undefined;
  const setStatusFilter = (status?: string) => setParams(previous => {
    const next = new URLSearchParams(previous);
    if (status) next.set('status', status);
    else next.delete('status');
    return next;
  }, { replace: true });
  const selectedId = params.get('run');
  const [kind, setKind] = useState<Kind>('knowledge');
  const [busy, setBusy] = useState(false);
  const [book, setBook] = useState<number>();
  const [study, setStudy] = useState<number>();
  const [tflNumber, setTflNumber] = useState<number>();
  const [classification, setClassification] = useState<SourceDocument>();
  const [taskForm] = Form.useForm();
  const [sourceForm] = Form.useForm();
  const [ruleForm] = Form.useForm();
  const user = (() => { try { return JSON.parse(localStorage.getItem('user') || '{}') as { id?: number; permissions?: string[] }; } catch { return {}; } })();
  const canReview = user.permissions?.some(permission => ['writing:approve', 'safety:approve'].includes(permission));

  const runsQuery = useQuery({
    ...agentRunsQuery,
    refetchInterval: query => query.state.data?.some(isExecuting) ? 5000 : false,
  });
  const runs = runsQuery.data ?? [];
  const selectedStatus = runs.find(run => run.id === selectedId)?.status;
  const detail = useQuery({
    queryKey: ['agent', 'detail', selectedId],
    queryFn: () => fetchAgentData<Run>(`runs/${selectedId}`),
    enabled: selectedId != null,
    refetchInterval: query => {
      const run = query.state.data;
      return isExecuting(run) || (selectedStatus && run?.status !== selectedStatus) ? 5000 : false;
    },
  });
  const { data: scopes = { notebooks: [], studies: [] } } = useQuery({
    queryKey: ['agent', 'scopes'], queryFn: () => fetchAgentData<{ notebooks: Scope[]; studies: Scope[] }>('scopes'),
  });
  const { data: schedules = [], refetch: loadSchedules } = useQuery({
    queryKey: ['agent', 'schedules'], queryFn: () => fetchAgentData<Schedule[]>('schedules'),
  });
  const { data: metrics } = useQuery({
    queryKey: ['agent', 'metrics'],
    queryFn: () => fetchAgentData<Record<'calls' | 'input_tokens' | 'output_tokens' | 'failed_calls' | 'priced_calls' | 'cost', number>>('metrics'),
  });
  const { data: docs = [], refetch: loadDocs } = useQuery({
    queryKey: ['agent', 'documents', book],
    queryFn: () => fetchAgentData<SourceDocument[]>('documents', { notebook_id: book! }),
    enabled: book != null,
  });
  const { data: rules = [], refetch: loadRules } = useQuery({
    queryKey: ['agent', 'rules', study],
    queryFn: () => fetchAgentData<Rule[]>(`studies/${study}/rules`),
    enabled: study != null,
  });

  const showRun = (id: string) => setParams(statusFilter ? { run: id, status: statusFilter } : { run: id });
  const refreshRun = async (id: string) => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ['agent', 'detail', id] }),
      queryClient.invalidateQueries({ queryKey: agentRunsQuery.queryKey }),
      queryClient.invalidateQueries({ queryKey: ['agent', 'metrics'] }),
    ]);
  };
  const cancelRun = async (run: Run) => {
    try { await apiClient.post(`/api/agent/runs/${run.id}/cancel`); await refreshRun(run.id); }
    catch { void api.error('取消任务失败'); }
  };
  const reviewRun = async (run: Run, review: ReviewInput) => {
    try {
      await apiClient.post(`/api/agent/runs/${run.id}/review`, { ...review, expected_output_hash: run.output?.output_hash });
      await refreshRun(run.id);
      void api.success('已记录独立复核');
      return true;
    } catch {
      void api.error('无法签批，请检查权限和任务最新状态');
      await refreshRun(run.id);
      return false;
    }
  };
  const submit = async (recurring = false) => {
    const value = await taskForm.validateFields().catch(() => undefined);
    if (!value) return;
    setBusy(true);
    try {
      const body = { kind, scope_id: value.scope_id, question: value.question || '', nct_ids: (value.nct_ids || '').split(/[\s,，]+/).filter(Boolean), tfl_id: value.tfl_id || null };
      if (recurring) {
        await apiClient.post('/api/agent/schedules', { ...body, interval_hours: intervalHours, next_due: new Date().toISOString() });
        await loadSchedules(); setParams({}); void api.success('周期任务已启用，可在下方停用');
      } else {
        const payload = JSON.stringify(body);
        if (!pendingSubmission.current || pendingSubmission.current.payload !== payload) {
          pendingSubmission.current = { key: crypto.randomUUID(), payload };
        }
        const result = await apiClient.post('/api/agent/runs', body, { headers: { 'Idempotency-Key': pendingSubmission.current.key } });
        pendingSubmission.current = undefined;
        showRun(result.data.id); await refreshRun(result.data.id); void api.success('任务已提交，可离开页面稍后查看');
      }
    } catch { void api.error('提交失败，请检查权限、资料批准状态与研究规则'); } finally { setBusy(false); }
  };
  const tabs = [
    { key: 'tasks', label: '任务与复核', children: <>
      <Alert type="info" showIcon message="任务在后台执行。医学监察结果和生成草稿均须独立复核后交付。" className="mb-4!" />
      <div className="aikg-agent-grid">
        <div className="min-w-0 grid gap-3">
          <Card title="任务队列" extra={<Button size="small" onClick={() => void runsQuery.refetch()}>刷新</Button>}>
            <Select className="mb-2 w-full" aria-label="按状态筛选任务" allowClear placeholder="全部状态" value={statusFilter} onChange={setStatusFilter}
              options={['QUEUED', 'RUNNING', 'WAITING_REVIEW', 'SUCCEEDED', 'FAILED', 'REJECTED', 'CANCELLED'].map(status => ({ value: status, label: <StatusBadge status={status} /> }))} />
            <List loading={runsQuery.isPending} dataSource={runs.filter(run => !statusFilter || run.status === statusFilter)}
              rowKey="id" pagination={runs.length > 8 ? { pageSize: 8, size: 'small' } : false}
              locale={{ emptyText: <EmptyState description="暂无匹配任务" /> }}
              renderItem={run => <List.Item className="aikg-agent-queue-item">
                <button type="button" aria-current={selectedId === run.id} onClick={() => showRun(run.id)}>
                  <span><strong>{labels[run.kind]}</strong><small>{agentDate(run.created_at)}</small></span>
                  <StatusBadge status={run.status} />
                </button>
              </List.Item>} />
          </Card>
        </div>
        <AgentRunDetail key={selectedId ?? 'none'} run={detail.data} title={detail.data && labels[detail.data.kind]}
          loading={selectedId != null && detail.isPending} failed={detail.isError} onRefresh={() => void detail.refetch()}
          userId={user.id} canReview={!!detail.data && !!user.permissions?.includes(detail.data.kind === 'monitoring' ? 'safety:approve' : 'writing:approve')}
          onCancel={cancelRun} onReview={reviewRun} />
      </div>
    </> },
    { key: 'schedules', label: '周期任务', children: <Card title="周期任务管理"><Table<Schedule> rowKey="id" dataSource={schedules} columns={[
      { title: '场景', dataIndex: 'kind', render: (v: Kind) => labels[v] }, { title: '范围编号', dataIndex: 'scope_id' },
      { title: '间隔（小时）', dataIndex: 'interval_hours' }, { title: '下次执行（UTC）', dataIndex: 'next_due' },
      { title: '状态', dataIndex: 'enabled', render: (v: boolean) => v ? '已启用' : '已停用' },
      { title: '操作', render: (_, row) => row.enabled && <Button danger onClick={() => void apiClient.delete(`/api/agent/schedules/${row.id}`).then(() => loadSchedules()).catch(() => api.error('停用失败'))}>停用</Button> },
    ]} /></Card> },
    { key: 'sources' , label: '资料准入', children: <Card title="资料分类与 AI 使用批准">
      <Alert type="info" message="新上传资料默认未分类。审核人确认内容、研究范围和盲态分类后，才可用于 AI 检索。" />
      <Select placeholder="选择知识库" className="[width:320px]! [margin:16px_0]!" options={scopes.notebooks.map(s => ({ value: s.id, label: s.name }))} onChange={setBook} />
      <Space className="ml-4!"><InputNumber placeholder="TFL 编号" min={1} onChange={v => setTflNumber(v ?? undefined)} /><Button disabled={!tflNumber || !book} onClick={async () => { try { await apiClient.post(`/api/agent/tfls/${tflNumber}/register`); await loadDocs(); void api.success('已登记，请独立审核分类'); } catch { void api.error('登记失败，请检查 TFL 所属知识库和写权限'); } }}>登记 TFL 资料</Button></Space>
      <Table<SourceDocument> rowKey="id" dataSource={docs} columns={[{ title: '资料', dataIndex: 'filename' }, { title: '分类', dataIndex: 'classification' }, { title: '可供 AI 使用', dataIndex: 'approved_for_ai', render: (v: boolean) => v ? '已批准' : '未批准' }, { title: '操作', render: (_, d) => <Space><Button onClick={() => void apiClient.post(`/api/agent/documents/${d.id}/reindex`).then(async () => { await loadDocs(); void api.success('索引已重建；内容变化须重新批准'); }).catch(() => api.error('重建失败，请检查写权限、原文件和检索服务'))}>重建索引</Button>{canReview && <Button onClick={() => { setClassification(d); sourceForm.setFieldsValue(d); }}>审核分类</Button>}</Space> }]} />
    </Card> },
    { key: 'rules', label: '研究规则', children: <Card title="版本化规则与独立批准">
      <Select placeholder="选择研究" className="[width:320px]! mb-4!" options={scopes.studies.map(s => ({ value: s.id, label: s.name }))} onChange={setStudy} />
      <Form form={ruleForm} layout="vertical" onFinish={async ({ rule_sources, visit_windows, ...values }) => {
        let config;
        try {
          config = { rule_sources: JSON.parse(rule_sources || '{}'), visit_windows: JSON.parse(visit_windows || '{}') };
        } catch {
          void api.error('研究依据和访视窗口需要有效的 JSON');
          return;
        }
        try { await apiClient.post(`/api/agent/studies/${study}/rules`, { ...values, ...config }); await loadRules(); }
        catch { void api.error('创建失败，请检查规则字段、研究写权限与版本唯一性'); }
      }}>
        <Form.Item name="version" label="规则版本" rules={[{ required: true }]}><Input /></Form.Item>
        <Form.Item name="protocol_version" label="方案版本" rules={[{ required: true }]}><Input /></Form.Item>
        <Form.Item name="post_treatment_days" label="末次给药后窗口（天）" rules={[{ required: true }]}><InputNumber min={0} max={365} /></Form.Item>
        <Form.Item name="ctcae_version" label="CTCAE 版本" rules={[{ required: true }]}><Input /></Form.Item>
        <Form.Item name="meddra_version" label="MedDRA 版本" rules={[{ required: true }]}><Input /></Form.Item>
        <Form.Item name="rule_sources" label="研究依据（JSON，按规则名称列出）"
          extra='例如 {"TEAE":[{"document":"方案","version":"2.4","section":"9.3","quote":"原文摘录"}]}'>
          <Input.TextArea rows={2} />
        </Form.Item>
        <Form.Item name="visit_windows" label="访视窗口（JSON，键为 EDC 访视名称）"
          extra='例如 {"V2":{"study_day":15,"days_before":2,"days_after":2,"sources":[{"document":"方案","version":"2.4","section":"访视表","quote":"原文摘录"}]}}。留空 study_day 时使用 EDC 计划日期。来源有出入时可填写 adopted_basis。'>
          <Input.TextArea rows={3} />
        </Form.Item>
        <Button htmlType="submit" disabled={!study}>提议新版本</Button>
      </Form>
      <List dataSource={rules} renderItem={r => <List.Item actions={[!r.active && canReview && r.author_id !== user.id ? <Button key="approve" onClick={() => void apiClient.post(`/api/agent/studies/${study}/rules/${r.id}/approve`).then(() => loadRules()).catch(() => api.error('批准失败：须由独立医学审核人操作'))}>批准启用</Button> : null]}>{r.version} <Tag>{r.active ? '已启用' : '待批准/历史版本'}</Tag></List.Item>} />
    </Card> },
    { key: 'metrics', label: '调用与成本', children: <Row gutter={[16, 16]}>
      {[['调用次数', metrics?.calls], ['输入 token', metrics?.input_tokens], ['输出 token', metrics?.output_tokens], ['失败次数', metrics?.failed_calls], ['已计价调用', metrics?.priced_calls], ['已计价费用', metrics?.cost]].map(([title, value]) => <Col xs={24} sm={12} lg={8} key={String(title)}><Card><Statistic title={title} value={Number(value)} /></Card></Col>)}
      <Col span={24}><Alert type="info" message="未配置模型单价的调用显示为未计价。业务收益评估还需记录复核与返工耗时。" /></Col>
    </Row> },
  ];
  return <div className="aikg-page-inner">
    <PageHeader title="AI 任务" description="跟踪执行进展并完成独立复核。"
      actions={<Button type="primary" onClick={() => setParams({ create: '1' })}>创建任务</Button>} />
    {runsQuery.isError && <Alert type="error" message="任务队列加载失败" className="mb-3" />}
    <Tabs items={tabs} key={params.has('create') ? 'create' : 'workbench'} />
    <Modal open={params.has('create')} title="创建任务" footer={null} onCancel={() => setParams({})}>
      <Form form={taskForm} layout="vertical">
        <Form.Item label="业务场景"><Select value={kind} options={Object.entries(labels).map(([value, label]) => ({ value, label }))} onChange={v => { setKind(v); taskForm.resetFields(['scope_id']); }} /></Form.Item>
        <Form.Item name="scope_id" label={kind === 'monitoring' ? '研究' : '知识库'} rules={[{ required: true }]}><Select options={(kind === 'monitoring' ? scopes.studies : scopes.notebooks).map(s => ({ value: s.id, label: s.name }))} /></Form.Item>
        <Form.Item name="question" label={kind === 'csr' ? '章节与撰写要求' : '问题或核查目标'} rules={[{ required: kind === 'knowledge' || kind === 'csr' }]}><Input.TextArea rows={4} maxLength={4000} /></Form.Item>
        {kind === 'competitor' && <Form.Item name="nct_ids" label="跟踪的 NCT 编号（空格分隔）" rules={[{ required: true }]}><Input.TextArea placeholder="NCT01234567" /></Form.Item>}
        {kind === 'csr' && <Form.Item name="tfl_id" label="源 TFL 编号" rules={[{ required: true }]}><InputNumber min={1} /></Form.Item>}
        <Space wrap><Button type="primary" loading={busy} onClick={() => void submit()}>提交任务</Button><InputNumber min={1} max={8760} value={intervalHours} onChange={v => setIntervalHours(v ?? 168)} addonAfter="小时" /><Button loading={busy} onClick={() => void submit(true)}>启用周期任务</Button></Space>
      </Form>
    </Modal>
    <Modal open={!!classification} title="资料审核分类" onCancel={() => setClassification(undefined)} onOk={async () => { if (!classification) return; try { const v = await sourceForm.validateFields(); await apiClient.put(`/api/agent/documents/${classification.id}/classification`, v); setClassification(undefined); await loadDocs(); } catch { void api.error('保存失败，请检查研究授权和盲态权限'); } }}>
      <Form form={sourceForm} layout="vertical"><Form.Item name="classification" label="内容分类" rules={[{ required: true }]}><Select options={['general', 'clinical_blinded', 'clinical_unblinded', 'unclassified'].map(v => ({ value: v, label: v }))} /></Form.Item><Form.Item name="study_id" label="所属研究（临床资料必填）"><Select allowClear options={scopes.studies.map(s => ({ value: s.id, label: s.name }))} /></Form.Item><Form.Item name="approved_for_ai" label="允许 AI 使用"><Select options={[{ value: true, label: '批准' }, { value: false, label: '不批准' }]} /></Form.Item></Form>
    </Modal>
  </div>;
}
