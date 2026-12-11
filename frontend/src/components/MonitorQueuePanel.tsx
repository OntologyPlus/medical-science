import { useState } from 'react';
import { App, Alert, Button, Input, Modal, Select, Space, Table, Tabs, Tag, Typography } from 'antd';
import { useQuery } from '@tanstack/react-query';
import { isAxiosError } from 'axios';
import {
  getMonitorQueue, listAesiTerms, createAesiTerm, deleteAesiTerm,
  listMonitorQueries, createMonitorQuery, respondMonitorQuery, closeMonitorQuery,
  type MonitorQuery as MonitorQueryRow, type MonitorQueueItem as MonitorItem, type LabEvidence,
} from '../api/monitoring';

const { Text, Paragraph } = Typography;
const { TextArea } = Input;

interface AesiTerm {
  id: number;
  name: string;
  keywords: string;
}

const errorDetail = (e: unknown): string | undefined =>
  isAxiosError<{ detail?: string }>(e) ? e.response?.data?.detail : undefined;

const CAT: Record<string, string> = {
  efficacy: '疗效',
  safety: '安全',
  pd: '方案偏离',
  lab: '实验室',
};

const DOMAIN: Record<string, string> = {
  efficacy: 'EG',
  safety: 'AE',
  pd: 'DV',
  lab: 'LB',
};

const SEV: Record<string, string> = { critical: 'red', warning: 'orange', info: 'blue' };

const QSTAT: Record<string, { color: string; label: string }> = {
  open: { color: 'blue', label: '开放' },
  answered: { color: 'gold', label: '已回复' },
  closed: { color: 'green', label: '已关闭' },
  dismissed: { color: 'default', label: '非信号' },
  mapping_review: { color: 'orange', label: '需核对映射' },
};

const QUERY_ACTIONS: Record<string, string> = {
  open: '发起', answered: '登记回复', closed: '关闭', dismissed: '驳回', mapping_review: '转映射复核',
};

function LabEvidenceCard({ evidence }: { evidence: LabEvidence }) {
  return <div>
    <Paragraph>{evidence.file} · {evidence.sheet} · 第 {evidence.row} 行 · 批次 {evidence.batch_id}</Paragraph>
    <Paragraph>源记录 {evidence.record_id || '未提供'} · 访视 {evidence.visit || '未提供'} · 规则 {evidence.rule_version}</Paragraph>
    <Paragraph>原始字段 {Object.entries(evidence.fields).map(([field, value]) => `${field}=${value}`).join('，') || '未提供'}</Paragraph>
    <Paragraph>标准化结果 {evidence.test} {evidence.value} {evidence.unit} · 下限 {evidence.reference_low ?? '—'} · 上限 {evidence.reference_high ?? '—'} · 研究者判定 {evidence.clinical_significance || '—'}</Paragraph>
  </div>;
}

export default function MonitorQueuePanel({
  studyId,
  active,
  onOpen,
}: {
  studyId: number;
  active: boolean;
  onOpen: (tab: string, subjectId?: string) => void;
}) {
  const { message } = App.useApp();
  const [cat, setCat] = useState<string | undefined>();
  const [qStatus, setQStatus] = useState<string | undefined>();
  const [aesiOpen, setAesiOpen] = useState(false);
  const [terms, setTerms] = useState<AesiTerm[]>([]);
  const [name, setName] = useState('');
  const [keywords, setKeywords] = useState('');
  const [queryItem, setQueryItem] = useState<MonitorItem | null>(null);
  const [wording, setWording] = useState('');
  const [dismissItem, setDismissItem] = useState<MonitorItem | null>(null);
  const [mappingReview, setMappingReview] = useState(false);
  const [dismissReason, setDismissReason] = useState('');
  const [replyRow, setReplyRow] = useState<MonitorQueryRow | null>(null);
  const [replyText, setReplyText] = useState('');
  const [closeRow, setCloseRow] = useState<MonitorQueryRow | null>(null);
  const [closeReason, setCloseReason] = useState('数据已更正或医学监察确认无需再追');

  const { data, isFetching: loading, isError: queueError, refetch: loadQueue } = useQuery({
    queryKey: ['study', studyId, 'monitor-queue'],
    queryFn: () => getMonitorQueue(studyId),
    enabled: active,
  });
  const { data: queries = [], isFetching: qLoading, isError: queryError, refetch: loadQueries } = useQuery({
    queryKey: ['study', studyId, 'monitor-queries', qStatus],
    queryFn: () => listMonitorQueries(studyId, qStatus),
    enabled: active,
  });

  const loadAesi = () => {
    listAesiTerms(studyId).then((d: AesiTerm[]) => setTerms(d)).catch(() => message.error('AESI 清单加载失败'));
  };

  const refreshAll = () => { loadQueue(); loadQueries(); };

  const rows = (data?.items || []).filter((r) => !cat || r.category === cat);
  const payload = (item: MonitorItem, extra: Record<string, unknown> = {}) => ({
    signal_ref: item.id,
    subject_id: item.subject_id,
    category: item.category,
    rule_code: item.rule_code,
    title: item.title,
    evidence: item.evidence,
    suggested_action: item.suggested_action,
    site_name: item.site_name,
    visit_name: item.visit_name,
    ...extra,
  });

  return (
    <div>
      {queueError && <Alert type="error" showIcon message="待办队列加载失败" />}
      {queryError && <Alert type="error" showIcon message="Query 列表加载失败" />}
      <Alert
        type="info"
        showIcon
        className="mb-3!"
        message="待办只保留未处理信号；开 Query 或驳回后从本表消失，到 Query 台跟进"
        description={`已处理 ${data?.handled_count || 0} 条。Query 不物理删除。`}
      />
      <Tabs
        items={[
          {
            key: 'pending',
            label: `待处理 (${data?.item_count || 0})`,
            children: (
              <>
                <Space wrap className="mb-3!">
                  <Tag color="red">严重 {data?.counts?.critical || 0}</Tag>
                  <Tag color="orange">警示 {data?.counts?.warning || 0}</Tag>
                  <Select
                    allowClear
                    placeholder="类别"
                    className="[width:140px]!"
                    value={cat}
                    onChange={setCat}
                    options={Object.entries(CAT).map(([k, v]) => ({ value: k, label: v }))}
                  />
                  <Button onClick={refreshAll}>刷新</Button>
                  <Button onClick={() => { setAesiOpen(true); loadAesi(); }}>AESI 清单</Button>
                </Space>
                <Table
                  loading={loading}
                  rowKey="id"
                  size="small"
                  dataSource={rows}
                  pagination={{ pageSize: 12 }}
                  columns={[
                    {
                      title: '级别',
                      dataIndex: 'severity',
                      width: 72,
                      render: (s: string) => <Tag color={SEV[s] || 'default'}>{s === 'critical' ? '严重' : '警示'}</Tag>,
                    },
                    { title: '类别', dataIndex: 'category', width: 80, render: (c: string) => CAT[c] || c },
                    { title: '受试者', dataIndex: 'subject_number', width: 100, render: (v: string) => v || '—' },
                    { title: '域', width: 50, render: (_: unknown, r: MonitorItem) => DOMAIN[r.category || ''] || '' },
                    { title: '待办', dataIndex: 'title', ellipsis: true },
                    { title: '依据', dataIndex: 'evidence', ellipsis: true },
                    {
                      title: '',
                      width: 220,
                      render: (_: unknown, r: MonitorItem) => (
                        <Space size={0}>
                          <Button type="link" size="small" onClick={() => { setQueryItem(r); setWording(r.draft_wording || ''); }}>开 Query</Button>
                          <Button type="link" size="small" onClick={() => { setDismissItem(r); setDismissReason(''); setMappingReview(false); }}>处置</Button>
                          <Button type="link" size="small" onClick={() => {
                            if (r.evidence_snapshot) {
                              Modal.info({ title: '检验证据', content: <LabEvidenceCard evidence={r.evidence_snapshot} /> });
                            } else {
                              onOpen(r.target_tab, r.subject_id ? String(r.subject_id) : undefined);
                            }
                          }}>核对</Button>
                        </Space>
                      ),
                    },
                  ]}
                />
              </>
            ),
          },
          {
            key: 'desk',
            label: `Query 台 (${queries.length})`,
            children: (
              <>
                <Space wrap className="mb-3!">
                  <Select
                    allowClear
                    placeholder="状态"
                    className="[width:140px]!"
                    value={qStatus}
                    onChange={setQStatus}
                    options={Object.entries(QSTAT).map(([k, v]) => ({ value: k, label: v.label }))}
                  />
                  <Button onClick={() => void loadQueries()}>刷新</Button>
                </Space>
                <Table
                  loading={qLoading}
                  rowKey="id"
                  size="small"
                  dataSource={queries}
                  pagination={{ pageSize: 12 }}
                  expandable={{
                    expandedRowRender: (r) => (
                      <div>
                        {r.wording && <Paragraph copyable={{ text: r.wording }}><Text strong>Query 正文</Text> {r.wording}</Paragraph>}
                        <Paragraph><Text strong>依据：</Text>{r.evidence}</Paragraph>
                        {r.evidence_snapshot && <LabEvidenceCard evidence={r.evidence_snapshot} />}
                        {r.site_response && <Paragraph><Text strong>中心回复：</Text>{r.site_response}</Paragraph>}
                        {r.disposition_reason && <Paragraph type="secondary">处置理由 {r.disposition_reason}</Paragraph>}
                        {r.close_reason && <Paragraph type="secondary">关闭说明：{r.close_reason}</Paragraph>}
                        {r.actions?.length ? (
                          <Space orientation="vertical" size={2}>
                            {r.actions.map((action) => (
                              <Text key={action.id} type="secondary">
                                {QUERY_ACTIONS[action.status] ?? action.status} · {action.user_id ? `用户 #${action.user_id}` : '系统'} · {new Date(action.at).toLocaleString('zh-CN')}
                                {action.import_batch_id != null && ` · 批次 #${action.import_batch_id}`}
                              </Text>
                            ))}
                          </Space>
                        ) : null}
                      </div>
                    ),
                  }}
                  columns={[
                    {
                      title: '状态',
                      dataIndex: 'status',
                      width: 90,
                      render: (s: string) => <Tag color={QSTAT[s]?.color}>{QSTAT[s]?.label || s}</Tag>,
                    },
                    { title: '域', dataIndex: 'domain', width: 50 },
                    { title: '受试者', dataIndex: 'subject_number', width: 100, render: (v: string) => v || '—' },
                    { title: '访视', dataIndex: 'visit_name', width: 90, render: (v: string) => v || '—' },
                    { title: '问题', dataIndex: 'title', ellipsis: true },
                    { title: '中心', dataIndex: 'site_name', width: 100, ellipsis: true },
                    {
                      title: '',
                      width: 160,
                      render: (_: unknown, r: MonitorQueryRow) => (
                        <Space size={0}>
                          {(r.status === 'open' || r.status === 'answered') && (
                            <Button type="link" size="small" onClick={() => { setReplyRow(r); setReplyText(r.site_response || ''); }}>登记回复</Button>
                          )}
                          {(r.status === 'open' || r.status === 'answered') && (
                            <Button type="link" size="small" onClick={() => { setCloseRow(r); }}>关闭</Button>
                          )}
                        </Space>
                      ),
                    },
                  ]}
                />
              </>
            ),
          },
        ]}
      />

      <Modal
        title="开 Query（发给中心的话术可改）"
        open={!!queryItem}
        onCancel={() => setQueryItem(null)}
        okText="登记 Query"
        onOk={async () => {
          if (!queryItem) return;
          try {
            await createMonitorQuery(studyId, payload(queryItem, { wording }));
            message.success('已开 Query，待办中不再显示');
            setQueryItem(null);
            refreshAll();
          } catch (e: unknown) {
            message.error(errorDetail(e) || '开 Query 失败');
          }
        }}
      >
        <Paragraph type="secondary">{queryItem?.subject_number} · {queryItem?.site_name} · {queryItem?.evidence}</Paragraph>
        {queryItem?.evidence_snapshot && <LabEvidenceCard evidence={queryItem.evidence_snapshot} />}
        <TextArea rows={6} value={wording} onChange={(e) => setWording(e.target.value)} />
      </Modal>

      <Modal
        title={dismissItem?.evidence_snapshot ? '记录检验复核处置' : '判定为非信号'}
        open={!!dismissItem}
        onCancel={() => setDismissItem(null)}
        okText="记录处置"
        onOk={async () => {
          if (!dismissItem || !dismissReason.trim()) {
            message.warning('请填写理由');
            return;
          }
          try {
            await createMonitorQuery(studyId, payload(dismissItem, {
              dismiss: true, mapping_review: mappingReview, disposition_reason: dismissReason,
            }));
            message.success(mappingReview ? '已转映射复核，可在 Query 台筛选' : '已记录为非信号');
            setDismissItem(null);
            refreshAll();
          } catch (e: unknown) {
            message.error(errorDetail(e) || '驳回失败');
          }
        }}
      >
        <Paragraph>{dismissItem?.title}</Paragraph>
        {dismissItem?.evidence_snapshot && <>
          <LabEvidenceCard evidence={dismissItem.evidence_snapshot} />
          <Select className="mb-3! min-w-40!" value={mappingReview ? 'mapping' : 'dismiss'} onChange={value => setMappingReview(value === 'mapping')}
            options={[{ value: 'dismiss', label: '判定为非信号' }, { value: 'mapping', label: '需数据管理核对映射' }]} />
        </>}
        <TextArea rows={3} placeholder="例如：溶血干扰 / 方案允许的剂量调整 / 已有 AE 记录" value={dismissReason} onChange={(e) => setDismissReason(e.target.value)} />
      </Modal>

      <Modal
        title="登记中心回复"
        open={!!replyRow}
        onCancel={() => setReplyRow(null)}
        okText="保存"
        onOk={async () => {
          if (!replyRow) return;
          try {
            await respondMonitorQuery(studyId, replyRow.id, replyText);
            message.success('已记为已回复');
            setReplyRow(null);
            loadQueries();
          } catch (e: unknown) {
            message.error(errorDetail(e) || '保存失败');
          }
        }}
      >
        <TextArea rows={4} value={replyText} onChange={(e) => setReplyText(e.target.value)} placeholder="中心对 Query 的回复（演示环境由监察员代录）" />
      </Modal>

      <Modal
        title="关闭 Query"
        open={!!closeRow}
        onCancel={() => setCloseRow(null)}
        okText="关闭"
        onOk={async () => {
          if (!closeRow) return;
          try {
            await closeMonitorQuery(studyId, closeRow.id, closeReason);
            message.success('已关闭');
            setCloseRow(null);
            loadQueries();
            loadQueue();
          } catch (e: unknown) {
            message.error(errorDetail(e) || '关闭失败');
          }
        }}
      >
        <TextArea rows={3} value={closeReason} onChange={(e) => setCloseReason(e.target.value)} />
      </Modal>

      <Modal title="本研究 AESI 清单" open={aesiOpen} onCancel={() => setAesiOpen(false)} footer={null}>
        <Text type="secondary">保存后按关键词匹配 AE 名称 / PT / SOC。</Text>
        <Space className="[margin:12px_0]!" wrap>
          <Input placeholder="名称" value={name} onChange={(e) => setName(e.target.value)} className="[width:140px]!" />
          <Input placeholder="关键词，逗号分隔" value={keywords} onChange={(e) => setKeywords(e.target.value)} className="[width:220px]!" />
          <Button
            type="primary"
            onClick={async () => {
              if (!name.trim()) return;
              await createAesiTerm(studyId, { name, keywords: keywords || name });
              setName('');
              setKeywords('');
              loadAesi();
              loadQueue();
            }}
          >
            添加并匹配
          </Button>
        </Space>
        <Table
          size="small"
          rowKey="id"
          pagination={false}
          dataSource={terms}
          columns={[
            { title: '名称', dataIndex: 'name' },
            { title: '关键词', dataIndex: 'keywords' },
            {
              title: '',
              width: 80,
              render: (_: unknown, r: AesiTerm) => (
                <Button type="link" danger onClick={async () => { await deleteAesiTerm(studyId, r.id); loadAesi(); loadQueue(); }}>删除</Button>
              ),
            },
          ]}
        />
      </Modal>
    </div>
  );
}
