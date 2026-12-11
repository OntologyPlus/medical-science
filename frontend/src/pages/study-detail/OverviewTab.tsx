import { Card, Descriptions, Statistic } from 'antd';
import type { Study } from '../../api/types';
import { studyStatusLabels } from '../../lib/constants/study';

export default function OverviewTab({ study }: { study: Study }) {
  return <Card title="研究信息">
    <Statistic title="受试者" value={study.subject_count} suffix="人" className="mb-4" />
    <Descriptions column={{ xs: 1, sm: 2, md: 3 }} items={[
      { key: 'status', label: '状态', children: studyStatusLabels[study.status] },
      { key: 'phase', label: '试验阶段', children: study.phase },
      { key: 'disease', label: '疾病领域', children: study.disease_area },
      { key: 'sponsor', label: '申办方', children: study.sponsor ?? '—' },
      { key: 'protocol', label: '方案号', children: study.protocol_number ?? '—' },
      { key: 'blind', label: '盲态', children: study.blind_status === 'blinded' ? '盲态' : study.blind_status === 'unblinded' ? '已揭盲' : '—' },
    ]} />
  </Card>;
}
