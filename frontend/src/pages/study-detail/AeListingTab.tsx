import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Alert, App, Button, Input, Modal, Select, Space, Table, Tag, Typography,
} from 'antd';
import { DownloadOutlined } from '@ant-design/icons';
import * as api from '../../api/monitoring';
import type { StudyAEItem } from '../../api/monitoring';
import { downloadFile } from '../../api/client';

const { Text } = Typography;
const CHANGE: Record<string, { color: string; label: string }> = {
  new: { color: 'blue', label: '新增' },
  revised: { color: 'orange', label: '变更' },
  unchanged: { color: 'default', label: '未变' },
  deleted: { color: 'red', label: '删除' },
};
const REVIEW: Record<string, { color: string; label: string }> = {
  pending: { color: 'gold', label: '待审' },
  reviewed: { color: 'green', label: '已审' },
  queried: { color: 'purple', label: '已开 Query' },
};

type Props = {
  studyId: number;
  active: boolean;
  onOpenSubject?: (subjectId: string) => void;
};

export default function AeListingTab({ studyId, active, onOpenSubject }: Props) {
  const { message } = App.useApp();
  const queryClient = useQueryClient();
  const [changeStatus, setChangeStatus] = useState<string | undefined>('changed');
  const [reviewStatus, setReviewStatus] = useState<string | undefined>();
  const [serious, setSerious] = useState<boolean | undefined>();
  const [batchId, setBatchId] = useState<number | undefined>();
  const [reviewRow, setReviewRow] = useState<StudyAEItem | null>(null);
  const [conclusion, setConclusion] = useState('');
  const [queryRow, setQueryRow] = useState<StudyAEItem | null>(null);
  const [wording, setWording] = useState('');
  const [externalNo, setExternalNo] = useState('');

  const batches = useQuery({
    queryKey: ['study', studyId, 'edc-batches'],
    queryFn: () => api.listEdcBatches(studyId),
    enabled: active,
  });

  const listing = useQuery({
    queryKey: ['study', studyId, 'ae-listing', serious, changeStatus, reviewStatus, batchId],
    queryFn: () => api.getAEList(studyId, {
      serious,
      change_status: changeStatus,
      review_status: reviewStatus,
      batch_id: batchId,
    }),
    enabled: active,
  });

  const reviewMut = useMutation({
    mutationFn: () => api.submitAEReview(studyId, reviewRow!.id, { conclusion, status: 'reviewed' }),
    onSuccess: () => {
      message.success('已记录审阅结论');
      setReviewRow(null);
      setConclusion('');
      void queryClient.invalidateQueries({ queryKey: ['study', studyId, 'ae-listing'] });
    },
    onError: () => message.error('提交审阅失败'),
  });

  const queryMut = useMutation({
    mutationFn: () => api.createAEQuery(studyId, queryRow!.id, {
      wording,
      external_query_number: externalNo || undefined,
      title: `AE 医学疑问：${queryRow!.ae_name}`,
    }),
    onSuccess: () => {
      message.success('已发起 Query');
      setQueryRow(null);
      setWording('');
      setExternalNo('');
      void queryClient.invalidateQueries({ queryKey: ['study', studyId, 'ae-listing'] });
    },
    onError: () => message.error('发起 Query 失败'),
  });

  const data = listing.data;
  const historical = batchId !== undefined && batchId !== data?.latest_batch_id;
  const displayedBatch = data?.batch_label ?? data?.latest_batch_label;
  const displayedCutoff = data?.batch_cutoff ?? data?.latest_batch_cutoff;

  return (
    <div>
      <Alert
        className="mb-3!"
        type="info"
        showIcon
        message="AE/SAE 审阅清单"
        description={
          displayedBatch
            ? `${historical ? '历史批次（只读）' : '当前批次'} ${displayedBatch}${displayedCutoff ? ` · 截止日 ${displayedCutoff.slice(0, 10)}` : ''} · 待审 ${data?.pending_review_count ?? 0} · 新增/变更 ${data?.changed_count ?? 0}`
            : '导入 EDC 后可在此筛选新增/变更记录，查看个例并记录审阅或发起 Query。'
        }
      />
      <Space wrap className="mb-3!">
        <Button icon={<DownloadOutlined />} onClick={() => {
          const params = new URLSearchParams();
          if (serious !== undefined) params.set('serious', String(serious));
          if (changeStatus) params.set('change_status', changeStatus);
          if (reviewStatus) params.set('review_status', reviewStatus);
          if (batchId) params.set('batch_id', String(batchId));
          const qs = params.toString();
          downloadFile(`/api/studies/${studyId}/safety/ae/export.csv${qs ? `?${qs}` : ''}`, `ae_listing_study_${studyId}.csv`)
            .catch(() => message.error('导出失败'));
        }}>导出 CSV</Button>
        <Select
          allowClear
          placeholder="变更状态"
          className="[width:160px]!"
          value={changeStatus}
          onChange={setChangeStatus}
          options={[
            { value: 'changed', label: '新增或变更' },
            { value: 'new', label: '仅新增' },
            { value: 'revised', label: '仅变更' },
            { value: 'unchanged', label: '未变' },
          ]}
        />
        <Select
          allowClear
          placeholder="审阅状态"
          className="[width:140px]!"
          value={reviewStatus}
          onChange={setReviewStatus}
          options={[
            { value: 'pending', label: '待审' },
            { value: 'reviewed', label: '已审' },
            { value: 'queried', label: '已开 Query' },
          ]}
        />
        <Select
          allowClear
          placeholder="严重性"
          className="[width:120px]!"
          value={serious === undefined ? undefined : serious ? 'sae' : 'ae'}
          onChange={(v) => setSerious(v === undefined ? undefined : v === 'sae')}
          options={[
            { value: 'sae', label: '仅 SAE' },
            { value: 'ae', label: '非 SAE' },
          ]}
        />
        <Select
          allowClear
          placeholder="导入批次"
          className="[width:200px]!"
          value={batchId}
          onChange={setBatchId}
          options={batches.data?.map((b) => ({ value: b.id, label: b.batch_label }))}
        />
      </Space>

      <Table<StudyAEItem>
        rowKey="id"
        size="small"
        loading={listing.isFetching}
        dataSource={data?.items ?? []}
        scroll={{ x: 1400 }}
        pagination={{ pageSize: 20, showSizeChanger: true }}
        locale={{ emptyText: listing.isError ? '清单加载失败' : '暂无符合条件的 AE/SAE' }}
        columns={[
          {
            title: '变更',
            dataIndex: 'change_status',
            width: 80,
            render: (v: string) => {
              const meta = CHANGE[v] || CHANGE.unchanged;
              return <Tag color={meta.color}>{meta.label}</Tag>;
            },
          },
          {
            title: '审阅',
            dataIndex: 'review_status',
            width: 100,
            render: (v: string) => {
              const meta = REVIEW[v || 'pending'] || REVIEW.pending;
              return <Tag color={meta.color}>{meta.label}</Tag>;
            },
          },
          {
            title: '受试者',
            dataIndex: 'subject_number',
            width: 110,
            render: (v: string, row) => (
              historical ? v : <Button type="link" size="small" onClick={() => onOpenSubject?.(String(row.subject_id))}>{v}</Button>
            ),
          },
          { title: '研究者原文', dataIndex: 'ae_name', width: 160, ellipsis: true },
          { title: 'SOC', dataIndex: 'meddra_soc', width: 140, ellipsis: true },
          { title: 'PT', dataIndex: 'meddra_pt', width: 140, ellipsis: true },
          {
            title: '开始',
            dataIndex: 'onset_date',
            width: 110,
            render: (v?: string | null) => (v ? String(v).slice(0, 10) : '—'),
          },
          {
            title: '结束',
            dataIndex: 'end_date',
            width: 110,
            render: (v?: string | null) => (v ? String(v).slice(0, 10) : '—'),
          },
          {
            title: '研究日',
            dataIndex: 'study_day',
            width: 80,
            render: (v?: number | null) => (v == null ? '—' : `D${v}`),
          },
          {
            title: 'Grade',
            dataIndex: 'severity_grade',
            width: 70,
            render: (g?: number | null) => (g == null ? '—' : <Tag color={g >= 3 ? 'orange' : 'green'}>G{g}</Tag>),
          },
          {
            title: 'SAE',
            dataIndex: 'is_sae',
            width: 60,
            render: (v: boolean) => (v ? <Tag color="red">是</Tag> : '否'),
          },
          { title: '严重性标准', dataIndex: 'serious_criteria', width: 120, ellipsis: true, render: (v?: string | null) => v || '—' },
          { title: '关联性', dataIndex: 'relationship', width: 90, render: (v?: string | null) => v || '—' },
          { title: '处置', dataIndex: 'action_taken', width: 100, ellipsis: true, render: (v?: string | null) => v || '—' },
          { title: '转归', dataIndex: 'outcome', width: 90, ellipsis: true, render: (v?: string | null) => v || '—' },
          { title: '源记录', dataIndex: 'source_record_id', width: 120, ellipsis: true },
          {
            title: '操作',
            key: 'actions',
            fixed: 'right',
            width: 200,
            render: (_: unknown, row) => (
              <Space size={4}>
                <Button size="small" disabled={historical} onClick={() => { setReviewRow(row); setConclusion(row.review_conclusion || ''); }}>审阅</Button>
                <Button size="small" type="primary" disabled={historical} onClick={() => {
                  setQueryRow(row);
                  setWording(`请核对受试者 ${row.subject_number} 的 AE「${row.ae_name}」（PT ${row.meddra_pt || '-'}，开始 ${row.onset_date?.slice(0, 10) || '-'}）。`);
                }}>开 Query</Button>
              </Space>
            ),
          },
        ]}
      />

      <Modal
        title={reviewRow ? `审阅 AE：${reviewRow.ae_name}` : '审阅'}
        open={!!reviewRow}
        onCancel={() => setReviewRow(null)}
        onOk={() => reviewMut.mutate()}
        confirmLoading={reviewMut.isPending}
        okText="提交结论"
      >
        <Text type="secondary">将绑定当前记录版本 {reviewRow?.record_version?.slice(0, 12) || '—'}</Text>
        <Input.TextArea className="mt-2!" rows={4} value={conclusion} onChange={(e) => setConclusion(e.target.value)} placeholder="审阅结论（可留空）" />
      </Modal>

      <Modal
        title={queryRow ? `发起 Query：${queryRow.ae_name}` : '发起 Query'}
        open={!!queryRow}
        onCancel={() => setQueryRow(null)}
        onOk={() => queryMut.mutate()}
        confirmLoading={queryMut.isPending}
        okText="创建 Query"
      >
        <Input
          className="mb-2!"
          value={externalNo}
          onChange={(e) => setExternalNo(e.target.value)}
          placeholder="正式 EDC Query 编号（可选）"
        />
        <Input.TextArea rows={5} value={wording} onChange={(e) => setWording(e.target.value)} placeholder="Query 措辞" />
      </Modal>
    </div>
  );
}
