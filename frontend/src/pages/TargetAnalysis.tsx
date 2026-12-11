import PageHeader from '../components/PageHeader';
import React, { useState, useEffect, useCallback } from 'react';
import { App,
  Button,
  Select,
  Table,
  Tag,
  Card,
  Typography,
  Spin,
  Row,
  Col,
  Divider,
  Empty } from 'antd';
import ReactECharts from '../lib/charts';
import type { DefaultLabelFormatterCallbackParams, EChartsOption } from 'echarts';
import {
  DownloadOutlined,
  SearchOutlined,
  LineChartOutlined,
} from '@ant-design/icons';
import * as competitorApi from '../api/competitor';
import type { TargetDrug } from '../api/types';
import { phaseColors, phaseLabelMap, trialStatusColors as statusColors } from '../lib/constants/competitor';
import { useChartTheme } from '../hooks/useChartTheme';

const { Text } = Typography;

interface TargetData {
  drugs: TargetDrug[];
  landscape: { manufacturer: string; drug_count: number; phases: Record<string, number> }[];
  summary: string;
}

const TargetAnalysis: React.FC = () => {
  const { message } = App.useApp();
  const { themed, colors } = useChartTheme();
  const [targets, setTargets] = useState<{ target: string; drug_count: number }[]>([]);
  const [selectedTarget, setSelectedTarget] = useState<string>('');
  const [targetData, setTargetData] = useState<TargetData | null>(null);
  const [loading, setLoading] = useState(false);
  const [reportGenerating, setReportGenerating] = useState(false);
  const [reportContent, setReportContent] = useState('');

  const loadTargetAnalysis = useCallback(async (target: string) => {
    setLoading(true);
    try {
      const data = await competitorApi.getTargetAnalysis(target);
      setTargetData(data);
      setReportContent('');
    } catch {
      message.error('加载靶点分析数据失败');
    } finally {
      setLoading(false);
    }
  }, [message]);

  const loadTargets = useCallback(async () => {
    try {
      const data = await competitorApi.listTargets();
      setTargets(data);
      if (data.length > 0) {
        setSelectedTarget(data[0].target);
        loadTargetAnalysis(data[0].target);
      }
    } catch {
      message.error('加载靶点列表失败');
    }
  }, [message, loadTargetAnalysis]);

  useEffect(() => {
    loadTargets();
  }, [loadTargets]);

  const handleTargetChange = (value: string) => {
    setSelectedTarget(value);
    loadTargetAnalysis(value);
  };

  const handleGenerateReport = async () => {
    if (!selectedTarget) {
      message.warning('请先选择靶点');
      return;
    }
    setReportGenerating(true);
    try {
      const report = await competitorApi.generateTargetReport(selectedTarget);
      const phaseLines = Object.entries(report.phase_distribution || {})
        .map(([phase, count]) => `  - ${phaseLabelMap[phase] || phase}: ${count}`)
        .join('\n') || '  （无数据）';
      const milestoneLines = report.milestones.slice(0, 10)
        .map((m) => `  - [${m.date || '日期未知'}] ${m.drug_name}：${m.event}${m.source ? `（来源: ${m.source}）` : ''}`)
        .join('\n') || '  （暂无里程碑记录）';

      setReportContent(
        `${report.target_name} 靶点调研报告\n\n` +
        `药物数量: ${report.drug_count}\u3000临床试验数量: ${report.trial_count}\n\n` +
        `研发阶段分布:\n${phaseLines}\n\n` +
        `近期里程碑:\n${milestoneLines}\n\n` +
        `数据来源: 本地竞品数据库，生成时间 ${new Date().toLocaleString('zh-CN')}`
      );
      message.success('报告生成成功');
    } catch {
      message.error('生成报告失败，请稍后重试');
    } finally {
      setReportGenerating(false);
    }
  };

  const displayDrugs: TargetDrug[] = targetData?.drugs ?? [];

  // Scatter plot: x=phase, y=manufacturer, bubble size=enrollment, color=status
  const scatterOption: EChartsOption = {
    title: { text: '靶点药物分布图', left: 'center', textStyle: { fontSize: 14 } },
    tooltip: {
      trigger: 'item',
      formatter: (params: unknown) => {
        const { data } = params as { data: string[] };
        return `${data[1]}<br/>阶段: ${data[0]}<br/>状态: ${data[2]}`;
      },
    },
    grid: { left: 120, right: 40, top: 50, bottom: 60 },
    xAxis: {
      type: 'category',
      data: Object.values(phaseLabelMap),
      name: '研发阶段',
      nameLocation: 'middle',
      nameGap: 30,
    },
    yAxis: {
      type: 'category',
      data: [...new Set(displayDrugs.map(d => d.manufacturer))],
      name: '制药公司',
      inverse: true,
    },
    series: [{
      type: 'scatter',
      symbolSize: 24,
      data: displayDrugs.map((d) => [
        phaseLabelMap[d.phase] || d.phase,  // x: phase
        d.manufacturer,                       // y: manufacturer
        d.status,                             // color dimension
      ]),
      itemStyle: {
        color: (params: DefaultLabelFormatterCallbackParams) => {
          const status = (params.data as string[])[2];
          return statusColors[status] || '#1890ff';
        },
        opacity: 0.8,
      },
    }],
  };

  // Phase distribution pie chart
  const phaseCounts: Record<string, number> = {};
  displayDrugs.forEach(d => {
    phaseCounts[d.phase] = (phaseCounts[d.phase] || 0) + 1;
  });

  const pieOption: EChartsOption = {
    title: { text: '阶段分布', left: 'center', textStyle: { fontSize: 14 } },
    tooltip: { trigger: 'item' },
    legend: { bottom: '5%', left: 'center' },
    series: [{
      type: 'pie',
      radius: ['40%', '70%'],
      avoidLabelOverlap: false,
      itemStyle: { borderRadius: 6, borderColor: colors.surface, borderWidth: 2 },
      label: { show: false },
      emphasis: { label: { show: true, fontSize: 14, fontWeight: 'bold' } },
      data: Object.entries(phaseCounts).map(([phase, count]) => ({
        name: phaseLabelMap[phase] || phase,
        value: count,
        itemStyle: { color: phaseColors[phase] || '#d9d9d9' },
      })),
    }],
  };

  // Competition comparison table
  const comparisonColumns = [
    { title: '药物名称', dataIndex: 'drug_name', key: 'drug_name', render: (t: string) => <Text strong>{t}</Text> },
    {
      title: '阶段', dataIndex: 'phase', key: 'phase',
      render: (t: string) => <Tag color={phaseColors[t] || 'default'}>{phaseLabelMap[t] || t}</Tag>,
    },
    { title: '制药公司', dataIndex: 'manufacturer', key: 'manufacturer' },
    { title: '适应症', dataIndex: 'indication', key: 'indication', ellipsis: true },
    {
      title: '状态', dataIndex: 'status', key: 'status',
      render: (t: string) => <Tag color={statusColors[t] || 'default'}>{t}</Tag>,
    },
  ];

  return (
    <div className="aikg-page-inner">
      {/* Header */}
      <PageHeader title="靶点分析" description="按靶点查看研发管线，比较药物进展与竞争格局。" eyebrow="竞品调研" actions={<>
<Button
          type="primary"
          icon={<DownloadOutlined />}
          onClick={handleGenerateReport}
          loading={reportGenerating}

        >
          生成月度报告
        </Button>
        </>} />

      {/* Target Selector */}
      <Card className="[border-radius:12px]! mb-6!">
        <div className="flex! items-center! gap-3!">
          <Text>选择靶点：</Text>
          <Select
            showSearch
            className="[width:260px]!"
            value={selectedTarget || undefined}
            onChange={handleTargetChange}
            placeholder="搜索靶点..."
            suffixIcon={<SearchOutlined />}
            options={targets.map(t => ({
              label: `${t.target} (${t.drug_count} 个药物)`,
              value: t.target,
            }))}
          />
          {selectedTarget && <Tag color="blue">{selectedTarget}</Tag>}
        </div>
      </Card>

      <Spin spinning={loading}>
        {!loading && displayDrugs.length === 0 ? (
          <Card className="[border-radius:12px]! mb-6!">
            <Empty
              description={
                selectedTarget
                  ? `暂无 ${selectedTarget} 靶点的竞品数据`
                  : '请选择靶点，或先在竞品模块中录入药物数据'
              }
            />
          </Card>
        ) : (
          <>
            {/* Drug Map + Phase Distribution */}
            <Row gutter={[16, 16]} className="mb-6!">
              <Col span={16}>
                <Card className="[border-radius:12px]!">
                  <ReactECharts option={themed(scatterOption)} className="[height:500px]!" />
                </Card>
              </Col>
              <Col span={8}>
                <Card className="[border-radius:12px]! h-full!">
                  <ReactECharts option={themed(pieOption)} className="mt-10! [height:400px]!"  />
                </Card>
              </Col>
            </Row>

            {/* Competition Comparison Table */}
            <Card className="[border-radius:12px]! mb-6!" title="竞争药物对比">
              <Table
                dataSource={displayDrugs}
                columns={comparisonColumns}
                rowKey="drug_name"
                pagination={{ pageSize: 10 }}
              />
            </Card>
          </>
        )}

        {/* Report Preview */}
        {reportContent && (
          <Card
            className="[border-radius:12px]!"
            title={
              <div className="flex! items-center! gap-2!">
                <LineChartOutlined />
                <span>月度报告预览</span>
              </div>
            }
          >
            <pre className="whitespace-pre-wrap! [font-family:inherit]! text-base! [line-height:1.8]! [color:var(--aikg-text-primary)]!">
              {reportContent}
            </pre>
            <Divider />
            <Button type="primary" icon={<DownloadOutlined />}>下载报告</Button>
          </Card>
        )}
      </Spin>
    </div>
  );
};

export default TargetAnalysis;
