import { useMemo, useState } from 'react';
import { Alert, Button, Card, Col, Empty, Row, Select, Space, Spin, Statistic, Table, Tag, Typography } from 'antd';
import { useQuery } from '@tanstack/react-query';
import ReactECharts from '../../lib/charts';
import type { EChartsOption } from 'echarts';
import * as api from '../../api/monitoring';
import { useChartTheme } from '../../hooks/useChartTheme';
import ForestPlotChart from '../../components/ForestPlotChart';
import { useClinicalTable } from '../../hooks/useClinicalTable';
import type { SubjectSelection } from './useStudyWorkspace';

const { Text } = Typography;
export type SafetySubTab = 'summary' | 'subject' | 'spectrum' | 'trend' | 'site';
type Props = SubjectSelection & { safetySubTab: SafetySubTab; setSafetySubTab: (tab: SafetySubTab) => void };

function fmtRate(rate: number | null | undefined, count?: number) {
  if (rate == null) return '—';
  return count == null ? `${rate}%` : `${count} (${rate}%)`;
}

export default function SafetyTab({ studyId, active, subjects, selectedSubject, setSelectedSubject, safetySubTab, setSafetySubTab }: Props) {
  const { themed, colors } = useChartTheme();
  const [batchId, setBatchId] = useState<number>();
  const [spectrumArm, setSpectrumArm] = useState<string>();
  const { tableProps, preferences } = useClinicalTable('study-ae', [
    ['pt', 'MedDRA PT'], ['original_term', '原始描述'], ['onset_date', '开始日期'], ['end_date', '结束日期'],
    ['grade', 'Grade'], ['serious', 'SAE'], ['aesi', 'AESI'], ['relationship', '关联性'], ['action_taken', '处置'], ['outcome', '转归'],
  ]);
  const batches = useQuery({
    queryKey: ['study', studyId, 'edc-batches'], queryFn: () => api.listEdcBatches(studyId), enabled: active,
  });
  const summary = useQuery({
    queryKey: ['study', studyId, 'safety-summary', batchId], queryFn: () => api.getSafetySummary(studyId, batchId), enabled: active,
  });
  const { data: safetySummary } = summary;
  const aeDistribution = safetySummary?.soc_distribution;
  const trend = useQuery({
    queryKey: ['study', studyId, 'safety-trend'], queryFn: () => api.getSafetyTrend(studyId), enabled: active && safetySubTab === 'trend',
  });
  const { data: safetyTrend } = trend;
  const safetyLoading = summary.isFetching;
  const { data: subjectAEData = [], isFetching: subjectAELoading } = useQuery({
    queryKey: ['study', studyId, 'subject-ae', selectedSubject], queryFn: () => api.getSubjectAEList(studyId, Number(selectedSubject)),
    enabled: active && safetySubTab === 'subject' && !!selectedSubject,
  });
  const { data: aeUpgrades = [] } = useQuery({
    queryKey: ['study', studyId, 'ae-upgrades', selectedSubject], queryFn: () => api.getAEUpgrades(studyId, Number(selectedSubject)),
    enabled: active && safetySubTab === 'subject' && !!selectedSubject,
  });
  const { data: siteCompareData, isFetching: siteCompareLoading } = useQuery({
    queryKey: ['study', studyId, 'site-ae'], queryFn: () => api.getSiteAECompare(studyId),
    enabled: active && safetySubTab === 'site',
  });

  const aeDistOption = useMemo((): EChartsOption | null => {
    const rows = (aeDistribution || []).map((d) => ({
      soc: d.soc,
      n: d.subject_count ?? d.count,
    })).filter((d) => d.soc);
    if (!rows.length) return null;
    const sorted = [...rows].sort((a, b) => b.n - a.n).slice(0, 10);
    return {
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      grid: { left: 120, right: 40, top: 20, bottom: 40 },
      xAxis: { type: 'value', name: '受试者数' },
      yAxis: {
        type: 'category',
        data: sorted.map((s) => s.soc).reverse(),
        axisLabel: { width: 100, overflow: 'truncate' },
      },
      series: [{
        type: 'bar',
        data: sorted.map((s) => s.n).reverse(),
        itemStyle: { color: colors.primary, borderRadius: [0, 4, 4, 0] },
      }],
    };
  }, [aeDistribution, colors]);

  const gradeTable = Object.entries(safetySummary?.grade_distribution ?? {}).map(([grade, n]) => ({
    grade,
    n,
    rate: safetySummary?.exposed_subjects ? Number(((n / safetySummary.exposed_subjects) * 100).toFixed(1)) : null,
  }));
  const spectrumGroups = safetySummary?.by_arm_group?.filter((row) => row.soc_pt_table) ?? [];
  const spectrum = spectrumGroups.find((row) => row.arm_group === spectrumArm) ?? safetySummary;
  const spectrumRows = [
    ...(spectrum?.soc_distribution ?? []).map((row) => ({ ...row, pt: null })),
    ...(spectrum?.soc_pt_table ?? []),
  ];

  return (
  <div>
    {(safetySummary?.data_cutoff || safetySummary?.rule_version || safetySummary?.import_batch_label) && (
      <Alert
        className="mb-3!"
        type="info"
        showIcon
        message="分析口径"
        description={[
          safetySummary.import_batch_label ? `批次 ${safetySummary.import_batch_label}` : null,
          safetySummary.data_cutoff ? `数据截止 ${String(safetySummary.data_cutoff).slice(0, 19)}` : null,
          safetySummary.rule_version ? `规则版本 ${safetySummary.rule_version}` : '规则未批准，TEAE 不可算',
          safetySummary.grade_basis === 'max_per_subject_teae' ? 'Grade 按受试者最高等级' : null,
          safetySummary.visibility_note,
        ].filter(Boolean).join(' · ')}
      />
    )}
    {safetySummary?.empty_reason === 'rule_not_approved' && (
      <Alert className="mb-3!" type="warning" showIcon message="未批准 TEAE 规则，发生率显示为不可计算" />
    )}

    <div className="mb-4!">
      <Space wrap>
        <Button type={safetySubTab === 'summary' ? 'primary' : 'default'} onClick={() => setSafetySubTab('summary')} size="small">汇总统计</Button>
        <Button type={safetySubTab === 'subject' ? 'primary' : 'default'} onClick={() => setSafetySubTab('subject')} size="small">AE 个例</Button>
        <Button type={safetySubTab === 'spectrum' ? 'primary' : 'default'} onClick={() => setSafetySubTab('spectrum')} size="small">SOC/PT 表</Button>
        <Button type={safetySubTab === 'trend' ? 'primary' : 'default'} onClick={() => setSafetySubTab('trend')} size="small">AE 计数趋势</Button>
        <Button type={safetySubTab === 'site' ? 'primary' : 'default'} onClick={() => setSafetySubTab('site')} size="small">分中心差异</Button>
        {(safetySubTab === 'summary' || safetySubTab === 'spectrum') && (
          <Select
            allowClear
            aria-label="汇总批次"
            placeholder="最新批次"
            className="min-w-36"
            value={batchId}
            onChange={(value) => { setBatchId(value); setSpectrumArm(undefined); }}
            options={batches.data?.map((b) => ({ value: b.id, label: b.batch_label }))}
          />
        )}
      </Space>
    </div>
    {summary.isError && (safetySubTab === 'summary' || safetySubTab === 'spectrum') && (
      <Alert className="mb-3!" type="error" showIcon message="无法读取所选批次的安全性汇总" />
    )}

    {safetySubTab === 'summary' && (
      <Spin spinning={safetyLoading}>
        {safetySummary?.denominator_note && (
          <Alert type="info" showIcon className="mb-3!" message={safetySummary.denominator_note} />
        )}
        <Row gutter={16} className="mb-4!">
          <Col xs={24} sm={12} md={8} lg={6}>
            <Card size="small">
              <Statistic title="TEAE n(%)" value={fmtRate(safetySummary?.teae_rate, safetySummary?.teae_count)} styles={{ content: { color: 'var(--aikg-warning)', fontSize: 20 } }} />
              <Text type="secondary" className="text-xs!">分母 N={safetySummary?.exposed_subjects ?? '—'}</Text>
            </Card>
          </Col>
          <Col xs={24} sm={12} md={8} lg={6}>
            <Card size="small">
              <Statistic title="SAE n(%)" value={fmtRate(safetySummary?.sae_rate, safetySummary?.sae_count)} styles={{ content: { color: 'var(--aikg-accent)', fontSize: 20 } }} />
            </Card>
          </Col>
          <Col xs={24} sm={12} md={8} lg={6}>
            <Card size="small">
              <Statistic title="≥3 级 AE n(%)" value={fmtRate(safetySummary?.grade3plus_rate, safetySummary?.grade3plus_count)} styles={{ content: { fontSize: 20 } }} />
            </Card>
          </Col>
          <Col xs={24} sm={12} md={8} lg={6}>
            <Card size="small">
              <Statistic title="TRAE n(%)" value={fmtRate(safetySummary?.trae_rate, safetySummary?.trae_count)} styles={{ content: { color: 'var(--aikg-error)', fontSize: 20 } }} />
              <Text type="secondary" className="text-xs!">AESI {safetySummary?.aesi_count ?? 0}</Text>
            </Card>
          </Col>
        </Row>

        {!!safetySummary?.by_arm_group?.length && (
          <Card title="按治疗组 n(%)" size="small" className="mb-4!">
            <Table
              size="small"
              pagination={false}
              rowKey={(r) => String(r.arm_group)}
              dataSource={safetySummary.by_arm_group}
              columns={[
                { title: '治疗组', dataIndex: 'arm_group' },
                { title: 'N', dataIndex: 'n_subjects', width: 70 },
                { title: 'TEAE', render: (_, r) => fmtRate(r.teae_rate, r.n_subjects_with_ae) },
                { title: 'SAE', render: (_, r) => fmtRate(r.sae_rate, r.n_subjects_with_sae) },
                { title: '≥3 级', render: (_, r) => fmtRate(r.grade3plus_rate, r.n_subjects_with_grade3plus) },
              ]}
            />
          </Card>
        )}
        {safetySummary?.group_visibility === 'pooled_only' && (
          <Alert className="mb-4!" type="warning" showIcon message={safetySummary.visibility_note || '当前角色仅可查看合并汇总'} />
        )}

        <Row gutter={16} className="mb-4!">
          <Col xs={24} md={12}>
            <Card title="SOC 分布（受试者去重 Top 10）" size="small">
              {aeDistOption ? <ReactECharts option={themed(aeDistOption)} className="[height:300px]!" /> : <Empty description="暂无数据" />}
            </Card>
          </Col>
          <Col xs={24} md={12}>
            <Card title="最高 Grade 分布（按受试者）" size="small">
              {gradeTable.length ? (
                <Table
                  size="small"
                  pagination={false}
                  rowKey="grade"
                  dataSource={gradeTable}
                  columns={[
                    { title: '等级', dataIndex: 'grade' },
                    { title: 'n', dataIndex: 'n', width: 80 },
                    { title: '%', dataIndex: 'rate', width: 80, render: (v: number | null) => (v == null ? '—' : `${v}%`) },
                  ]}
                />
              ) : <Empty description="暂无数据" />}
            </Card>
          </Col>
        </Row>
      </Spin>
    )}

    {safetySubTab === 'subject' && (
      <Spin spinning={subjectAELoading}>
        <div className="mb-4! flex! gap-3! items-center!">
          <Text strong>受试者:</Text>
          <Select
            className="[width:180px]!"
            value={selectedSubject}
            onChange={(v) => { setSelectedSubject(v); }}
            options={subjects.map((s) => ({ value: s.subject_id, label: s.subject_number || `受试者 ${s.subject_id}` }))}
          />
        </div>
        {subjectAEData.length > 0 ? (
          <>
          <Card title="AE 个例列表" size="small">
            {preferences}
            <Table sticky className={tableProps.className}
              dataSource={subjectAEData}
              rowKey="id"
              size={tableProps.size}
              pagination={{ pageSize: 10 }}
              columns={[
                { title: 'MedDRA PT', dataIndex: 'meddra_pt', key: 'pt', width: 160, render: (_: string, r: api.SubjectAE) => r.meddra_pt || r.pt || '-' },
                { title: '原始描述', dataIndex: 'ae_name', key: 'original_term', ellipsis: true, render: (_: string, r: api.SubjectAE) => r.ae_name || r.original_term || r.original_description },
                { title: '开始日期', dataIndex: 'onset_date', key: 'onset_date', width: 110, render: (v: string) => (v ? String(v).slice(0, 10) : '-') },
                { title: '结束日期', dataIndex: 'end_date', key: 'end_date', width: 110, render: (v: string) => (v ? String(v).slice(0, 10) : '-') },
                {
                  title: 'Grade', dataIndex: 'severity_grade', key: 'grade', width: 70,
                  render: (_: unknown, r: api.SubjectAE) => {
                    const g = Number(r.severity_grade ?? r.grade);
                    return <Tag color={g >= 4 ? 'red' : g >= 3 ? 'orange' : 'green'}>G{g || '-'}</Tag>;
                  },
                },
                {
                  title: 'SAE', dataIndex: 'is_sae', key: 'serious', width: 60,
                  render: (_: unknown, r: api.SubjectAE) => (r.is_sae || r.serious) ? <Tag color="red">是</Tag> : <Tag>否</Tag>,
                },
                {
                  title: 'AESI', dataIndex: 'is_aesi', key: 'aesi', width: 60,
                  render: (_: unknown, r: api.SubjectAE) => (r.is_aesi || r.aesi) ? <Tag color="orange">是</Tag> : '-',
                },
                { title: '关联性', dataIndex: 'relationship', key: 'relationship', width: 90, render: (r: string) => <Tag>{r || '-'}</Tag> },
                { title: '处置', dataIndex: 'action_taken', key: 'action_taken', width: 120, ellipsis: true },
                { title: '转归', dataIndex: 'outcome', key: 'outcome', width: 100, ellipsis: true },
              ].filter(column => tableProps.isVisible(column.key))}
            />
          </Card>
          {aeUpgrades.length > 0 && (
            <Card title="AE → SAE 升级时间线" size="small" className="mt-3!">
              {aeUpgrades.map((u) => (
                <Alert
                  key={u.sae_id || u.ae_name}
                  type="error"
                  showIcon
                  className="mb-2!"
                  message={u.timeline_summary || `${u.ae_name} 升级为 SAE`}
                  description={`Grade ${u.parent_grade || '-'} → Grade ${u.severity_grade || '-'}；${u.suggested_action || '核 24 小时报告义务'}`}
                />
              ))}
            </Card>
          )}
          </>
        ) : (
          <Empty description="请选择受试者查看 AE 个例" />
        )}
      </Spin>
    )}

    {safetySubTab === 'spectrum' && (
      <Spin spinning={summary.isFetching}>
        <Card title="完整 SOC/PT 表（受试者去重）" size="small">
          {spectrumGroups.length > 0 && (
            <Select allowClear aria-label="SOC/PT 治疗组" placeholder="总体"
              className="mb-3! min-w-36" value={spectrumArm} onChange={setSpectrumArm}
              options={spectrumGroups.map((row) => ({ value: row.arm_group, label: row.arm_group }))} />
          )}
          <Table
            dataSource={spectrumRows}
            rowKey={(r) => JSON.stringify([r.soc, r.pt])}
            size="small"
            pagination={{ pageSize: 20 }}
            columns={[
              { title: 'SOC', dataIndex: 'soc', width: 180 },
              { title: 'PT', dataIndex: 'pt', ellipsis: true, render: (value: string | null) => value ?? 'SOC 合计' },
              { title: '受试者 n', dataIndex: 'subject_count', width: 90 },
              {
                title: '%',
                key: 'pct',
                width: 80,
                render: (_: unknown, r) => r.subject_rate == null ? '—' : `${r.subject_rate.toFixed(1)}%`,
              },
              { title: '事件数', dataIndex: 'count', width: 80 },
            ]}
          />
        </Card>
      </Spin>
    )}

    {safetySubTab === 'trend' && (
      <Card title="AE 计数趋势（发生率已停用）" size="small">
        <Alert
          className="mb-3!"
          type="warning"
          showIcon
          message={(safetyTrend as { disabled_reason?: string } | undefined)?.disabled_reason
            || '首期停用固定分母月度发生率；下表仅展示各期受试者计数'}
        />
        {safetyTrend?.months?.length ? (
          <Table
            size="small"
            pagination={false}
            rowKey="period"
            dataSource={(safetyTrend.months || []).map((period, idx) => ({
              period,
              teae: (safetyTrend as { teae_counts?: number[] }).teae_counts?.[idx] ?? '—',
              sae: (safetyTrend as { sae_counts?: number[] }).sae_counts?.[idx] ?? '—',
              trae: (safetyTrend as { trae_counts?: number[] }).trae_counts?.[idx] ?? '—',
            }))}
            columns={[
              { title: '期间', dataIndex: 'period' },
              { title: 'TEAE 受试者数', dataIndex: 'teae' },
              { title: 'SAE 受试者数', dataIndex: 'sae' },
              { title: 'TRAE 受试者数', dataIndex: 'trae' },
            ]}
          />
        ) : <Empty description="暂无数据" />}
      </Card>
    )}

    {safetySubTab === 'site' && (
      <>
        <Alert className="mb-3!" type="info" showIcon message="仅描述，不判异" description="未启用已批准 KRI 时，分中心比较只提供发生率与 Wilson CI，不做异常判定。" />
        <ForestPlotChart data={siteCompareData} loading={siteCompareLoading} />
      </>
    )}
  </div>
  );
}
