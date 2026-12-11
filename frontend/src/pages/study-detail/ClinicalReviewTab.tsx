import { useState } from 'react';
import { Alert, App, Button, Card, Input, Modal, Select, Space, Table, Tabs, Tag, Typography, Upload } from 'antd';
import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { apiClient } from '../../api/client';

interface Source {
  document: string;
  version: string;
  section: string;
  quote: string;
}

interface Review {
  key: string;
  decision: 'confirmed' | 'dismissed';
  reason: string;
  external_record: string | null;
  reviewed_at: string;
  evidence: Finding;
}

interface Finding {
  key: string;
  subject_number: string;
  site: string;
  visit: string;
  status: string;
  actual: string | null;
  window_start: string | null;
  window_end: string | null;
  anchor: string | null;
  rule_version: string;
  sources: Source[];
  adopted_basis: string | null;
  external_matches: { record_number: string; source_file: string }[];
  review: Review | null;
}

interface ClinicalData {
  cutoff: string;
  rule_version: string | null;
  protocol_version: string | null;
  sources: Record<string, Source[]>;
  visit_windows: Record<string, { sources: Source[]; adopted_basis: string | null }>;
  rows: Finding[];
  history: Review[];
  confirmed_count: number;
  external_record_count: number;
}

const statusLabels: Record<string, string> = {
  upcoming: '即将到访', overdue_unseen: '逾期未见记录', outside_window: '实际超窗', unassessable: '缺少访视日期依据',
};

function Sources({ sources }: { sources: Source[] }) {
  return <ul>{sources.map((source, i) => <li key={i}>
    <Typography.Text strong>{source.document} {source.version} · {source.section}</Typography.Text>
    <Typography.Paragraph>{source.quote}</Typography.Paragraph>
  </li>)}</ul>;
}

export default function ClinicalReviewTab({ studyId }: { studyId: number }) {
  const { message } = App.useApp();
  const [site, setSite] = useState<string>();
  const [status, setStatus] = useState<string>();
  const [selected, setSelected] = useState<Finding | null>(null);
  const [reason, setReason] = useState('');
  const [externalRecord, setExternalRecord] = useState('');
  const [decision, setDecision] = useState<Review['decision']>('confirmed');
  const [saving, setSaving] = useState(false);
  const [importing, setImporting] = useState(false);
  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['study', studyId, 'clinical-review'],
    queryFn: () => apiClient.get<ClinicalData>(`/api/studies/${studyId}/monitor/clinical`).then(r => r.data),
  });
  const rows = data?.rows ?? [];
  const sites = Array.from(new Set(rows.map(row => row.site))).sort();
  const openReview = (row: Finding) => {
    setSelected(row);
    setReason('');
    setExternalRecord('');
    setDecision('confirmed');
  };
  const save = async () => {
    if (!selected || !data || !reason.trim()) return;
    setSaving(true);
    try {
      await apiClient.post(`/api/studies/${studyId}/monitor/clinical/review`, {
        finding_key: selected.key, cutoff: data.cutoff, decision, reason, external_record: externalRecord || null,
      });
      setSelected(null);
      await refetch();
      void message.success('已记录复核结果');
    } catch {
      void message.error('保存失败，请刷新并核对当前访视发现');
    } finally {
      setSaving(false);
    }
  };
  const importExternal = async (file: File) => {
    setImporting(true);
    try {
      const form = new FormData();
      form.append('file', file);
      const { data: result } = await apiClient.post<{ imported: number }>(
        `/api/studies/${studyId}/monitor/clinical/external-deviations`, form,
        { headers: { 'Content-Type': 'multipart/form-data' } },
      );
      await refetch();
      void message.success(`已导入 ${result.imported} 条外部偏离记录`);
    } catch {
      void message.error('导入失败。请检查 CSV 编码、列名和外部编号');
    } finally {
      setImporting(false);
    }
  };
  return <Card size="small">
    {isError && <Alert type="error" message="无法读取临床监察清单" action={<Button onClick={() => void refetch()}>重试</Button>} />}
    {data && !Object.keys(data.visit_windows).length && <Alert type="info" showIcon
      message="当前研究尚未启用已批准的访视窗口"
      action={<Link to="/agents">配置研究规则</Link>} />}
    {data && <Typography.Paragraph>
      截止 {data.cutoff} · 方案 {data.protocol_version || '待确认'} · 规则 {data.rule_version || '待批准'} · 已确认访视偏离 {data.confirmed_count}
    </Typography.Paragraph>}
    <Tabs items={[
      { key: 'visits', label: '访视工作清单', children: <>
        <Space wrap className="mb-3!">
          <Select allowClear placeholder="所有中心" className="min-w-40!" value={site} onChange={setSite}
            options={sites.map(value => ({ value, label: value }))} />
          <Select allowClear placeholder="所有访视状态" className="min-w-40!" value={status} onChange={setStatus}
            options={Object.entries(statusLabels).map(([value, label]) => ({ value, label }))} />
          <Upload accept=".csv" showUploadList={false} beforeUpload={file => {
            void importExternal(file);
            return Upload.LIST_IGNORE;
          }}>
            <Button loading={importing}>上传外部偏离清单</Button>
          </Upload>
        </Space>
        <Typography.Paragraph type="secondary">
          外部清单使用 UTF-8 CSV，表头为 record_number、subject_number、visit_name。
        </Typography.Paragraph>
        <Table<Finding> rowKey="key" size="small" loading={isLoading}
          dataSource={rows.filter(row => (!site || row.site === site) && (!status || row.status === status))}
          expandable={{ expandedRowRender: row => <><Sources sources={row.sources} />
            {row.adopted_basis && <Typography.Paragraph>采用口径 {row.adopted_basis}</Typography.Paragraph>}
            {row.external_matches.map(match => <Typography.Paragraph key={match.record_number}>
              外部候选 {match.record_number} · {match.source_file}
            </Typography.Paragraph>)}
            {row.review && <Typography.Paragraph>复核依据 {row.review.reason} · {row.review.reviewed_at}</Typography.Paragraph>}
          </> }}
          columns={[
            { title: '中心', dataIndex: 'site' }, { title: '受试者', dataIndex: 'subject_number' },
            { title: '访视', dataIndex: 'visit' }, { title: '状态', render: (_, row) => <Tag>{statusLabels[row.status]}</Tag> },
            { title: '允许窗口', render: (_, row) => row.window_start ? `${row.window_start} 至 ${row.window_end}` : '—' },
            { title: '实际日期', render: (_, row) => row.actual || '—' },
            { title: '外部偏离记录', render: (_, row) => {
              if (row.review?.external_record) return `已核对 ${row.review.external_record}`;
              if (row.external_matches.length) return `${row.external_matches.length} 条同访视记录待核对`;
              return data?.external_record_count ? '当前清单未匹配' : '未提供，无法比对';
            } },
            { title: '复核', render: (_, row) => row.review
              ? (row.review.decision === 'confirmed' ? '已确认偏离' : '已驳回')
              : ['overdue_unseen', 'outside_window'].includes(row.status)
                ? <Button type="link" onClick={() => openReview(row)}>复核</Button> : '—' },
          ]} />
      </> },
      { key: 'sources', label: '研究依据', children: <>
        {Object.entries(data?.sources ?? {}).map(([name, sources]) => <Card size="small" key={name} title={name}><Sources sources={sources} /></Card>)}
        {Object.entries(data?.visit_windows ?? {}).map(([name, rule]) => <Card size="small" key={name} title={name}>
          <Sources sources={rule.sources} />{rule.adopted_basis && <p>采用口径 {rule.adopted_basis}</p>}
        </Card>)}
        {data && !Object.keys(data.sources).length && !Object.keys(data.visit_windows).length && <p>当前规则包尚未登记原文依据</p>}
      </> },
      { key: 'history', label: '复核历史', children: <Table<Review> size="small" rowKey="key" dataSource={data?.history ?? []}
        columns={[
          { title: '受试者', render: (_, row) => row.evidence.subject_number },
          { title: '访视', render: (_, row) => row.evidence.visit },
          { title: '规则版本', render: (_, row) => row.evidence.rule_version },
          { title: '复核结果', render: (_, row) => row.decision === 'confirmed' ? '已确认偏离' : '已驳回' },
          { title: '复核依据', dataIndex: 'reason' }, { title: '外部编号', dataIndex: 'external_record' },
        ]} /> },
    ]} />
    <Modal title={selected ? `复核 ${selected.subject_number} · ${selected.visit}` : '访视复核'} open={!!selected}
      onCancel={() => setSelected(null)} onOk={() => void save()} confirmLoading={saving} okButtonProps={{ disabled: !reason.trim() }}>
      <Space orientation="vertical" className="w-full!">
        <Select value={decision} onChange={setDecision}
          options={[{ value: 'confirmed', label: '确认偏离' }, { value: 'dismissed', label: '驳回候选' }]} />
        {selected && <Sources sources={selected.sources} />}
        {!!selected?.external_matches.length && <Select placeholder="选择已核对的外部记录" className="min-w-52!"
          value={selected.external_matches.some(match => match.record_number === externalRecord) ? externalRecord : undefined}
          onChange={setExternalRecord} options={selected.external_matches.map(match => ({
            value: match.record_number, label: `${match.record_number} · ${match.source_file}`,
          }))} />}
        <Input.TextArea value={reason} onChange={e => setReason(e.target.value)} placeholder="填写复核依据" maxLength={2000} />
        <Input value={externalRecord} onChange={e => setExternalRecord(e.target.value)} placeholder="已核对的外部偏离编号（可选）" maxLength={120} />
      </Space>
    </Modal>
  </Card>;
}
