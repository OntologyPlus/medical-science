import { Alert, Button, Card, Input, List, Select, Skeleton, Space, Timeline, Typography } from 'antd';
import { useState } from 'react';
import type { AgentRun } from '../api/agent';
import { agentDate } from '../lib/format';
import StatusBadge from './StatusBadge';
import ChatMarkdown from './ChatMarkdown';
import EmptyState from './EmptyState';

type ReviewPurpose = 'general' | 'medical' | 'statistical';
export type ReviewInput = { outcome: 'approve' | 'reject'; purpose: ReviewPurpose; reason: string };

const purposes = { general: '一般复核', medical: '医学复核', statistical: '统计复核' };
const events: Record<string, string> = {
  QUEUED: '进入任务队列', RUNNING: '开始执行', WAITING_REVIEW: '提交独立复核',
  SUCCEEDED: '任务完成', FAILED: '执行失败', CANCELLED: '任务取消',
  REVIEWED: '复核记录已写入', REJECTED: '任务退回', TIMED_OUT: '任务超时',
};

interface Props {
  title?: string;
  run?: AgentRun;
  loading: boolean;
  failed: boolean;
  canReview: boolean;
  userId?: number;
  onRefresh: () => void;
  onCancel: (run: AgentRun) => Promise<void>;
  onReview: (run: AgentRun, review: ReviewInput) => Promise<boolean>;
}

export default function AgentRunDetail({ title, run, loading, failed, canReview, userId, onRefresh, onCancel, onReview }: Props) {
  const [reason, setReason] = useState('');
  const [purpose, setPurpose] = useState<ReviewPurpose>('medical');
  const [saving, setSaving] = useState(false);

  if (loading) return <Card><Skeleton active paragraph={{ rows: 6 }} /></Card>;
  if (failed) return <Alert type="error" message="无法读取任务详情" action={<Button onClick={onRefresh}>重试</Button>} />;
  if (!run) return <EmptyState description="选择左侧任务查看进展和证据" />;
  const { output } = run;
  const allowsCancel = ['QUEUED', 'RUNNING', 'WAITING_REVIEW'].includes(run.status) && run.actor_id === userId;
  const allowsReview = run.status === 'WAITING_REVIEW' && run.actor_id !== userId && canReview
    && !run.reviews?.some(review => review.reviewer_id === userId);
  const reviewOptions = (Object.entries(purposes) as [ReviewPurpose, string][])
    .filter(([value]) => run.kind !== 'csr' || value !== 'general')
    .map(([value, label]) => ({ value, label }));
  const submit = async (outcome: ReviewInput['outcome']) => {
    setSaving(true);
    try { if (await onReview(run, { outcome, purpose, reason: reason.trim() })) setReason(''); }
    finally { setSaving(false); }
  };

  return <Card title={title} extra={<Space><StatusBadge status={run.status} />{allowsCancel &&
    <Button danger size="small" onClick={() => void onCancel(run)}>取消任务</Button>}</Space>}>
    <Typography.Text type="secondary">提交于 {agentDate(run.created_at)}</Typography.Text>
    {run.error && <Alert className="mt-2" showIcon type="error" message={run.error} />}
    {!!run.events?.length && <section className="aikg-agent-section">
      <h3>执行时间线</h3>
      <Timeline items={run.events.map(event => ({ key: event.id, children: <>{events[event.type] ?? event.type} <small>{agentDate(event.created_at)}</small></> }))} />
    </section>}
    {(output?.answer || output?.draft) && <section className="aikg-agent-section">
      <h3>任务输出</h3><ChatMarkdown text={output.answer || output.draft || ''} />
    </section>}
    {!!output?.claims?.length && <section className="aikg-agent-section">
      <h3>结论与证据</h3>
      {output.claims.map((claim, index) => <article className="aikg-agent-claim" key={index}>
        <StatusBadge status={claim.checks_passed ? 'WAITING_REVIEW' : 'FAILED'} />
        <p><strong>结论</strong> {claim.text}</p>
        <blockquote><strong>原文</strong> {claim.quote || '暂无证据摘录'}</blockquote>
      </article>)}
    </section>}
    {!!output?.sources?.length && <section className="aikg-agent-section">
      <h3>参考资料</h3>
      <List dataSource={output.sources} renderItem={source => <List.Item>
        <div><Typography.Text strong>{source.document_name} {source.page_number && `· 第 ${source.page_number} 页`}</Typography.Text>
          <Typography.Paragraph ellipsis={{ rows: 3, expandable: true }}>{source.content}</Typography.Paragraph></div>
      </List.Item>} />
    </section>}
    {!!output?.candidates?.length && <List dataSource={output.candidates} renderItem={candidate => <List.Item>
      <div><strong>{candidate.title}</strong><p>{candidate.query_draft}</p></div>
    </List.Item>} />}
    {!!output?.changes?.length && <List dataSource={output.changes} renderItem={change => <List.Item>
      <div><a href={change.source_url} target="_blank" rel="noreferrer">{change.nct_id}</a><p>{agentDate(change.observed_at)}</p>
        <pre className="whitespace-pre-wrap">{JSON.stringify(change.changes, null, 2)}</pre></div>
    </List.Item>} />}
    {(allowsReview || !!run.reviews?.length) && <section className="aikg-agent-section">
      <h3>独立复核</h3>
      {run.reviews?.map(review => <p key={review.reviewer_id}><strong>{review.outcome.startsWith('approve') ? '已签批' : '已退回'}</strong>
        {' · '}{agentDate(review.created_at)}<br />{review.reason}</p>)}
      {allowsReview && <div className="grid gap-2">
        <Select aria-label="复核类型" value={purpose} options={reviewOptions} onChange={setPurpose} />
        <Input.TextArea aria-label="复核依据" value={reason} onChange={event => setReason(event.target.value)} placeholder="填写复核依据与处理意见" />
        <Space wrap><Button danger disabled={!reason.trim()} loading={saving} onClick={() => void submit('reject')}>退回</Button>
          <Button type="primary" disabled={!reason.trim()} loading={saving} onClick={() => void submit('approve')}>复核通过</Button></Space>
      </div>}
    </section>}
  </Card>;
}
