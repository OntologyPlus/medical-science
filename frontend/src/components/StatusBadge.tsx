const statuses: Record<string, [string, string]> = {
  QUEUED: ['排队中', 'neutral'],
  RUNNING: ['运行中', 'active'],
  WAITING_REVIEW: ['待复核', 'warning'],
  SUCCEEDED: ['已完成', 'success'],
  FAILED: ['失败', 'error'],
  CANCELLED: ['已取消', 'neutral'],
  CANCELED: ['已取消', 'neutral'],
  REJECTED: ['已退回', 'error'],
  APPROVED: ['已批准', 'success'],
  COMPLETED: ['已完成', 'success'],
  FINAL: ['已定稿', 'success'],
  REVIEW: ['审阅中', 'active'],
  PENDING: ['待审阅', 'warning'],
  NEW: ['新建', 'neutral'],
  PROCESSING: ['处理中', 'active'],
  MEDICAL_REVIEW: ['医学审阅', 'warning'],
  QUALITY_REVIEW: ['质量审阅', 'warning'],
  CLOSED: ['已关闭', 'neutral'],
  TIMED_OUT: ['任务超时', 'error'],
  PENDING_REVIEW: ['待复核', 'warning'],
  DRAFT: ['草稿', 'neutral'],
  UNDER_REVIEW: ['审核中', 'active'],
  SUBMITTED: ['已提交', 'success'],
};

export default function StatusBadge({ status }: { status: string }) {
  const [label, tone] = statuses[status.toUpperCase()] ?? [status, 'neutral'];
  return <span className={`aikg-status-badge aikg-status-badge--${tone}`}><span aria-hidden="true" />{label}</span>;
}
