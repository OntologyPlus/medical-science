import PageHeader from '../components/PageHeader';
import { useState, useEffect, useMemo, useCallback, type ReactNode } from 'react';
import { isAxiosError } from 'axios';
import { useNavigate } from 'react-router-dom';
import { App,
  Card, Table, Tag, Spin,  Select, Tabs, Button, Empty,
  Row, Col, Statistic, Drawer, Descriptions, Timeline, Space,  Input, Alert } from 'antd';
import { ArrowLeftOutlined } from '@ant-design/icons';
import * as regulatoryApi from '../api/regulatory';

const riskLabels: Record<string, string> = { HIGH: '高', MEDIUM: '中', LOW: '低' };
const issueStatusLabels: Record<string, string> = {
  PENDING_CONFIRM: '待确认',
  CONFIRMED: '已确认',
  CLOSED: '已关闭',
  DRAFT: '草稿',
};
const meetingStatusLabels: Record<string, string> = {
  DRAFT: '草稿',
  CONFIRMED: '已确认',
  HELD: '已召开',
  CLOSED: '已结束',
};
const checkModeLabels: Record<string, string> = {
  checklist: '清单检查',
  consistency: '一致性检查',
  completeness: '完整性检查',
};
const STREAMS = [
  { key: 'A', title: 'A 会上决策', color: '#cf1322', desc: '高风险，必须上审核会' },
  { key: 'B', title: 'B 专业整改', color: '#d48806', desc: '确认后派任务给专业组' },
  { key: 'C', title: 'C 备案观察', color: '#389e0d', desc: '低风险记录，可不改稿' },
];

interface TriageRun {
  id: number;
  run_no?: string;
  status?: string;
  open_issue_count?: number;
}

interface TriageIssue {
  id: number;
  issue_no?: string;
  risk_level: string;
  status: string;
  triage_type?: string | null;
  triage_label?: string;
  meeting_required?: boolean;
  description?: string;
  module_code?: string;
  ctd_chapter?: string;
  current_handler_name?: string;
  risk_reason?: string;
}

interface TriageTask {
  id: number;
  issue_id: number;
  task_no?: string;
  task_name?: string;
  status?: string;
  treatment_requirement?: string;
  deliverable_requirement?: string;
  acceptance_criteria?: string;
}

interface TriageEvidence {
  id: number;
  title?: string;
  content?: string;
}

interface TriageFile {
  id: number;
  file_name?: string;
  path?: string;
}

interface TriageHistory {
  created_at?: string;
  operator_name?: string;
  action?: string;
  from_status?: string;
  to_status?: string;
  reason?: string;
}

interface TriageIssueDetail extends TriageIssue {
  evidence?: TriageEvidence[];
  files?: TriageFile[];
  tasks?: TriageTask[];
  history?: TriageHistory[];
}

interface TriageMeeting {
  id: number;
  meeting_no?: string;
  title?: string;
  meeting_type?: string;
  host_name?: string;
  status: string;
}

interface TriageMeetingTodo {
  id: number;
  status?: string;
  assignee_name?: string;
  content?: string;
}

interface TriageMeetingAction {
  id: number;
  status?: string;
  action_type?: string;
}

interface TriageMeetingDetail extends TriageMeeting {
  issues?: TriageIssue[];
  todos?: TriageMeetingTodo[];
  actions?: TriageMeetingAction[];
}

interface TriageAiCheck {
  id: number;
  file_name?: string;
  check_mode: string;
  check_result?: string;
  check_status?: string;
  issues?: string;
}

interface TriageScopeFile {
  id: number;
  name?: string;
  path?: string;
  included?: boolean;
}

interface TriageGate {
  id: number;
  gate_code?: string;
  status?: string;
}

interface TriageReport {
  id: number;
  status?: string;
  title?: string;
  markdown_content?: string;
}

function asList<T>(data: unknown): T[] {
  if (Array.isArray(data)) return data;
  if (data && typeof data === 'object') {
    const obj = data as Record<string, unknown>;
    if (Array.isArray(obj.items)) return obj.items;
    if (Array.isArray(obj.data)) return obj.data;
  }
  return [];
}

const errorDetail = (e: unknown): string | undefined =>
  isAxiosError<{ detail?: string }>(e) ? e.response?.data?.detail : undefined;

const TriageWorkbench: React.FC = () => {
  const { message, modal } = App.useApp();
  const navigate = useNavigate();
  const [loading, setLoading] = useState(true);
  const [submissions, setSubmissions] = useState<regulatoryApi.RegulatorySubmission[]>([]);
  const [selectedSubmissionId, setSelectedSubmissionId] = useState<number | null>(null);
  const [runs, setRuns] = useState<TriageRun[]>([]);
  const [issues, setIssues] = useState<TriageIssue[]>([]);
  const [meetings, setMeetings] = useState<TriageMeeting[]>([]);
  const [aiChecks, setAiChecks] = useState<TriageAiCheck[]>([]);
  const [tasks, setTasks] = useState<TriageTask[]>([]);
  const [scope, setScope] = useState<TriageScopeFile[]>([]);
  const [gates, setGates] = useState<TriageGate[]>([]);
  const [reports, setReports] = useState<TriageReport[]>([]);
  const [selectedRunId, setSelectedRunId] = useState<number | null>(null);
  const [detail, setDetail] = useState<TriageIssueDetail | null>(null);
  const [detailOpen, setDetailOpen] = useState(false);
  const [meetingDetail, setMeetingDetail] = useState<TriageMeetingDetail | null>(null);

  useEffect(() => {
    regulatoryApi.listSubmissions()
      .then((data) => {
        const list = asList<regulatoryApi.RegulatorySubmission>(data);
        setSubmissions(list);
        const preferred = list.find((s) => s.submission_number === 'CDE-IND-PAS-003') || list[0];
        if (preferred) setSelectedSubmissionId(preferred.id);
      })
      .catch(() => message.error('加载申报项目失败'))
      .finally(() => setLoading(false));
  }, [message]);

  const reloadSubmission = useCallback((submissionId: number) => {
    Promise.all([
      regulatoryApi.listTriageRuns(submissionId),
      regulatoryApi.listTriageMeetings(submissionId),
      regulatoryApi.listAiChecks(submissionId),
      regulatoryApi.listTriageReports(submissionId),
    ]).then(([r, m, c, reportsRes]) => {
      const runList = asList<TriageRun>(r);
      setRuns(runList);
      setMeetings(asList<TriageMeeting>(m));
      setAiChecks(asList<TriageAiCheck>(c));
      setReports(asList<TriageReport>(reportsRes));
      setSelectedRunId((prev) => {
        if (prev && runList.some((x) => x.id === prev)) return prev;
        return runList.length > 0 ? runList[0].id : null;
      });
    }).catch(() => message.error('加载三分流数据失败'));
  }, [message]);

  useEffect(() => {
    if (!selectedSubmissionId) return;
    reloadSubmission(selectedSubmissionId);
  }, [selectedSubmissionId, reloadSubmission]);

  const reloadRun = useCallback((runId: number) => {
    Promise.all([
      regulatoryApi.listTriageIssues(runId),
      regulatoryApi.listTriageTasks(runId),
      regulatoryApi.listTriageScope(runId),
      regulatoryApi.listTriageGates(runId),
    ]).then(([iss, t, sc, g]) => {
      setIssues(asList<TriageIssue>(iss));
      setTasks(asList<TriageTask>(t));
      setScope(asList<TriageScopeFile>(sc));
      setGates(asList<TriageGate>(g));
    }).catch(() => message.error('加载运行明细失败'));
  }, [message]);

  useEffect(() => {
    if (!selectedRunId) {
      setIssues([]);
      setTasks([]);
      setScope([]);
      setGates([]);
      return;
    }
    reloadRun(selectedRunId);
  }, [selectedRunId, reloadRun]);

  const openIssue = (id: number) => {
    regulatoryApi.getTriageIssue(id)
      .then((d) => { setDetail(d); setDetailOpen(true); })
      .catch(() => message.error('加载问题详情失败'));
  };

  const afterIssueChange = () => {
    if (selectedRunId) reloadRun(selectedRunId);
    if (detail?.id) openIssue(detail.id);
    if (selectedSubmissionId) reloadSubmission(selectedSubmissionId);
  };

  const counts = useMemo(() => ({
    A: issues.filter((i) => i.triage_type === 'A').length,
    B: issues.filter((i) => i.triage_type === 'B').length,
    C: issues.filter((i) => i.triage_type === 'C').length,
    none: issues.filter((i) => !i.triage_type).length,
    open: issues.filter((i) => i.status !== 'CLOSED').length,
    high: issues.filter((i) => i.risk_level === 'HIGH' && i.status !== 'CLOSED').length,
  }), [issues]);

  const currentRun = runs.find((r) => r.id === selectedRunId);

  return (
    <div className="aikg-page-inner">
      <Button type="text" icon={<ArrowLeftOutlined />} onClick={() => navigate('/regulatory')} className="mb-3!">返回法规申报</Button>
      <PageHeader title="三分流工作台" eyebrow="法规申报" description="将问题分流到会议决策、专业整改与备案观察，并跟踪闭环。" actions={
        <Select
          className="[width:320px]! [margin-left:auto]!"
          placeholder="选择申报项目"
          value={selectedSubmissionId ?? undefined}
          onChange={setSelectedSubmissionId}
          options={submissions.map((s) => ({ value: s.id, label: `${s.submission_number} - ${s.title}` }))}
        />      } />
      <Alert
        type="info"
        showIcon
        className="mb-4!"
        message="三分流：A 会上决策 · B 专业整改 · C 备案观察"
        description="点开问题卡片可分流、确认、关闭，并查看证据、整改任务与操作历史。不是只读列表。"
      />

      <Spin spinning={loading}>
        <Space wrap className="mb-3!">
          <Select
            className="[width:360px]!"
            placeholder="选择分流运行"
            value={selectedRunId ?? undefined}
            onChange={setSelectedRunId}
            options={runs.map((r) => ({
              value: r.id,
              label: `${r.run_no || `#${r.id}`} · ${r.status} · 开放 ${r.open_issue_count ?? 0}`,
            }))}
          />
        </Space>
        {currentRun && (
          <Row gutter={12} className="mb-4!">
            <Col xs={12} md={4}><Statistic title="问题合计" value={issues.length} /></Col>
            <Col xs={12} md={4}><Statistic title="未关闭" value={counts.open} /></Col>
            <Col xs={12} md={4}><Statistic title="高风险开放" value={counts.high} valueStyle={{ color: '#cf1322' }} /></Col>
            <Col xs={12} md={4}><Statistic title="A 会上" value={counts.A} /></Col>
            <Col xs={12} md={4}><Statistic title="B 整改" value={counts.B} /></Col>
            <Col xs={12} md={4}><Statistic title="C 备案" value={counts.C} /></Col>
          </Row>
        )}

        <Tabs
          items={[
            {
              key: 'board',
              label: '分流看板',
              children: runs.length === 0 ? (
                <Empty description="该申报暂无分流运行。请切换项目或执行 seed_data.py。" />
              ) : (
                <Row gutter={12} align="stretch">
                  {STREAMS.map((st) => {
                    const col = issues.filter((i) => i.triage_type === st.key);
                    return (
                      <Col xs={24} md={8} key={st.key}>
                        <Card
                          size="small"
                          title={<span style={{ color: st.color }}>{st.title}（{col.length}）</span>}
                          extra={<span className="text-xs! [color:var(--aikg-text-tertiary)]!">{st.desc}</span>}
                          styles={{ body: { minHeight: 280, background: 'var(--aikg-bg-layout, #f5f5f5)' } }}
                        >
                          {col.length === 0 ? <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="暂无" /> : col.map((i) => (
                            <Card
                              key={i.id}
                              size="small"
                              hoverable
                              className="mb-2!"
                              onClick={() => openIssue(i.id)}
                            >
                              <Space size={4} wrap>
                                <TextCode>{i.issue_no}</TextCode>
                                <Tag color={i.risk_level === 'HIGH' ? 'red' : i.risk_level === 'MEDIUM' ? 'orange' : 'blue'}>{riskLabels[i.risk_level] || i.risk_level}</Tag>
                                <Tag>{issueStatusLabels[i.status] || i.status}</Tag>
                                {i.meeting_required && <Tag color="magenta">需上会</Tag>}
                              </Space>
                              <div className="mt-2!">{i.description}</div>
                              <div className="[margin-top:6px]! text-xs! [color:var(--aikg-text-tertiary)]!">
                                {i.module_code} · {i.current_handler_name || '未分派'}
                              </div>
                            </Card>
                          ))}
                        </Card>
                      </Col>
                    );
                  })}
                </Row>
              ),
            },
            {
              key: 'tasks',
              label: `整改任务 (${tasks.length})`,
              children: (
                <Table
                  dataSource={tasks}
                  rowKey="id"
                  pagination={{ pageSize: 10 }}
                  columns={[
                    { title: '任务号', dataIndex: 'task_no', width: 120 },
                    { title: '名称', dataIndex: 'task_name', ellipsis: true },
                    { title: '状态', dataIndex: 'status', width: 90, render: (v: string) => <Tag>{v}</Tag> },
                    { title: '处置要求', dataIndex: 'treatment_requirement', ellipsis: true },
                    { title: '交付物', dataIndex: 'deliverable_requirement', ellipsis: true },
                    { title: '验收', dataIndex: 'acceptance_criteria', ellipsis: true },
                    {
                      title: '',
                      width: 80,
                      render: (_: unknown, r: TriageTask) => <Button type="link" size="small" onClick={() => openIssue(r.issue_id)}>问题</Button>,
                    },
                  ]}
                />
              ),
            },
            {
              key: 'meetings',
              label: `审核会 (${meetings.length})`,
              children: (
                <Table
                  dataSource={meetings}
                  rowKey="id"
                  onRow={(r) => ({
                    onClick: () => {
                      regulatoryApi.getTriageMeeting(r.id).then(setMeetingDetail).catch(() => message.error('加载会议失败'));
                    },
                  })}
                  columns={[
                    { title: '会议编号', dataIndex: 'meeting_no' },
                    { title: '标题', dataIndex: 'title' },
                    { title: '类型', dataIndex: 'meeting_type', width: 120 },
                    { title: '主持人', dataIndex: 'host_name', width: 100 },
                    { title: '状态', dataIndex: 'status', width: 100, render: (v: string) => <Tag>{meetingStatusLabels[v] || v}</Tag> },
                  ]}
                />
              ),
            },
            {
              key: 'scope',
              label: '范围与门禁',
              children: (
                <Row gutter={16}>
                  <Col xs={24} md={14}>
                    <Card title="本次运行纳入文件" size="small">
                      <Table
                        size="small"
                        rowKey="id"
                        pagination={false}
                        dataSource={scope}
                        columns={[
                          { title: '名称', dataIndex: 'name' },
                          { title: '路径', dataIndex: 'path', ellipsis: true },
                          { title: '纳入', dataIndex: 'included', width: 70, render: (v: boolean) => (v ? '是' : '否') },
                        ]}
                      />
                    </Card>
                  </Col>
                  <Col xs={24} md={10}>
                    <Card title="门禁" size="small" className="mb-3!">
                      <Table
                        size="small"
                        rowKey="id"
                        pagination={false}
                        dataSource={gates}
                        columns={[
                          { title: '门禁', dataIndex: 'gate_code' },
                          { title: '状态', dataIndex: 'status', render: (v: string) => <Tag color={v === 'PASSED' ? 'green' : 'orange'}>{v}</Tag> },
                        ]}
                      />
                    </Card>
                    <Card title="分流纪要" size="small">
                      {reports.length === 0 ? <Empty /> : reports.map((r) => (
                        <div key={r.id} className="mb-2!">
                          <Tag>{r.status}</Tag> {r.title}
                          <div className="text-xs! mt-1!">{r.markdown_content}</div>
                        </div>
                      ))}
                    </Card>
                  </Col>
                </Row>
              ),
            },
            {
              key: 'ai-checks',
              label: `AI 检查 (${aiChecks.length})`,
              children: (
                <Table
                  dataSource={aiChecks}
                  rowKey="id"
                  expandable={{
                    expandedRowRender: (r) => <pre className="whitespace-pre-wrap! m-0!">{r.issues || r.check_result || '无明细'}</pre>,
                  }}
                  columns={[
                    { title: '文件', dataIndex: 'file_name' },
                    { title: '模式', dataIndex: 'check_mode', width: 120, render: (v: string) => checkModeLabels[v] || v },
                    { title: '结论', dataIndex: 'check_result', ellipsis: true },
                    { title: '状态', dataIndex: 'check_status', width: 90, render: (v: string) => <Tag>{v}</Tag> },
                  ]}
                />
              ),
            },
          ]}
        />
      </Spin>

      <Drawer title={detail?.issue_no || '问题'} width={560} open={detailOpen} onClose={() => setDetailOpen(false)}>
        {detail && (
          <>
            <Descriptions size="small" column={1} bordered>
              <Descriptions.Item label="描述">{detail.description}</Descriptions.Item>
              <Descriptions.Item label="风险">
                <Tag color={detail.risk_level === 'HIGH' ? 'red' : 'orange'}>{riskLabels[detail.risk_level]}</Tag>
                {issueStatusLabels[detail.status]}
              </Descriptions.Item>
              <Descriptions.Item label="分流">{detail.triage_label} {detail.meeting_required ? '· 需上会' : ''}</Descriptions.Item>
              <Descriptions.Item label="模块">{detail.module_code} / {detail.ctd_chapter}</Descriptions.Item>
              <Descriptions.Item label="处理人">{detail.current_handler_name || '—'}</Descriptions.Item>
              <Descriptions.Item label="理由">{detail.risk_reason}</Descriptions.Item>
            </Descriptions>
            <div className="[margin:12px_0]!">
              <Space wrap>
                {STREAMS.map((s) => (
                  <Button
                    key={s.key}
                    size="small"
                    type={detail.triage_type === s.key ? 'primary' : 'default'}
                    onClick={() => classifyTriage(detail.id, s.key)}
                  >
                    分到 {s.title}
                  </Button>
                ))}
                {detail.status === 'PENDING_CONFIRM' && (
                  <Button size="small" onClick={() => regulatoryApi.confirmTriageIssue(detail.id).then(() => { message.success('已确认'); afterIssueChange(); })}>确认问题</Button>
                )}
                {detail.status !== 'CLOSED' && (
                  <Button size="small" danger onClick={() => closeIssue(detail.id)}>关闭</Button>
                )}
              </Space>
            </div>
            <h4>证据</h4>
            {(detail.evidence || []).length === 0 ? <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} /> : (detail.evidence || []).map((e) => (
              <Card key={e.id} size="small" className="mb-2!" title={e.title}>{e.content}</Card>
            ))}
            <h4>关联文件</h4>
            {(detail.files || []).map((f) => <div key={f.id}>{f.file_name} <span className="[color:#999]!">{f.path}</span></div>)}
            <h4 className="mt-3!">整改任务</h4>
            <Table
              size="small"
              rowKey="id"
              pagination={false}
              dataSource={detail.tasks || []}
              columns={[
                { title: '任务', dataIndex: 'task_name' },
                { title: '状态', dataIndex: 'status', width: 80 },
              ]}
            />
            <Button size="small" className="mt-2!" onClick={() => addTask(detail.id)}>派整改任务</Button>
            <h4 className="mt-3!">历史</h4>
            <Timeline
              items={(detail.history || []).map((h) => ({
                children: `${h.created_at?.slice(0, 16) || ''} ${h.operator_name || ''} ${h.action} ${h.from_status || ''}→${h.to_status || ''} ${h.reason || ''}`,
              }))}
            />
          </>
        )}
      </Drawer>

      <Drawer title={meetingDetail?.title} width={480} open={!!meetingDetail} onClose={() => setMeetingDetail(null)}>
        {meetingDetail && (
          <>
            <p>{meetingDetail.meeting_no} · {meetingStatusLabels[meetingDetail.status] || meetingDetail.status} · 主持 {meetingDetail.host_name || '—'}</p>
            <h4>上会议题</h4>
            <Table size="small" rowKey="id" pagination={false} dataSource={meetingDetail.issues || []} columns={[
              { title: '问题号', dataIndex: 'issue_no' },
              { title: '风险', dataIndex: 'risk_level' },
            ]} />
            <h4 className="mt-3!">会后待办</h4>
            {(meetingDetail.todos || []).map((t) => (
              <div key={t.id}><Tag>{t.status}</Tag> {t.assignee_name}：{t.content}</div>
            ))}
            <h4 className="mt-3!">动作</h4>
            {(meetingDetail.actions || []).map((a) => (
              <div key={a.id}><Tag>{a.status}</Tag> {a.action_type}</div>
            ))}
          </>
        )}
      </Drawer>
    </div>
  );

  function classifyTriage(id: number, type: string) {
    regulatoryApi.classifyTriageIssue(id, type, `分流至${type}`)
      .then(() => { message.success('已分流'); afterIssueChange(); })
      .catch((e: unknown) => message.error(errorDetail(e) || '分流失败'));
  }

  function closeIssue(id: number) {
    modal.confirm({
      title: '关闭问题',
      content: (
        <Input.TextArea id="triage-close-reason" rows={3} defaultValue="资料已修订或备案观察，关闭本条" />
      ),
      onOk: () => {
        const el = document.getElementById('triage-close-reason') as HTMLTextAreaElement | null;
        return regulatoryApi.closeTriageIssue(id, el?.value || '关闭').then(() => {
          message.success('已关闭');
          afterIssueChange();
        });
      },
    });
  }

  function addTask(issueId: number) {
    regulatoryApi.createTriageTask(issueId, {
      task_name: '补充交叉引用并提交修订',
      treatment_requirement: '按问题描述修订对应模块',
      deliverable_requirement: '修订页 PDF',
      acceptance_criteria: '专业负责人签字',
    }).then(() => { message.success('已派任务'); afterIssueChange(); })
      .catch(() => message.error('派任务失败'));
  }
};

function TextCode({ children }: { children: ReactNode }) {
  return <span className="[font-family:monospace]! text-xs!">{children}</span>;
}

export default TriageWorkbench;
