import type { GroupCompareData } from '../api/studyDetails';
import React, { useRef } from 'react';
import ReactECharts from '../lib/charts';
import type { DefaultLabelFormatterCallbackParams, EChartsOption, LineSeriesOption } from 'echarts';
import { Card, Empty, Spin, Table, Tag } from 'antd';
import { useChartTheme } from '../hooks/useChartTheme';
import { ChartExportButton } from './ChartExport';



interface GroupCompareChartProps {
  data: GroupCompareData | null;
  loading: boolean;
  blindStatus?: 'blinded' | 'unblinded';
}

const GroupCompareChart: React.FC<GroupCompareChartProps> = ({ data, loading, blindStatus }) => {
  const { themed, colors } = useChartTheme();
  const chartRef = useRef<ReactECharts>(null);

  if (loading) {
    return <Spin tip="加载分组对比数据..." />;
  }

  if (!data || Object.keys(data.groups || {}).length === 0) {
    return <Empty description={data?.visibility_note || '暂无分组对比数据'} />;
  }

  const groupNames = Object.keys(data.groups);
  const seriesColors = colors.series;

  const allVisitNames = new Set<string>();
  const visitNumbers = new Map<string, number>();
  Object.values(data.groups).forEach(groupStats => {
    Object.values(groupStats).forEach(stat => {
      allVisitNames.add(stat.visit_name);
      visitNumbers.set(stat.visit_name, stat.visit_number || 0);
    });
  });

  const visits = Array.from(allVisitNames).sort((a, b) =>
    (visitNumbers.get(a) || 0) - (visitNumbers.get(b) || 0)
  );

  const series: (LineSeriesOption & { name: string })[] = [];
  groupNames.forEach((groupName, idx) => {
    const groupStats = data.groups[groupName];
    series.push({
      name: blindStatus === 'blinded' && !groupName.startsWith('组别') && !groupName.startsWith('组 ')
        ? `组 ${idx + 1}`
        : groupName,
      type: 'line',
      data: visits.map(v => {
        const visitNum = visitNumbers.get(v);
        const stat = visitNum != null
          ? (groupStats[visitNum] || (groupStats as Record<string, GroupCompareData['groups'][string][number]>)[String(visitNum)])
          : Object.values(groupStats).find((s) => s.visit_name === v);
        return stat ? stat.mean : null;
      }),
      smooth: true,
      symbolSize: 8,
      lineStyle: { width: 3, color: seriesColors[idx % seriesColors.length] },
      itemStyle: { color: seriesColors[idx % seriesColors.length] },
    });
  });

  const option: EChartsOption = {
    tooltip: {
      trigger: 'axis',
      formatter: function(rawParams) {
        const params = rawParams as (DefaultLabelFormatterCallbackParams & { axisValue: string })[];
        if (!params || !params.length) return '';
        const visitName = params[0].axisValue;
        let html = `<b>${visitName}</b><br/>`;
        params.forEach((p) => {
          const v = typeof p.value === 'number' ? p.value.toFixed(2) : 'N/A';
          html += `${p.marker} ${p.seriesName}: ${v}<br/>`;
        });

        const pKey = `${groupNames[0]} vs ${groupNames[1]}`;
        const pVal = data.p_values?.[pKey]?.[visitName];
        if (pVal != null) {
          const sig = pVal < 0.05 ? '*' : '';
          const highlySig = pVal < 0.01 ? '**' : '';
          html += `<br/>p值: ${pVal.toFixed(4)} ${highlySig}${sig}`;
          if (pVal < 0.05) html += ` <span style="color:${colors.error}">显著</span>`;
        }
        return html;
      },
    },
    legend: { data: series.map(s => s.name), bottom: 0 },
    grid: { left: 60, right: 40, top: 40, bottom: 50 },
    xAxis: {
      type: 'category',
      data: visits,
      axisLabel: { rotate: 30 },
    },
    yAxis: { type: 'value', name: data.endpoint_name },
    series,
  };

  const pKey = groupNames.length >= 2 ? `${groupNames[0]} vs ${groupNames[1]}` : null;
  const pTableData = pKey && data.p_values[pKey]
    ? Object.entries(data.p_values[pKey]).map(([visit, p]) => ({
        visit,
        p_value: p as number | null,
        significant: p != null && p < 0.05,
        highly_significant: p != null && p < 0.01,
      }))
    : [];

  const pColumns = [
    {
      title: '访视',
      dataIndex: 'visit',
      key: 'visit',
      width: 120,
    },
    {
      title: 'p 值',
      dataIndex: 'p_value',
      key: 'p_value',
      width: 120,
      render: (p: number | null) => {
        if (p == null) return <span>—</span>;
        const sig = p < 0.01 ? '**' : p < 0.05 ? '*' : '';
        return (
          <span style={{ color: p < 0.05 ? colors.error : 'inherit', fontWeight: p < 0.05 ? 600 : 400 }}>
            {p.toFixed(4)} {sig}
          </span>
        );
      },
    },
    {
      title: '显著性',
      dataIndex: 'significant',
      key: 'significant',
      width: 80,
      render: (sig: boolean, record: { highly_significant: boolean; p_value: number | null }) => {
        if (record.p_value == null) return <Tag>不可计算</Tag>;
        if (record.highly_significant) return <Tag color="red">{'p<0.01'}</Tag>;
        if (sig) return <Tag color="orange">{'p<0.05'}</Tag>;
        return <Tag>不显著</Tag>;
      },
    },
  ];

  return (
    <div>
      <Card
        title="分组疗效对比"
        size="small"
        className="[border-radius:8px]! mb-4!"
        extra={<ChartExportButton chartRef={chartRef} filename="分组疗效对比" />}
      >
        {blindStatus === 'blinded' && (
          <div className="mb-2!">
            <Tag color="warning">盲态数据：分组标签已隐藏</Tag>
          </div>
        )}
        <ReactECharts ref={chartRef} option={themed(option)} className="[height:320px]!" />
      </Card>

      {pTableData.length > 0 && (
        <Card title="组间差异显著性检验" size="small" className="[border-radius:8px]!">
          <Table
            dataSource={pTableData}
            columns={pColumns}
            rowKey="visit"
            pagination={false}
            size="small"
          />
        </Card>
      )}
    </div>
  );
};

export default GroupCompareChart;
