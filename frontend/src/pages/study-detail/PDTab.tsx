import { useState } from 'react';
import { Alert, App, Button, Card, Col, Row, Select, Spin, Table, Tag, Typography } from 'antd';
import { useQuery } from '@tanstack/react-query';
import ReactECharts from '../../lib/charts';
import type { EChartsOption } from 'echarts';
import { getPDRecords, getPDSummary, getPDSiteSummary, type ProtocolDeviation } from '../../api/monitoring';
import { recordDecision, similarDecisions } from '../../api/governance';
import { useChartTheme } from '../../hooks/useChartTheme';
import { useClinicalTable } from '../../hooks/useClinicalTable';
const { Text } = Typography;

const PD_TYPE_LABELS: Record<string, string> = {
  eligibility: '入排标准偏离',
  visit_window: '访视窗偏离',
  prohibited_cm: '禁用药物',
  missing_assessment: '缺失评估',
  dose_deviation: '剂量偏离',
  randomization_violation: '随机化偏离',
};

export default function PDTab({ studyId, active }: { studyId: number; active: boolean }) {
  const { message } = App.useApp();
  const { themed, colors } = useChartTheme();
  const [filterType, setFilterType] = useState<string>();
  const records = useQuery({
    queryKey: ['study', studyId, 'protocol-deviations', filterType], queryFn: () => getPDRecords(studyId, filterType), enabled: active,
  });
  const summary = useQuery({
    queryKey: ['study', studyId, 'pd-summary'], queryFn: () => getPDSummary(studyId), enabled: active,
  });
  const sites = useQuery({
    queryKey: ['study', studyId, 'pd-sites'], queryFn: () => getPDSiteSummary(studyId), enabled: active,
  });
  const pdRecords = records.data ?? [];
  const pdSummary = summary.data;
  const pdSiteData = sites.data ?? [];
  const loading = records.isFetching || summary.isFetching || sites.isFetching;
  const loadError = records.isError || summary.isError || sites.isError;
  const { tableProps, preferences } = useClinicalTable('protocol-deviations', [
    ['subject_number', '受试者'], ['pd_type', '偏离类型'], ['pd_description', '偏离描述'],
    ['visit_name', '访视'], ['window_days', '偏离天数'], ['identified_at', '识别时间'], ['decide', '判定'],
  ]);

  const pdTypeOption = {
    tooltip: { trigger: 'item' as const },
    legend: { bottom: 0, textStyle: { fontSize: 12 } },
    series: [{
      type: 'pie' as const,
      radius: ['40%', '70%'],
      avoidLabelOverlap: false,
      itemStyle: { borderRadius: 8, borderColor: colors.surface, borderWidth: 2 },
      label: { show: true, formatter: '{b}: {c}' },
      data: pdSummary?.pd_by_type
        ? Object.entries(pdSummary.pd_by_type).map(([k, v]) => ({
            name: PD_TYPE_LABELS[k] || k,
            value: v,
          }))
        : [],
    }],
  };

  const columns = [
    {
      title: '受试者',
      dataIndex: 'subject_number',
      key: 'subject_number',
      width: 120,
      render: (_: string, r: ProtocolDeviation) => r.subject_number || r.subject_id || '-',
    },
    {
      title: '偏离类型',
      dataIndex: 'pd_type',
      key: 'pd_type',
      width: 120,
      render: (t: string) => <Tag color="orange">{PD_TYPE_LABELS[t] || t}</Tag>,
    },
    {
      title: '描述',
      dataIndex: 'pd_description',
      key: 'pd_description',
      ellipsis: true,
      render: (_: string, r: ProtocolDeviation) => r.pd_description || r.description || '-',
    },
    {
      title: '访视',
      dataIndex: 'visit_name',
      key: 'visit_name',
      width: 100,
    },
    {
      title: '超窗天数',
      dataIndex: 'window_days',
      key: 'window_days',
      width: 90,
      render: (d: number) => (d != null ? d : '-'),
    },
    {
      title: '识别时间',
      dataIndex: 'identified_at',
      key: 'identified_at',
      width: 120,
      render: (t: string) => t ? new Date(t).toLocaleDateString() : '-',
    },
    {
      title: '判定',
      key: 'decide',
      width: 90,
      render: (_: unknown, r: ProtocolDeviation) => (
        <Button
          size="small"
          type="link"
          onClick={async () => {
            try {
              const precedents = await similarDecisions(r.pd_description || r.pd_type);
              await recordDecision({
                category: 'protocol_deviation',
                scenario: `${r.subject_number || r.subject_id} ${r.pd_type}: ${r.pd_description || ''}`,
                reasoning: precedents.length
                  ? `先例 ${precedents[0].id} 结论为 ${precedents[0].outcome}`
                  : '监察识别，待分级确认',
                outcome: 'flag_for_review',
                study_id: studyId,
                subject_id: r.subject_id,
                target_type: 'protocol_deviation',
                target_ref: `${studyId}:${r.subject_id}:${r.pd_type}`,
              });
              message.success(precedents.length ? `已留痕（参考先例 #${precedents[0].id}）` : '已写入决策记录');
            } catch {
              message.error('记录判定失败');
            }
          }}
        >
          留痕
        </Button>
      ),
    },
  ];

  return (
    <Spin spinning={loading}>
      {loadError && (
        <Alert
          type="error"
          showIcon
          className="mb-4!"
          message="部分方案偏离数据加载失败，下方图表/列表可能不完整，请勿据此做出结论"
        />
      )}
      <div className="mb-4 flex flex-col items-start gap-4 md:flex-row md:items-center">
        <Text strong>偏离类型:</Text>
        <Select
          className="w-full md:w-[180px]"
          value={filterType}
          onChange={setFilterType}
          allowClear
          placeholder="全部类型"
          options={Object.entries(PD_TYPE_LABELS).map(([k, v]) => ({ value: k, label: v }))}
        />
      </div>

      <Row gutter={16} className="mb-4!">
        <Col xs={24} md={12}>
          <Card title="潜在偏离类型分布" size="small" className="[border-radius:8px]!">
            {pdSummary?.pd_by_type && Object.keys(pdSummary.pd_by_type).length > 0 ? (
              <ReactECharts option={themed(pdTypeOption as EChartsOption)} className="[height:280px]!" />
            ) : (
              <div className="[height:280px]! flex! items-center! justify-center!">
                <Text type="secondary">暂无数据</Text>
              </div>
            )}
          </Card>
        </Col>
        <Col xs={24} md={12}>
          <Card title="各中心潜在偏离统计" size="small" className="[border-radius:8px]!">
            {pdSiteData.length > 0 ? (
              <Table
                dataSource={pdSiteData}
                rowKey="site_id"
                size="small"
                pagination={false}
                columns={[
                  { title: '中心', dataIndex: 'site_name', key: 'site_name' },
                  { title: '受试者数', dataIndex: 'subject_count', key: 'subject_count', width: 80 },
                  { title: '候选数', dataIndex: 'pd_count', key: 'pd_count', width: 80 },
                  { title: '人均偏离', dataIndex: 'pd_rate_per_subject', key: 'rate', width: 80, render: (v: number) => v?.toFixed(2) || '-' },
                ]}
              />
            ) : (
              <div className="[height:280px]! flex! items-center! justify-center!">
                <Text type="secondary">暂无数据</Text>
              </div>
            )}
          </Card>
        </Col>
      </Row>

      <Card title="潜在偏离记录" size="small">
        {preferences}
        <Table sticky className={tableProps.className}
          dataSource={pdRecords}
          rowKey={(r) => `${r.subject_id}-${r.pd_type}-${r.identified_at}`}
          columns={columns.filter(column => tableProps.isVisible(column.key))}
          size={tableProps.size}
          pagination={{ pageSize: 10 }}
        />
      </Card>
    </Spin>
  );
}
