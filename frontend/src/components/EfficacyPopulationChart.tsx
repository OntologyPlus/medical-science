import type { PopulationData } from '../api/studyDetails';
import React, { useRef } from 'react';
import ReactECharts from '../lib/charts';
import type { DefaultLabelFormatterCallbackParams, EChartsOption } from 'echarts';
import { Card, Empty, Radio, Spin, Space } from 'antd';
import { useChartTheme } from '../hooks/useChartTheme';
import { ChartExportButton } from './ChartExport';



interface PopulationEfficacyChartProps {
  data: PopulationData | null;
  loading: boolean;
  endpointName: string;
  chartType?: 'line' | 'boxplot';
  onChartTypeChange?: (t: 'line' | 'boxplot') => void;
}

const PopulationEfficacyChart: React.FC<PopulationEfficacyChartProps> = ({
  data, loading, endpointName, chartType = 'line', onChartTypeChange,
}) => {
  const { themed, colors } = useChartTheme();
  const chartRef = useRef<ReactECharts>(null);

  if (loading) {
    return <Spin tip="加载群体疗效数据..." />;
  }

  if (!data || !data.visits || data.visits.length === 0) {
    return <Empty description="暂无群体疗效数据。请确认已导入该指标的访视数值。" />;
  }

  const visits = data.visits;
  const stats = Object.values(data.statistics).sort((a, b) => a.visit_number - b.visit_number);
  const baselineIdx = stats.findIndex((s) => (s.visit_name || '').includes('基线')) ;
  const baselineMark = baselineIdx >= 0 ? visits[baselineIdx] : visits[0];

  const means = stats.map((s) => s.mean);
  const medians = stats.map((s) => s.median);
  const stdUp = stats.map((s) => s.mean + s.std);
  const stdDown = stats.map((s) => s.mean - s.std);

  const lineOption: EChartsOption = {
    tooltip: {
      trigger: 'axis',
      formatter: (params) => {
        const idx = (params as DefaultLabelFormatterCallbackParams[])[0]?.dataIndex;
        if (idx === undefined) return '';
        const s = stats[idx];
        if (!s) return '';
        const num = (v: unknown) => (typeof v === 'number' && Number.isFinite(v) ? v.toFixed(2) : '—');
        const delta = s.change_from_baseline != null ? `<br/>较基线: ${num(s.change_from_baseline)}` : '';
        return `<b>${s.visit_name}</b><br/>
          均值: ${num(s.mean)} ± ${num(s.std)}<br/>
          中位数: ${num(s.median)}（Q1 ${num(s.q1)} ~ Q3 ${num(s.q3)}）<br/>
          n=${s.n}${delta}`;
      },
    },
    legend: { data: ['均值', '中位数', '均值+SD', '均值-SD'], bottom: 0 },
    grid: { left: 60, right: 40, top: 48, bottom: 56 },
    xAxis: { type: 'category', data: visits, axisLabel: { rotate: 30 } },
    yAxis: { type: 'value', name: endpointName },
    series: [
      {
        name: '均值',
        type: 'line',
        data: means,
        smooth: true,
        symbolSize: 8,
        lineStyle: { width: 3, color: colors.primary },
        itemStyle: { color: colors.primary },
        markLine: {
          silent: true,
          data: [{ xAxis: baselineMark }],
          label: { formatter: '基线' },
          lineStyle: { type: 'dashed', color: colors.textTertiary },
        },
      },
      {
        name: '中位数',
        type: 'line',
        data: medians,
        smooth: true,
        lineStyle: { type: 'dashed', width: 2, color: colors.series[2] },
        itemStyle: { color: colors.series[2] },
      },
      { name: '均值+SD', type: 'line', data: stdUp, lineStyle: { type: 'dotted', width: 1, color: colors.warning }, symbol: 'none' },
      { name: '均值-SD', type: 'line', data: stdDown, lineStyle: { type: 'dotted', width: 1, color: colors.warning }, symbol: 'none' },
    ],
  };

  const boxOption: EChartsOption = {
    tooltip: { trigger: 'item' },
    grid: { left: 60, right: 40, top: 48, bottom: 40 },
    xAxis: { type: 'category', data: visits, axisLabel: { rotate: 30 } },
    yAxis: { type: 'value', name: endpointName },
    series: [
      {
        name: endpointName,
        type: 'boxplot',
        data: stats.map((s) => [s.min, s.q1, s.median, s.q3, s.max]),
        itemStyle: { color: colors.primary, borderColor: colors.primary },
      },
    ],
  };

  return (
    <Card
      title="群体疗效汇总"
      size="small"
      className="[border-radius:8px]!"
      extra={
        <Space>
          <Radio.Group
            size="small"
            value={chartType}
            onChange={(e) => onChartTypeChange?.(e.target.value)}
            optionType="button"
            options={[
              { label: '折线', value: 'line' },
              { label: '箱线', value: 'boxplot' },
            ]}
          />
          <ChartExportButton chartRef={chartRef} filename={`群体疗效_${endpointName}`} />
        </Space>
      }
    >
      <ReactECharts ref={chartRef} option={themed(chartType === 'boxplot' ? boxOption : lineOption)} className="[height:340px]!" />
    </Card>
  );
};

export default PopulationEfficacyChart;
